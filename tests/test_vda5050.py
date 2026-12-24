import json
from pathlib import Path

import pytest

from fleet import vda5050 as vda
from plant.sim import Plant
from plant.transport import Transport

jsonschema = pytest.importorskip("jsonschema")
SCHEMAS = Path(__file__).resolve().parents[1] / "fleet" / "schemas"


def check(name, message):
    schema = json.loads((SCHEMAS / f"{name}.schema").read_text())
    jsonschema.validate(json.loads(json.dumps(message)), schema)


def test_topic_and_header():
    assert vda.topic("MR-01", "state") == "vda5050/v3/PinkLAB/MR-01/state"
    headers = vda.Headers("MR-01")
    assert [headers.next("state")["headerId"] for _ in range(3)] == [0, 1, 2]
    assert headers.next("connection")["headerId"] == 0                 # counted per topic
    assert headers.next("state")["timestamp"].endswith("Z")


def test_messages_fit_the_official_schemas():
    headers, plant, transport = vda.Headers("MR-01"), Plant(paint=False), Transport()
    for state in ("ONLINE", "OFFLINE", "CONNECTION_BROKEN"):
        check("connection", vda.connection_message(headers.next("connection"), state))
    check("state", vda.state_message(headers.next("state"), transport))           # idle at Park
    transport.tote_parts = 3                                                   # something to carry
    transport.call()
    for _ in range(250):                                                       # 25 s: loaded and driving
        plant.step(0.1)
        transport.step(plant, 0.1)
    message = vda.state_message(headers.next("state"), transport)
    assert message["driving"] and message["loads"]
    check("state", message)


# ---- episode 19: orders ---------------------------------------------------------------------
from fleet.robot import OrderedTransport, OrderRobot  # noqa: E402

JOB = ["N6", "N2", "N1:pick", "N2", "N3", "N4", "N5:drop", "N6"]


def run(plant, transport, robot, seconds, until=None):
    for _ in range(int(seconds / 0.1)):
        plant.step(0.1)
        transport.step(plant, 0.1)
        robot.step()
        if until and until():
            return True
    return until is None


def setup():
    plant, transport, headers = Plant(paint=False), OrderedTransport(), vda.Headers("MR-01")
    return plant, transport, OrderRobot(transport), headers


def test_order_and_instant_action_fit_the_schemas():
    headers = vda.Headers("MR-01")
    order = vda.order_message(headers.next("order"), "T-001", JOB)
    check("order", order)
    assert [n["sequenceId"] for n in order["nodes"]] == [0, 2, 4, 6, 8, 10, 12, 14]
    assert [e["sequenceId"] for e in order["edges"]] == [1, 3, 5, 7, 9, 11, 13]
    assert order["edges"][0]["edgeId"] == "N6-N2"
    check("instantActions", vda.cancel_message(headers.next("instantActions"), "c-1", "T-001"))


def test_the_robot_drives_an_order():
    plant, transport, robot, headers = setup()
    run(plant, transport, robot, 60)
    assert transport.node == "N6" and transport.distance == 0          # no order: it waits, even with parts in the tote
    transport.tote_parts = 4
    assert robot.receive_order(vda.order_message(headers.next("order"), "T-001", JOB))
    assert len(robot.nodes) == 7 and len(robot.edges) == 7             # the first node is not reported
    seen = set()

    def watch():
        message = vda.state_message(headers.next("state"), transport, robot)
        check("state", message)
        seen.update((a["actionType"], a["actionStatus"]) for a in message["actionStates"])
        return robot.idle

    assert run(plant, transport, robot, 120, watch)
    assert transport.node == "N6" and transport.delivered == 1 and robot.last_seq == 14
    assert {("pick", "WAITING"), ("pick", "RUNNING"), ("pick", "FINISHED"), ("drop", "FINISHED")} <= seen
    assert robot.order_id == "T-001" and not robot.errors              # the orderId is kept


def test_orders_the_robot_rejects():
    plant, transport, robot, headers = setup()
    order = lambda oid, stops: vda.order_message(headers.next("order"), oid, stops)
    kinds = lambda: [e["errorType"] for e in robot.errors]
    assert not robot.receive_order(order("A", ["N1", "N2"])) and kinds() == ["START_NODE_OUT_OF_RANGE"]
    assert not robot.receive_order(order("B", ["N6", "N5"])) and kinds()[-1] == "NO_ROUTE_TO_TARGET"       # the edge is one-way
    assert not robot.receive_order(order("C", ["N6", "N2:dance"])) and kinds()[-1] == "INVALID_ORDER_ACTION"
    assert not robot.receive_order({"orderId": "D"}) and kinds()[-1] == "VALIDATION_FAILURE"
    check("state", vda.state_message(headers.next("state"), transport, robot))
    assert robot.receive_order(order("E", ["N6", "N2", "N3"])) and robot.errors == []                      # a new order clears them
    assert not robot.receive_order(order("F", ["N6", "N2"])) and kinds() == ["OTHER_ORDER_ACTIVE"]
    assert run(plant, transport, robot, 60, lambda: robot.idle) and transport.node == "N3"


def test_cancel_order():
    plant, transport, robot, headers = setup()
    cancel = lambda i: robot.receive_instant_actions(vda.cancel_message(headers.next("instantActions"), f"c-{i}"))
    cancel(0)                                                          # nothing to cancel
    assert robot.instant[0]["actionStatus"] == "FAILED" and robot.errors[0]["errorType"] == "NO_ORDER_TO_CANCEL"
    transport.tote_parts = 2
    robot.receive_order(vda.order_message(headers.next("order"), "T-002", JOB))
    run(plant, transport, robot, 3)                                    # on the edge N6 -> N2
    cancel(1)
    assert robot.instant[1]["actionStatus"] == "RUNNING" and transport.state == "driving"
    assert run(plant, transport, robot, 30, lambda: robot.idle)
    assert transport.node == "N2" and robot.instant[1]["actionStatus"] == "FINISHED"      # it stopped at the next node
    assert [a["actionStatus"] for a in robot.actions] == ["FAILED", "FAILED"] and robot.order_id == "T-002"
    check("state", vda.state_message(headers.next("state"), transport, robot))
    assert robot.receive_order(vda.order_message(headers.next("order"), "T-003", ["N2", "N3", "N4", "N5", "N6"]))

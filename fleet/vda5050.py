"""VDA 5050, version 3.0.1: the names, the topics and the messages this course uses.

VDA 5050 is the interface between mobile robots and a fleet control: MQTT topics with JSON payloads.
    https://github.com/VDA5050/VDA5050

Topic:  vda5050/v3/<manufacturer>/<serialNumber>/<topic>      e.g.  vda5050/v3/PinkLAB/MR-01/state

This file builds messages; it does not talk to a broker. What the course implements is a small part of
the standard: see episodes/18_vda5050/README.md for the list.
"""
import datetime as dt
import math

INTERFACE, MAJOR, VERSION = "vda5050", "v3", "3.0.1"
MANUFACTURER = "PinkLAB"
MAP_ID = "appliance-plant"
# topic -> who publishes it
TOPICS = dict(order="fleet control", instantActions="fleet control", state="mobile robot", connection="mobile robot",
              factsheet="mobile robot", visualization="mobile robot", zoneSet="fleet control", responses="fleet control")


def topic(serial, name, manufacturer=MANUFACTURER):
    return f"{INTERFACE}/{MAJOR}/{manufacturer}/{serial}/{name}"


def timestamp(now=None):
    """ISO 8601 in UTC with milliseconds, as the standard asks: 2026-12-24T08:15:30.123Z"""
    now = now or dt.datetime.now(dt.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


class Headers:
    """The five fields every message starts with. headerId counts the messages of each topic."""

    def __init__(self, serial, manufacturer=MANUFACTURER):
        self.serial, self.manufacturer, self.count = serial, manufacturer, {}

    def next(self, name):
        self.count[name] = self.count.get(name, -1) + 1
        return dict(headerId=self.count[name], timestamp=timestamp(), version=VERSION,
                    manufacturer=self.manufacturer, serialNumber=self.serial)


def connection_message(header, state):
    """state: ONLINE, OFFLINE or CONNECTION_BROKEN (the last will)."""
    return dict(header, connectionState=state)


def state_of_charge(transport):
    """The course has no battery model: a simple line, 0.02 % per meter driven."""
    return round(max(20.0, 95.0 - 0.02 * transport.distance), 1)


def driving(transport):
    """True while the robot drives, and also in the instant between two edges."""
    moving = transport.state == "driving" or bool(transport.tasks and transport.tasks[0][0] == "drive")
    return moving and not getattr(transport, "blocked", False)                # a blocked robot stands (episode 25)


def state_message(header, transport, robot=None):
    """The state of the robot as a VDA 5050 state message. robot: the OrderRobot of episode 19, for the order progress."""
    x, y, yaw = transport.pose
    order = dict(orderId="", orderUpdateId=0, lastNodeSequenceId=0, nodeStates=[], edgeStates=[],
                 actionStates=[], instantActionStates=[], errors=[])          # episode 18: no order
    if robot:
        public = lambda actions: [{k: v for k, v in a.items() if k != "sequenceId"} for a in actions]
        order = dict(orderId=robot.order_id, orderUpdateId=robot.update_id, lastNodeSequenceId=robot.last_seq,
                     nodeStates=list(robot.nodes), edgeStates=list(robot.edges),
                     actionStates=public(robot.actions), instantActionStates=public(robot.instant), errors=list(robot.errors))
    loads = [dict(loadId=f"tote-{transport.delivered + 1}", loadType="tote")] if transport.loaded else []
    return dict(
        header,
        orderId=order["orderId"], orderUpdateId=order["orderUpdateId"],
        lastNodeId=transport.node, lastNodeSequenceId=order["lastNodeSequenceId"],
        nodeStates=order["nodeStates"], edgeStates=order["edgeStates"],
        mobileRobotPosition=dict(x=round(x, 2), y=round(y, 2), theta=round(math.radians(yaw), 4), mapId=MAP_ID, localized=True),
        loads=loads,
        driving=driving(transport), paused=False,
        actionStates=order["actionStates"], instantActionStates=order["instantActionStates"],
        powerSupply=dict(stateOfCharge=state_of_charge(transport), charging=False),
        operatingMode="AUTOMATIC",
        errors=order["errors"],
        safetyState=dict(activeEmergencyStop="NONE", fieldViolation=bool(getattr(transport, "blocked", False))),
    )


def order_message(header, order_id, stops, update_id=0):
    """An order along stops, e.g. ["N6", "N2", "N1:pick", "N2"]: nodes and edges with one shared sequenceId.

    Everything is released: the whole order is the base, there is no horizon.
    """
    nodes, edges = [], []
    for i, stop in enumerate(stops):
        node_id, *kinds = stop.split(":")
        actions = [dict(actionType=kind, actionId=f"{order_id}-{2 * i}-{kind}", blockingType="HARD") for kind in kinds]
        nodes.append(dict(nodeId=node_id, sequenceId=2 * i, released=True, actions=actions))
        if i:
            edges.append(dict(edgeId=f"{nodes[i - 1]['nodeId']}-{node_id}", sequenceId=2 * i - 1, released=True, actions=[]))
    return dict(header, orderId=order_id, orderUpdateId=update_id, nodes=nodes, edges=edges)


def cancel_message(header, action_id, order_id=None):
    """The instant action cancelOrder."""
    action = dict(actionType="cancelOrder", actionId=action_id, blockingType="NONE")
    if order_id:
        action["actionParameters"] = [dict(key="orderId", value=order_id)]
    return dict(header, actions=[action])

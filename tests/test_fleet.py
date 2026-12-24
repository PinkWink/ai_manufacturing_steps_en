from fleet import vda5050 as vda
from fleet.dispatch import Dispatcher
from fleet.robot import OrderedTransport, OrderRobot
from fleet.stations import PALLET_SIZE, Stations
from plant.sim import Plant


class World:
    """The plant, the robot and the fleet control in one loop, without OPC UA and MQTT."""

    def __init__(self):
        self.plant, self.transport, self.headers, self.lines = Plant(paint=False), OrderedTransport(), vda.Headers("MR-01"), []
        self.robot, self.stations = OrderRobot(self.transport), Stations(self.transport)
        self.dispatcher, self.clock, self.connection = Dispatcher(log=self.lines.append), 0.0, "ONLINE"

    def run(self, seconds, until=None, hook=None):
        for _ in range(int(seconds / 0.1)):
            self.plant.step(0.1)
            self.transport.step(self.plant, 0.1)
            self.robot.step()
            self.clock += 0.1
            state = vda.state_message(self.headers.next("state"), self.transport, self.robot)
            for kind, order_id, *stops in self.dispatcher.decide(self.connection, state, self.stations.tote_ready, self.stations.pallet_free, self.clock):
                if kind == "order":
                    self.robot.receive_order(vda.order_message(self.headers.next("order"), order_id, stops[0]))
                else:
                    self.robot.receive_instant_actions(vda.cancel_message(self.headers.next("instantActions"), "c", order_id))
            if hook:
                hook()
            if until and until():
                return True
        return until is None

    def said(self, text):
        return any(text in line for line in self.lines)


def test_a_full_tote_becomes_an_order():
    w = World()
    assert w.dispatcher.transport_stops("N6") == ["N6", "N2", "N1:pick", "N2", "N3", "N4", "N5:drop", "N6"]
    assert w.run(900, lambda: w.transport.delivered == 1 and w.dispatcher.order is None)
    assert w.said("ST-PICK") is False and w.said("order TR-0001 to MR-01") and w.said("TR-0001 accepted")
    assert w.said("TR-0001 pick FINISHED") and w.said("TR-0001 finished, MR-01 at N6")


def test_a_full_pallet_stops_the_orders():
    w = World()
    assert w.run(4000, lambda: w.said("the pallet is full"))
    assert w.stations.on_pallet == PALLET_SIZE and not w.stations.pallet_free
    w.run(300)
    assert w.transport.delivered == PALLET_SIZE and w.transport.node == "N6"          # the robot waits
    w.stations.new_pallet()
    assert w.run(200, lambda: w.transport.delivered == PALLET_SIZE + 1)


def test_the_tote_is_taken_away_and_the_order_is_canceled():
    w = World()
    assert w.run(900, lambda: w.dispatcher.order and w.dispatcher.order["accepted"] and w.transport.distance > 3)
    w.stations.take_tote()
    assert w.run(120, lambda: w.said("HOME-0002 finished"))
    assert w.said("cancelOrder for TR-0001") and w.said("TR-0001 canceled, MR-01 at N2") and w.transport.node == "N6"
    assert w.transport.delivered == 0


def test_no_orders_for_a_robot_that_is_not_online():
    w = World()
    w.connection = "CONNECTION_BROKEN"
    w.run(600)
    assert w.said("MR-01 is CONNECTION_BROKEN: no orders") and w.transport.distance == 0 and w.dispatcher.count == 0
    w.connection = "ONLINE"
    assert w.run(200, lambda: w.transport.delivered == 1)


def test_an_order_without_an_answer_is_sent_again():
    d, lines = Dispatcher(log=lambda line: lines.append(line)), []
    idle = dict(orderId="", lastNodeId="N6", nodeStates=[], edgeStates=[], actionStates=[], errors=[])
    assert d.decide("ONLINE", idle, True, True, 0.0)[0][:2] == ("order", "TR-0001")
    assert d.decide("ONLINE", idle, True, True, 2.0) == []
    assert d.decide("ONLINE", idle, True, True, 3.5)[0][:2] == ("order", "TR-0001")          # the same orderId
    d.decide("ONLINE", idle, True, True, 7.0)
    assert d.decide("ONLINE", idle, True, True, 10.5) == [] and d.order is None and "giving up" in lines[-1]

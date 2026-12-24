"""The decisions of the fleet control, without any network: what to send to the robot, and when.

    dispatcher = Dispatcher()
    commands = dispatcher.decide(connection, state, tote_ready, pallet_free, now)
        connection   the last connectionState of the robot, e.g. "ONLINE"
        state        its last state message (a dict), or None
        commands     a list: ("order", orderId, stops)  or  ("cancel", orderId)

control.py feeds it from OPC UA and MQTT, and sends what it returns.
"""
from plant import layout
from plant.transport import Graph

RESEND_S, TRIES, RETRY_S = 3.0, 3, 10.0      # no answer: send again; rejected: wait before the next order
DONE = ("FINISHED", "FAILED")


def is_idle(state):
    """The rule of the standard: nothing ahead, and no action waiting or running."""
    return not state["nodeStates"] and not state["edgeStates"] and all(a["actionStatus"] in DONE for a in state["actionStates"])


class Dispatcher:
    def __init__(self, robot="MR-01", graph=None, log=print):
        self.robot, self.graph, self.log = robot, graph or Graph(), log
        self.count = 0
        self.order = None                 # the order we sent and still wait for
        self._note, self.wait_until = None, 0.0

    def note(self, text):
        """A line for the log, once."""
        if text != self._note:
            self._note = text
            if text:
                self.log(text)

    # ---- the route: the fleet control plans it, the robot only follows --------------------
    def transport_stops(self, at):
        to_pick = self.graph.route(at, layout.PICK_NODE)
        to_drop = self.graph.route(layout.PICK_NODE, layout.DROP_NODE)
        home = self.graph.route(layout.DROP_NODE, layout.PARK_NODE)
        return to_pick[:-1] + [to_pick[-1] + ":pick"] + to_drop[1:-1] + [to_drop[-1] + ":drop"] + home[1:]

    def _send(self, kind, stops, now):
        self.count += 1
        self.order = dict(id=f"{'TR' if kind == 'transport' else 'HOME'}-{self.count:04d}", kind=kind, stops=stops,
                          sent=now, tries=1, accepted=False, canceled=False, actions={})
        self.note(None)
        self.log(f"order {self.order['id']} to {self.robot}: {' '.join(stops)}")
        return [("order", self.order["id"], stops)]

    # ---- one decision ---------------------------------------------------------------------
    def decide(self, connection, state, tote_ready, pallet_free, now):
        if connection != "ONLINE":
            self.note(f"{self.robot} is {connection or 'not connected'}: no orders")
            return []
        if state is None or now < self.wait_until:
            return []
        o = self.order
        if o and not o["accepted"]:
            return self._wait_for_answer(o, state, now)
        if o:
            return self._follow(o, state, tote_ready)
        if not is_idle(state):
            return []                                                   # the robot works on an order that is not ours
        at = state["lastNodeId"]
        if at != layout.PARK_NODE:
            return self._send("home", self.graph.route(at, layout.PARK_NODE), now)
        if tote_ready and pallet_free:
            return self._send("transport", self.transport_stops(at), now)
        if tote_ready:
            self.note("a tote is ready, but the pallet is full: waiting")
        else:
            self.note(f"{self.robot} waits at Park")
        return []

    def _wait_for_answer(self, o, state, now):
        """There is no reply to an order: the answer is the orderId in the state, or an error."""
        if state["orderId"] == o["id"]:
            o["accepted"] = True
            self.log(f"{o['id']} accepted")
            return []
        mine = [e for e in state["errors"] if any(r["referenceValue"] == o["id"] for r in e.get("errorReferences", []))]
        if mine:
            self.log(f"{o['id']} rejected: {mine[-1]['errorType']}")
            self.order, self.wait_until = None, now + RETRY_S
        elif now - o["sent"] > RESEND_S:
            if o["tries"] >= TRIES:
                self.log(f"{o['id']}: no answer, giving up")
                self.order = None
            else:
                o["tries"], o["sent"] = o["tries"] + 1, now
                self.log(f"{o['id']}: no answer, sending it again")
                return [("order", o["id"], o["stops"])]                 # same orderId, same content: the robot ignores a duplicate
        return []

    def _follow(self, o, state, tote_ready):
        if state["orderId"] != o["id"]:
            return []
        for a in state["actionStates"]:                                 # report what changed
            if o["actions"].get(a["actionId"]) != a["actionStatus"]:
                o["actions"][a["actionId"]] = a["actionStatus"]
                if a["actionStatus"] != "WAITING":
                    self.log(f"{o['id']} {a.get('actionType', '?')} {a['actionStatus']}")
        waiting_pick = any(a.get("actionType") == "pick" and a["actionStatus"] == "WAITING" for a in state["actionStates"])
        if o["kind"] == "transport" and not o["canceled"] and waiting_pick and not tote_ready:
            o["canceled"] = True                                        # the handshake broke: nothing to pick up any more
            self.log(f"the tote at Pick is gone: cancelOrder for {o['id']}")
            return [("cancel", o["id"])]
        if is_idle(state):
            self.log(f"{o['id']} {'canceled' if o['canceled'] else 'finished'}, {self.robot} at {state['lastNodeId']}")
            self.order = None
        return []

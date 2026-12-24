"""The robot side of VDA 5050 orders: take an order, drive it node by node, report the progress.

    transport = OrderedTransport()            # the robot of episode 17, without a will of its own
    robot = OrderRobot(transport)
    robot.receive_order(message)              # from the topic order
    robot.receive_instant_actions(message)    # from the topic instantActions (cancelOrder)
    robot.step()                              # every frame, after transport.step(plant, dt)

What it reports is in robot.nodes, robot.edges, robot.actions, robot.instant, robot.errors;
fleet/vda5050.py turns that into the state message.

Not implemented: order updates, edge actions, pause, and most of the error handling of the standard.
"""
from plant.transport import LOAD_S, UNLOAD_S, Transport

ACTIONS = {"pick": ("load", LOAD_S), "drop": ("unload", UNLOAD_S)}      # action type -> task of the transport model
DONE = ("FINISHED", "FAILED")


class OrderedTransport(Transport):
    """The robot of episode 17 without a will of its own: a full tote does not start a job any more."""

    def step(self, plant, dt):
        events = []
        self._count_good_parts(plant)
        left = dt
        while left > 1e-9 and (self.tasks or self.state != "idle"):
            left = self._work(left, plant, events)
        return events

    def call(self):
        return False                          # the button of episode 17 does nothing: orders come over MQTT


class OrderRobot:
    def __init__(self, transport):
        self.t = transport
        self.order_id, self.update_id, self.last_seq = "", 0, 0
        self.nodes, self.edges = [], []       # what is still ahead: the nodeStates and edgeStates
        self.actions, self.instant = [], []   # the actionStates and instantActionStates
        self.errors = []
        self.version = 0                      # counts the changes: the client publishes a state when it moves
        self._doing = self._cancel = self._content = None

    # ---- what the state message needs --------------------------------------------------
    @property
    def idle(self):
        return not self.nodes and not self.edges and all(a["actionStatus"] in DONE for a in self.actions)

    def _changed(self):
        self.version += 1

    def _error(self, kind, level="WARNING", text="", **references):
        self.errors.append(dict(errorType=kind, errorLevel=level, errorDescription=text,
                                errorReferences=[dict(referenceKey=k, referenceValue=str(v)) for k, v in references.items()]))
        self._changed()
        return False

    # ---- an order arrives ---------------------------------------------------------------
    def receive_order(self, message):
        """Take the order, or reject it with an error in the state. Returns True if it was taken."""
        try:
            order_id, update_id = message["orderId"], message["orderUpdateId"]
            nodes = sorted(message["nodes"], key=lambda n: n["sequenceId"])
            edges = sorted(message["edges"], key=lambda e: e["sequenceId"])
            content = [(n["nodeId"], n["sequenceId"], n["released"], [(a["actionId"], a["actionType"]) for a in n["actions"]])
                       for n in nodes] + [(e["edgeId"], e["sequenceId"], e["released"], len(e["actions"])) for e in edges]
        except (KeyError, TypeError):
            return self._error("VALIDATION_FAILURE", text="a field is missing")
        ref = dict(orderId=order_id, orderUpdateId=update_id)
        if order_id == self.order_id:                                  # the order we have, once more
            if update_id < self.update_id:
                return self._error("OUTDATED_ORDER_UPDATE", **ref)
            if update_id == self.update_id:
                return False if content == self._content else self._error("SAME_ORDER_UPDATE_ID", **ref)
            return self._error("ORDER_UPDATE_NOT_SUPPORTED", text="this robot takes whole orders only (not a VDA 5050 error type)", **ref)
        if not self.idle:
            return self._error("OTHER_ORDER_ACTIVE", orderId=order_id)
        if (not nodes or len(edges) != len(nodes) - 1
                or [n["sequenceId"] for n in nodes] != list(range(0, 2 * len(nodes), 2))
                or [e["sequenceId"] for e in edges] != list(range(1, 2 * len(nodes) - 1, 2))):
            return self._error("VALIDATION_FAILURE", text="nodes and edges do not form one sequence", **ref)
        if nodes[0]["nodeId"] != self.t.node or self.t.target is not None:
            return self._error("START_NODE_OUT_OF_RANGE", text=f"the robot is at {self.t.node}", orderId=order_id)
        graph = self.t.graph
        for a, b in zip(nodes, nodes[1:]):
            if a["nodeId"] not in graph.next or b["nodeId"] not in graph.next[a["nodeId"]]:
                return self._error("NO_ROUTE_TO_TARGET", text=f"no edge {a['nodeId']} -> {b['nodeId']}", orderId=order_id)
        for item in nodes + edges:
            for action in item["actions"]:
                if action["actionType"] not in ACTIONS or "edgeId" in item:
                    return self._error("INVALID_ORDER_ACTION", text=f"{action['actionType']} is not possible here",
                                       actionId=action["actionId"], orderId=order_id)
        # the order is taken
        self.order_id, self.update_id, self._content = order_id, update_id, content
        self.last_seq, self.errors, self._doing = 0, [], None
        self.nodes = [dict(nodeId=n["nodeId"], sequenceId=n["sequenceId"], released=n["released"]) for n in nodes[1:]]
        self.edges = [dict(edgeId=e["edgeId"], sequenceId=e["sequenceId"], released=e["released"]) for e in edges]
        self.actions = [dict(actionId=a["actionId"], actionType=a["actionType"], actionStatus="WAITING", sequenceId=n["sequenceId"])
                        for n in nodes for a in n["actions"]]
        self._changed()
        return True

    # ---- instant actions ----------------------------------------------------------------
    def receive_instant_actions(self, message):
        for action in message.get("actions", []):
            state = dict(actionId=action.get("actionId", ""), actionType=action.get("actionType", ""), actionStatus="FAILED")
            self.instant.append(state)
            if state["actionType"] != "cancelOrder":
                self._error("INVALID_INSTANT_ACTION", actionId=state["actionId"])
                continue
            wanted = {p["key"]: p["value"] for p in action.get("actionParameters", [])}.get("orderId", self.order_id)
            if self.idle or wanted != self.order_id:
                self._error("NO_ORDER_TO_CANCEL", actionId=state["actionId"])
                continue
            state["actionStatus"] = "RUNNING"                           # until the robot stands still
            self._cancel = state
            for a in self.actions:
                if a["actionStatus"] == "WAITING":
                    a["actionStatus"] = "FAILED"
            self._changed()

    # ---- one step -----------------------------------------------------------------------
    def step(self):
        t = self.t
        if t.tasks or t.state != "idle":
            return                                                     # still driving, loading or unloading
        if self._doing:                                                # what it was doing is done
            kind, what, ok = self._doing
            self._doing = None
            if kind == "action":
                what["actionStatus"] = "FINISHED" if ok() else "FAILED"
            else:                                                      # a node is traversed
                node = self.nodes.pop(0)
                self.edges.pop(0)
                self.last_seq = node["sequenceId"]
            self._changed()
        if self._cancel:                                               # it stands still: the order is cleared
            self.nodes, self.edges = [], []
            self._cancel["actionStatus"], self._cancel = "FINISHED", None
            self._changed()
            return
        for action in self.actions:                                    # an action that waits on this node
            if action["sequenceId"] == self.last_seq and action["actionStatus"] == "WAITING":
                was_loaded = t.loaded
                t.tasks = [ACTIONS[action["actionType"]]]
                action["actionStatus"] = "RUNNING"
                ok = (lambda: t.loaded) if action["actionType"] == "pick" else (lambda: was_loaded)
                self._doing = ("action", action, ok)
                self._changed()
                return
        if self.nodes and self.nodes[0]["released"] and self.edges[0]["released"]:
            t.tasks = [("drive", self.nodes[0]["nodeId"])]             # on to the next node
            self._doing = ("drive", None, None)

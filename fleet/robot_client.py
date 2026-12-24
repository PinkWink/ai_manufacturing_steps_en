"""The MQTT side of the mobile robot: it reports its connection and its state as VDA 5050 messages.

    client = RobotClient(transport)          # connects, sets the last will, says ONLINE
    client = RobotClient(transport, robot)   # episode 19: also listens for order and instantActions
    client.update()                          # every frame: publishes the state when something changed
    client.close()                           # says OFFLINE

connection: QoS 1, retained.  state: QoS 0, on events and at least every 30 seconds.
"""
import json
import queue
import time

import paho.mqtt.client as mqtt

from . import vda5050 as vda

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
STATE_EVERY_S = 30.0


class RobotClient:
    def __init__(self, transport, robot=None, host=MQTT_HOST, port=MQTT_PORT):
        self.transport, self.robot, self.headers = transport, robot, vda.Headers(transport.id)
        self.inbox = queue.Queue()                 # messages arrive in the thread of the MQTT client
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"robot-{transport.id}")
        self._topic = lambda name: vda.topic(transport.id, name)
        broken = vda.connection_message(self.headers.next("connection"), "CONNECTION_BROKEN")
        self.mqtt.will_set(self._topic("connection"), json.dumps(broken), qos=1, retain=True)      # the last will
        if robot:
            self.mqtt.on_connect = lambda c, *_: c.subscribe([(self._topic("order"), 0), (self._topic("instantActions"), 0)])
            self.mqtt.on_message = lambda c, u, m: self.inbox.put((m.topic.rsplit("/", 1)[-1], m.payload))
        self.mqtt.connect(host, port, keepalive=10)
        self.mqtt.loop_start()
        self._say("ONLINE")
        self._last, self._sent = None, 0.0

    def _say(self, state):
        message = vda.connection_message(self.headers.next("connection"), state)
        return self.mqtt.publish(self._topic("connection"), json.dumps(message), qos=1, retain=True)

    def update(self):
        """Publish the state if an event happened, or if the last one is 30 s old."""
        t = self.transport
        while self.robot and not self.inbox.empty():                      # orders and instant actions, in the main thread
            name, payload = self.inbox.get()
            try:
                message = json.loads(payload)
            except ValueError:
                message = None                                            # not JSON: the robot reports VALIDATION_FAILURE
            (self.robot.receive_order if name == "order" else self.robot.receive_instant_actions)(message or {})
        if self.robot:
            self.robot.step()
        events = (vda.driving(t), t.node, t.loaded, self.robot and self.robot.version)   # driving, lastNodeId, loads, the order
        if events != self._last or time.monotonic() - self._sent >= STATE_EVERY_S:
            self._last, self._sent = events, time.monotonic()
            message = vda.state_message(self.headers.next("state"), t, self.robot)
            self.mqtt.publish(self._topic("state"), json.dumps(message), qos=0)

    def close(self):
        self._say("OFFLINE").wait_for_publish(3)
        self.mqtt.loop_stop()
        self.mqtt.disconnect()

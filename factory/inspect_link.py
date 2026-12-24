"""Episode 38: the factory sends the pictures of the inspection camera over MQTT and listens for the verdicts.

    link = InspectionLink()
    link.send(panel_no, time, image)        # the picture goes to whoever inspects it
    for verdict in link.verdicts(): ...     # {"panel_no", "value": score, "alarm", "cnn"}, as they arrive

The factory does not know the networks. Without an inspector there is simply no verdict.
"""
import json
import queue

import paho.mqtt.client as mqtt

from ml import camera_link

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883


class InspectionLink:
    def __init__(self, host=MQTT_HOST, port=MQTT_PORT):
        self._inbox = queue.Queue()                    # messages arrive in the thread of the MQTT client
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="factory-paint-inspection")
        self.mqtt.on_connect = lambda c, *_: c.subscribe(camera_link.VERDICT_TOPIC, qos=1)
        self.mqtt.on_message = lambda c, u, m: self._inbox.put(m.payload)
        self.mqtt.connect(host, port)
        self.mqtt.loop_start()

    def send(self, panel_no, when, image):
        self.mqtt.publish(camera_link.CAMERA_TOPIC, camera_link.picture_message(panel_no, when.isoformat(), image), qos=1)

    def verdicts(self):
        out = []
        while not self._inbox.empty():
            try:
                out.append(json.loads(self._inbox.get()))
            except ValueError:
                pass
        return out

    def close(self):
        self.mqtt.loop_stop()
        self.mqtt.disconnect()

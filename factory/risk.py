"""Episode 31: the factory listens for the predictions of the defect model (MQTT).

    feed = RiskFeed()                      # subscribes to plant/+/+/Prediction/DefectRisk
    feed.latest("IMM-02", shot_no)         # the prediction for that shot, or None
    feed.close()

The factory knows nothing about the model. It only shows a value that somebody publishes.
"""
import json

import paho.mqtt.client as mqtt

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
TOPIC = "plant/+/+/Prediction/DefectRisk"


class RiskFeed:
    def __init__(self, host=MQTT_HOST, port=MQTT_PORT):
        self.last = {}                                  # equipment -> {"time", "value", "shot_no", "alarm"}
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="factory-risk-display")
        self.mqtt.on_connect = lambda c, *_: c.subscribe(TOPIC, qos=1)
        self.mqtt.on_message = self._message            # runs in the thread of the MQTT client: only store
        self.mqtt.connect(host, port)
        self.mqtt.loop_start()

    def _message(self, client, userdata, message):
        try:
            self.last[message.topic.split("/")[2]] = json.loads(message.payload)
        except ValueError:
            pass

    def latest(self, equipment, shot_no):
        """The prediction for the last shot of this machine. None while there is none, or if it is an old one."""
        p = self.last.get(equipment)
        return p if p and p.get("shot_no") == shot_no else None

    def close(self):
        self.mqtt.loop_stop()
        self.mqtt.disconnect()

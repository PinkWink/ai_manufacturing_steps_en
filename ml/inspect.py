"""Episode 38 - the two networks at work: every picture of the paint inspection camera gets a verdict.

    python -m ml.inspect            ./scripts/plant inspect

Like the predictor of episode 31, the inspector is one more client of the data layer. It reads pictures from MQTT
and publishes a verdict; the factory only shows it.

    autoencoder (episode 36)   is this good paint?        -> a score, and an alarm above the threshold
    CNN (episode 35)           which defect could it be?  -> good, sag or pinhole

Needs the files of episodes 35 and 36 (data/paint_cnn.pt, data/paint_autoencoder.pt) and the pictures of
episode 32 (data/images/paint): the threshold is set on the good panels among them.
"""
import os
import time
from datetime import datetime

import numpy as np

from . import camera_link, vision

MQTT_HOST, MQTT_PORT = "127.0.0.1", 1883
PICTURES = "data/images/paint"


class Inspector:
    """Judges one picture. No MQTT in here."""

    def __init__(self, device=None, pictures=PICTURES):
        import torch
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.cnn = vision.paint_cnn().to(self.device)
        self.cnn.load_state_dict(torch.load(vision.CNN_FILE, map_location=self.device))
        self.autoencoder = vision.paint_autoencoder().to(self.device)
        self.autoencoder.load_state_dict(torch.load(vision.AUTOENCODER_FILE, map_location=self.device))
        self.cnn.eval(), self.autoencoder.eval()
        labels, good = vision.load(pictures)                             # the threshold: as in episode 36
        cut = int(len(labels) * 0.6)
        good = good[:cut][(labels["label"][:cut] == "good").to_numpy()]
        self.threshold = float(np.percentile(self.scores(good), 99))

    def scores(self, gray):
        """gray: pictures (count, 256, 256) from 0 to 1. Returns the autoencoder score of each."""
        import torch.nn.functional as F
        x = vision.prepare(gray).to(self.device)
        out = []
        with self.torch.no_grad():
            for i in range(0, len(x), 50):
                difference = F.avg_pool2d((self.autoencoder(x[i:i + 50]) - x[i:i + 50]).abs(), 3, stride=1, padding=1)[:, 0]
                out.append((difference * vision.panel_mask(x[i:i + 50])).amax(dim=(1, 2)))
        return self.torch.cat(out).cpu().numpy()

    def judge(self, image):
        """image: uint8 (256, 256, 3) as the camera took it. Returns dict(score, alarm, cnn)."""
        gray = np.asarray(image, dtype=np.float32).mean(axis=2)[None] / 255
        score = float(self.scores(gray)[0])
        with self.torch.no_grad():
            cnn = vision.KINDS[int(self.cnn(vision.prepare(gray).to(self.device)).argmax(dim=1))]
        return dict(score=score, alarm=score > self.threshold or cnn != "good", cnn=cnn)


def main():
    import paho.mqtt.client as mqtt
    missing = [f for f in (vision.CNN_FILE, vision.AUTOENCODER_FILE, PICTURES + "/labels.csv") if not os.path.exists(f)]
    if missing:
        print("missing: " + ", ".join(missing) + "\nrun the notebooks of episodes 32, 35 and 36 first")
        return
    inspector = Inspector()
    counts = dict(pictures=0, alarms=0)

    def on_message(client, userdata, message):
        panel_no, when, image = camera_link.read_picture_message(message.payload)
        verdict = inspector.judge(image)
        client.publish(camera_link.VERDICT_TOPIC, qos=1,
                       payload=camera_link.verdict_message(panel_no, when, verdict["score"], verdict["alarm"], verdict["cnn"]))
        counts["pictures"] += 1
        counts["alarms"] += verdict["alarm"]
        print(f"{datetime.fromisoformat(when):%H:%M:%S}  VI-02  panel {panel_no:>4}   score {verdict['score']:.3f}   CNN: {verdict['cnn']:<8}"
              + ("ALARM" if verdict["alarm"] else ""), flush=True)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="paint-inspector")
    client.on_connect = lambda c, *_: c.subscribe(camera_link.CAMERA_TOPIC, qos=1)
    client.on_message = on_message
    try:
        client.connect(MQTT_HOST, MQTT_PORT)
    except OSError:
        print(f"no MQTT broker at {MQTT_HOST}:{MQTT_PORT} - start it first: ./scripts/plant up mqtt")
        return
    print(f"inspector: autoencoder (alarm above {inspector.threshold:.3f}) and CNN on {inspector.device}   "
          f"waiting for pictures on mqtt://{MQTT_HOST}:{MQTT_PORT}   Ctrl+C stops", flush=True)
    client.loop_start()
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    client.loop_stop()
    print(f"\n{counts['pictures']} pictures, {counts['alarms']} alarms")


if __name__ == "__main__":
    main()

"""Episode 38: how a picture of the inspection camera travels over MQTT, and how the verdict comes back.

    factory  --  plant/PaintLine/VI-02/camera            {"time", "panel_no", "png": the picture as base64}  -->  inspector
    factory  <--  plant/PaintLine/VI-02/Inspection/Score  {"time", "value": score, "panel_no", "alarm", "cnn"}  --  inspector

Nothing in here needs PyTorch or Isaac Sim: both sides import it.
"""
import base64
import io
import json

import numpy as np

CAMERA_TOPIC = "plant/PaintLine/VI-02/camera"                 # four levels: the recorder of episode 15 leaves it alone
VERDICT_TOPIC = "plant/PaintLine/VI-02/Inspection/Score"      # five levels, with a value: it is stored like any tag


def picture_message(panel_no, when, image):
    """image: uint8 array (height, width, 3). Returns the payload for CAMERA_TOPIC."""
    from PIL import Image
    data = io.BytesIO()
    Image.fromarray(np.asarray(image, dtype=np.uint8)).save(data, format="PNG")           # PNG loses nothing
    return json.dumps(dict(time=when, panel_no=int(panel_no), png=base64.b64encode(data.getvalue()).decode("ascii")))


def read_picture_message(payload):
    """Returns (panel_no, time, image as uint8 array)."""
    from PIL import Image
    message = json.loads(payload)
    image = np.asarray(Image.open(io.BytesIO(base64.b64decode(message["png"]))).convert("RGB"))
    return message["panel_no"], message["time"], image


def verdict_message(panel_no, when, score, alarm, cnn):
    return json.dumps(dict(time=when, value=round(float(score), 4), panel_no=int(panel_no), alarm=bool(alarm), cnn=cnn))

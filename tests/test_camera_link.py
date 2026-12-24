import json

import numpy as np

from ml import camera_link


def test_a_picture_survives_the_trip():
    rng = np.random.default_rng(0)
    image = rng.integers(0, 256, (256, 256, 3), dtype=np.uint8)
    payload = camera_link.picture_message(17, "2027-01-11T08:30:00", image)
    panel_no, when, back = camera_link.read_picture_message(payload)
    assert (panel_no, when) == (17, "2027-01-11T08:30:00") and back.dtype == np.uint8 and np.array_equal(back, image)


def test_a_verdict_is_a_tag_with_a_value():
    message = json.loads(camera_link.verdict_message(17, "2027-01-11T08:30:00", 0.31234567, True, "sag"))
    assert message == dict(time="2027-01-11T08:30:00", value=0.3123, panel_no=17, alarm=True, cnn="sag")
    assert len(camera_link.VERDICT_TOPIC.split("/")) == 5 and len(camera_link.CAMERA_TOPIC.split("/")) == 4

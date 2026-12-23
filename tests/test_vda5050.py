import json
from pathlib import Path

import pytest

from fleet import vda5050 as vda
from plant.sim import Plant
from plant.transport import Transport

jsonschema = pytest.importorskip("jsonschema")
SCHEMAS = Path(__file__).resolve().parents[1] / "fleet" / "schemas"


def check(name, message):
    schema = json.loads((SCHEMAS / f"{name}.schema").read_text())
    jsonschema.validate(json.loads(json.dumps(message)), schema)


def test_topic_and_header():
    assert vda.topic("MR-01", "state") == "vda5050/v3/PinkLAB/MR-01/state"
    headers = vda.Headers("MR-01")
    assert [headers.next("state")["headerId"] for _ in range(3)] == [0, 1, 2]
    assert headers.next("connection")["headerId"] == 0                 # counted per topic
    assert headers.next("state")["timestamp"].endswith("Z")


def test_messages_fit_the_official_schemas():
    headers, plant, transport = vda.Headers("MR-01"), Plant(paint=False), Transport()
    for state in ("ONLINE", "OFFLINE", "CONNECTION_BROKEN"):
        check("connection", vda.connection_message(headers.next("connection"), state))
    check("state", vda.state_message(headers.next("state"), transport))           # idle at Park
    transport.tote_parts = 3                                                   # something to carry
    transport.call()
    for _ in range(250):                                                       # 25 s: loaded and driving
        plant.step(0.1)
        transport.step(plant, 0.1)
    message = vda.state_message(headers.next("state"), transport)
    assert message["driving"] and message["loads"]
    check("state", message)

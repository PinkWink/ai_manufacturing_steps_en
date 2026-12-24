"""Episode 24 - the gateway on a bad network.

BadLink stands between the gateway and the broker. The gateway itself is not changed: it calls publish()
as always, and the link decides what happens to the message.

    outage      the link is down: nothing gets through, the messages of that time are lost
    duplicate   acknowledgements are lost, so events (QoS 1, "at least once") are sent a second time
    clock       the clock of one device is wrong: its time stamps are shifted

    python -m datalayer.gateway_faults          instead of  python -m datalayer.gateway
    ./scripts/plant run --backfill 3 --faults link
"""
import asyncio
import datetime as dt
import json
import logging
from dataclasses import dataclass

from .gateway import Gateway


@dataclass
class LinkFault:
    name: str
    kind: str                   # outage / duplicate / clock
    start_h: float              # hours after the first message
    end_h: float = None         # None: it stays
    equipment: str = None       # clock: whose clock
    shift_s: float = 0.0        # clock: seconds added to the time stamp

    def active(self, hours):
        return hours >= self.start_h and (self.end_h is None or hours < self.end_h)


LINK_FAULTS = (
    LinkFault("link down", "outage", 0.6, 0.7),
    LinkFault("acknowledgements lost", "duplicate", 1.3, 1.6),
    LinkFault("clock of the inspection station is behind", "clock", 2.1, equipment="VI-01", shift_s=-75.0),
)


class BadLink:
    """Looks like the MQTT client to the gateway. Every other call goes straight through."""

    def __init__(self, client, faults=LINK_FAULTS):
        self.client, self.faults = client, list(faults)
        self.first = None                                 # time stamp of the first message: the faults count from here
        self.count = dict(lost=0, duplicated=0, shifted=0)

    def __getattr__(self, name):
        return getattr(self.client, name)

    def publish(self, topic, payload=None, qos=0, retain=False):
        try:
            data = json.loads(payload)
            stamp = dt.datetime.fromisoformat(data["time"])
        except (TypeError, ValueError, KeyError):
            return self.client.publish(topic, payload, qos, retain)        # e.g. the status "online": no time stamp
        self.first = self.first or stamp
        hours = (stamp - self.first).total_seconds() / 3600
        levels, copies = topic.split("/"), 1
        for fault in self.faults:
            if not fault.active(hours):
                continue
            if fault.kind == "outage":
                self.count["lost"] += 1
                return None                                               # the message never reaches the broker
            if fault.kind == "duplicate" and "events" in levels:
                copies = 2
                self.count["duplicated"] += 1
            if fault.kind == "clock" and fault.equipment in levels:
                data["time"] = (stamp + dt.timedelta(seconds=fault.shift_s)).isoformat()
                payload = json.dumps(data)
                self.count["shifted"] += 1
        for _ in range(copies):
            result = self.client.publish(topic, payload, qos, retain)
        return result


if __name__ == "__main__":
    logging.getLogger("asyncua").setLevel(logging.ERROR)
    gateway = Gateway()
    gateway.mqtt = BadLink(gateway.mqtt)                  # the only change: the link
    try:
        asyncio.run(gateway.run())
    except KeyboardInterrupt:
        pass

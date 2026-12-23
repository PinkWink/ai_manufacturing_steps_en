"""VDA 5050, version 3.0.1: the names, the topics and the messages this course uses.

VDA 5050 is the interface between mobile robots and a fleet control: MQTT topics with JSON payloads.
    https://github.com/VDA5050/VDA5050

Topic:  vda5050/v3/<manufacturer>/<serialNumber>/<topic>      e.g.  vda5050/v3/PinkLAB/MR-01/state

This file builds messages; it does not talk to a broker. What the course implements is a small part of
the standard: see episodes/18_vda5050/README.md for the list.
"""
import datetime as dt
import math

INTERFACE, MAJOR, VERSION = "vda5050", "v3", "3.0.1"
MANUFACTURER = "PinkLAB"
MAP_ID = "appliance-plant"
# topic -> who publishes it
TOPICS = dict(order="fleet control", instantActions="fleet control", state="mobile robot", connection="mobile robot",
              factsheet="mobile robot", visualization="mobile robot", zoneSet="fleet control", responses="fleet control")


def topic(serial, name, manufacturer=MANUFACTURER):
    return f"{INTERFACE}/{MAJOR}/{manufacturer}/{serial}/{name}"


def timestamp(now=None):
    """ISO 8601 in UTC with milliseconds, as the standard asks: 2026-12-24T08:15:30.123Z"""
    now = now or dt.datetime.now(dt.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


class Headers:
    """The five fields every message starts with. headerId counts the messages of each topic."""

    def __init__(self, serial, manufacturer=MANUFACTURER):
        self.serial, self.manufacturer, self.count = serial, manufacturer, {}

    def next(self, name):
        self.count[name] = self.count.get(name, -1) + 1
        return dict(headerId=self.count[name], timestamp=timestamp(), version=VERSION,
                    manufacturer=self.manufacturer, serialNumber=self.serial)


def connection_message(header, state):
    """state: ONLINE, OFFLINE or CONNECTION_BROKEN (the last will)."""
    return dict(header, connectionState=state)


def state_of_charge(transport):
    """The course has no battery model: a simple line, 0.02 % per meter driven."""
    return round(max(20.0, 95.0 - 0.02 * transport.distance), 1)


def state_message(header, transport):
    """The state of the robot of episode 17 as a VDA 5050 state message. No order yet: that comes in episode 19."""
    x, y, yaw = transport.pose
    loads = [dict(loadId=f"tote-{transport.delivered + 1}", loadType="tote")] if transport.loaded else []
    return dict(
        header,
        orderId="", orderUpdateId=0,                                   # no VDA 5050 order is active
        lastNodeId=transport.node, lastNodeSequenceId=0,
        nodeStates=[], edgeStates=[],
        mobileRobotPosition=dict(x=round(x, 2), y=round(y, 2), theta=round(math.radians(yaw), 4), mapId=MAP_ID, localized=True),
        loads=loads,
        driving=transport.state == "driving", paused=False,
        actionStates=[], instantActionStates=[],
        powerSupply=dict(stateOfCharge=state_of_charge(transport), charging=False),
        operatingMode="AUTOMATIC",
        errors=[],
        safetyState=dict(activeEmergencyStop="NONE", fieldViolation=False),
    )

"""Episode 20 - the plant server with the signals of the two transport stations.

StationServer is ControlServer (episode 12) plus one more area:

    AppliancePlant / Transport / ST-PICK / Handshake / ToteReady
                               / ST-DROP / Handshake / PalletFree

    ./scripts/plant read ST-PICK.Handshake.ToteReady ST-DROP.Handshake.PalletFree
"""
import datetime as dt

from asyncua import ua

from datalayer import tags
from datalayer.control_server import ControlServer
from datalayer.opcua_server import _variant
from .stations import DROP_ID, PICK_ID

SIGNALS = {PICK_ID: "ToteReady", DROP_ID: "PalletFree"}


class StationServer(ControlServer):
    def __init__(self, plant, stations, endpoint=tags.ENDPOINT):
        super().__init__(plant, endpoint)
        self.stations = stations

    async def _build(self):
        await super()._build()
        plant_obj = await self.server.nodes.objects.get_child([f"{self.ns}:AppliancePlant"])
        area = await plant_obj.add_object(self.ns, "Transport")
        stamp = self.plant.now
        stamp = stamp.astimezone(dt.timezone.utc) if stamp.tzinfo else stamp          # plant time, as for every other tag
        for station, signal in SIGNALS.items():
            group = await (await area.add_object(self.ns, station)).add_object(self.ns, "Handshake")
            nid = ua.NodeId(tags.node_id(station, "Handshake", signal), self.ns)
            value = self.stations.tote_ready if signal == "ToteReady" else self.stations.pallet_free
            node = await group.add_variable(nid, ua.QualifiedName(signal, self.ns), _variant(value))
            await node.write_value(ua.DataValue(_variant(value), SourceTimestamp=stamp, ServerTimestamp=stamp))
            self.nodes[(station, "Handshake", signal)] = node
            self._signals[(station, "Handshake", signal)] = value                  # sent again only when it changes

    def _collect(self, events):
        changes, happened, stamp = super()._collect(events)
        self._signal(changes, PICK_ID, "ToteReady", self.stations.tote_ready)        # sent when it changes
        self._signal(changes, DROP_ID, "PalletFree", self.stations.pallet_free)
        return changes, happened, stamp

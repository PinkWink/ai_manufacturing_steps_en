"""The two stations of the transport, as the fleet control sees them: two signals.

    ToteReady    at Pick: a full tote waits
    PalletFree   at Drop: there is room for one more tote

Plain Python. The OPC UA side is in station_server.py.
"""
PALLET_SIZE = 4            # totes on one pallet
PICK_ID, DROP_ID = "ST-PICK", "ST-DROP"


class Stations:
    def __init__(self, transport):
        self.t = transport
        self._carried_away = 0                 # totes on pallets that were already taken away

    @property
    def tote_ready(self):
        return self.t.full_totes > 0

    @property
    def on_pallet(self):
        return self.t.delivered - self._carried_away

    @property
    def pallet_free(self):
        return self.on_pallet < PALLET_SIZE

    # ---- what a person at the station can do (the buttons of the panel) -----------------
    def new_pallet(self):
        """A forklift takes the pallet away and puts an empty one down."""
        self._carried_away = self.t.delivered

    def take_tote(self):
        """Somebody carries the full tote away by hand."""
        if self.t.full_totes:
            self.t.full_totes -= 1

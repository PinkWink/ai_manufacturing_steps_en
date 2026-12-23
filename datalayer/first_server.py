"""Episode 8 - our first OPC UA server: the values of one injection molding machine.

Only seven tags, and nothing can be written yet. The full server of the plant is opcua_server.py (episode 9).

    python -m datalayer.first_server            the machine without Isaac Sim
    ./scripts/plant step 8                      the same server next to the 3D machine

Address space (namespace urn:pinklab:appliance-plant):
    Objects / IMM-01 / Status  / Phase, ShotNo
                     / Process / MoldTemperature, MeltTemperature, Pressure, ScrewPosition, MoldOpening
"""
import logging
import time

from asyncua import ua
from asyncua.sync import Server

from . import tags

ENDPOINT = tags.ENDPOINT


class FirstServer:
    """Serves one machine. Call update(machine) from the simulation loop."""

    def __init__(self, machine, endpoint=ENDPOINT):
        logging.getLogger("asyncua").setLevel(logging.ERROR)      # no notes about certificates: we use no encryption yet
        self.server = Server()
        self.server.set_endpoint(endpoint)
        self.server.set_server_name("Appliance Plant - first server")
        self.ns = ns = self.server.register_namespace(tags.NAMESPACE)
        equipment = self.server.nodes.objects.add_object(ns, machine.id)          # an object: IMM-01
        status = equipment.add_object(ns, "Status")
        process = equipment.add_object(ns, "Process")
        self.vars = {}
        self._add(status, machine.id, "Status", "Phase", "idle")
        self._add(status, machine.id, "Status", "ShotNo", 0)
        for tag, (key, unit) in tags.INJ_PROCESS.items():                          # five live values
            node = self._add(process, machine.id, "Process", tag, 0.0)
            node.add_property(ns, "EngineeringUnit", unit)
        self._next = 0.0

    def _add(self, folder, equipment, group, tag, value):
        """One variable node. Its NodeId is a readable string: ns=2;s=IMM-01.Process.Pressure"""
        node_id = ua.NodeId(tags.node_id(equipment, group, tag), self.ns)
        kind = {str: ua.VariantType.String, int: ua.VariantType.Int32, float: ua.VariantType.Double}[type(value)]
        node = folder.add_variable(node_id, ua.QualifiedName(tag, self.ns), ua.Variant(value, kind))
        self.vars[(group, tag)] = node
        return node

    def start(self):
        self.server.start()

    def stop(self):
        self.server.stop()

    def update(self, machine, period_s=0.5):
        """Write the current values of the machine into the nodes, twice per real second."""
        if time.monotonic() < self._next:
            return
        self._next = time.monotonic() + period_s
        self.vars[("Status", "Phase")].write_value(machine.phase)
        self.vars[("Status", "ShotNo")].write_value(machine.cycle_count, ua.VariantType.Int32)
        for tag, (key, unit) in tags.INJ_PROCESS.items():
            self.vars[("Process", tag)].write_value(float(machine.live[key]))


if __name__ == "__main__":
    from plant.sim import Plant

    plant = Plant(machines=1, conveyor=False, inspection=False, paint=False, hydraulic=False)
    machine = plant.machines[0]
    server = FirstServer(machine)
    server.start()
    print(f"OPC UA server at {ENDPOINT}   Ctrl+C stops it", flush=True)
    try:
        last = time.perf_counter()
        while True:
            now = time.perf_counter()
            plant.step(now - last)
            last = now
            server.update(machine)
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()

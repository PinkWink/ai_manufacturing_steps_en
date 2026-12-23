from plant import layout
from plant.sim import Plant
from plant.transport import Graph, Transport


def test_routes_follow_the_edges():
    g = Graph()
    assert g.route("N6", "N1") == ["N6", "N2", "N1"]
    assert g.route("N1", "N5") == ["N1", "N2", "N3", "N4", "N5"]
    assert g.route("N5", "N6") == ["N5", "N6"]
    assert g.route("N3", "N2") == ["N3", "N4", "N5", "N6", "N2"]          # one way: the long way round


def test_one_job_from_park_to_park():
    plant = Plant(paint=False)
    transport = Transport()
    events, called_at = [], None
    for i in range(int(900 / 0.1)):
        plant.step(0.1)
        events += transport.step(plant, 0.1)
        if transport.delivered:
            break
    assert [e["what"] for e in events] == ["picked", "delivered"]
    assert events[0]["parts"] == layout.TOTE_SIZE
    for _ in range(300):                                               # 30 s more: back at Park
        plant.step(0.1)
        transport.step(plant, 0.1)
    assert transport.node == layout.PARK_NODE and transport.state == "idle"
    g = transport.graph
    loop = sum(g.length(a, b) for a, b in zip(["N6", "N2", "N1", "N2", "N3", "N4", "N5"], ["N2", "N1", "N2", "N3", "N4", "N5", "N6"]))
    assert abs(transport.distance - loop) < 0.2

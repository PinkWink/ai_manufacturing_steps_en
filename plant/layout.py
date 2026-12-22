"""Where things stand on the shop floor (meters, Z up). Shared by the 3D factory and the simulation."""

MACHINE_IDS = ("IMM-01", "IMM-02", "IMM-03")
MACHINE_X = {"IMM-01": -10.0, "IMM-02": -6.0, "IMM-03": -2.0}   # injection machines along the conveyor
BELT_SPEED = 0.08          # conveyor speed (m/s)
INSPECT_X = 1.5            # visual inspection station
REJECT_X = 3.6             # reject pusher
BELT_END_X = 5.9           # good parts leave the belt here


def travel_time_s(machine_id, to_x=INSPECT_X):
    """Seconds a part rides the belt from its machine to a point down the line."""
    return (to_x - MACHINE_X[machine_id]) / BELT_SPEED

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


# ---- episode 17: the fixed path of the mobile robot -------------------------------------
# node -> (x, y, what is there)
PATH_NODES = {
    "N1": (6.9, -1.7, "Pick"),        # beside the box of good parts at the end of the belt
    "N2": (6.9, -3.4, ""),
    "N3": (6.9, -5.8, ""),
    "N4": (-14.0, -5.8, ""),
    "N5": (-14.0, -3.4, "Drop"),      # the pallet of finished parts
    "N6": (-3.0, -3.4, "Park"),       # where the robot waits
}
# directed edges: the robot may drive from the first node to the second
PATH_EDGES = (("N1", "N2"), ("N2", "N1"), ("N2", "N3"), ("N3", "N4"), ("N4", "N5"), ("N5", "N6"), ("N6", "N2"))
PICK_NODE, DROP_NODE, PARK_NODE = "N1", "N5", "N6"
ROBOT_SPEED = 1.0          # mobile robot speed (m/s)
TOTE_SIZE = 6              # good parts in one tote

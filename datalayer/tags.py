"""The tag list of the plant: which values exist, where they sit in the OPC UA address space.

A NodeId looks like  ns=2;s=IMM-01.Process.MoldTemperature  ->  <equipment>.<group>.<tag>
"""
from plant import layout

NAMESPACE = "urn:pinklab:appliance-plant"
ENDPOINT = "opc.tcp://127.0.0.1:4840/plant"

# tag name -> (key in the simulation, engineering unit)
INJ_PROCESS = {"MoldTemperature": ("mold_temp_c", "degC"), "MeltTemperature": ("melt_temp_c", "degC"),
               "Pressure": ("pressure_mpa", "MPa"), "ScrewPosition": ("screw_position_mm", "mm"),
               "MoldOpening": ("mold_opening_mm", "mm")}
INJ_SETPOINTS = {"MoldTemperature": ("mold_temp_c", "degC"), "MeltTemperature": ("melt_temp_c", "degC"),
                 "InjectionPressure": ("inj_pressure_mpa", "MPa"), "HoldingPressure": ("hold_pressure_mpa", "MPa"),
                 "HoldingTime": ("hold_time_s", "s"), "CoolingTime": ("cooling_time_s", "s")}
INJ_LAST_SHOT = {**INJ_SETPOINTS, "CycleTime": ("cycle_time_s", "s")}
PAINT_SETPOINTS = {"BoothTemperature": ("booth_temp_c", "degC"), "BoothHumidity": ("booth_humidity_pct", "%"),
                   "Viscosity": ("viscosity_s", "s"), "FilmThickness": ("film_thickness_um", "um")}
PUMP_PROCESS = {"Pressure": ("pressure_mpa", "MPa"), "OilTemperature": ("oil_temp_c", "degC"),
                "MotorCurrent": ("motor_current_a", "A"), "VibrationRms": ("vibration_rms_g", "g"),
                "VibrationKurtosis": ("vibration_kurtosis", "")}

INSPECTION_ID, PAINT_ID, PUMP_ID = "VI-01", "PB-01", "HU-01"
AREA = {**{m: "InjectionLine" for m in layout.MACHINE_IDS},
        INSPECTION_ID: "InjectionLine", PAINT_ID: "PaintLine", PUMP_ID: "Utilities"}


def node_id(equipment, group, tag):
    return f"{equipment}.{group}.{tag}"

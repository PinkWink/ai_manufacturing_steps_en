# 9. Designing Tags for the Whole Line

The first server had seven values of one machine. The plant has three machines, an inspection
station, a paint booth and a hydraulic unit. In this episode every value of the plant gets a
place in the address space, a name, a data type and a unit.

- the structure: plant, area, equipment, group, tag
- five groups, sorted by when a value changes
- rules for names and NodeIds
- data types and units
- a setpoint and a result, watched from a client

A tag is one named value of the plant. In OPC UA a tag is a variable node.

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
```

## 2. Run the plant with its server

```bash
./scripts/plant step 9
```

- the whole plant of episode 7, nothing new to see in the window
- in the terminal: `OPC UA server at opc.tcp://127.0.0.1:4840/plant` — the address of episode 8
- this time the server holds 86 tags

## 3. The structure

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant browse --depth 3
```

```
Objects
  AppliancePlant
    InjectionLine
      IMM-01
      IMM-02
      IMM-03
      VI-01
    PaintLine
      PB-01
    Utilities
      HU-01
```

| Level | Here | Meaning |
|---|---|---|
| Plant | `AppliancePlant` | one object for the whole factory |
| Area | `InjectionLine`, `PaintLine`, `Utilities` | a part of the factory |
| Equipment | `IMM-01`, `VI-01`, `PB-01`, `HU-01`, ... | one machine or station |

| Equipment | What it is | Tags |
|---|---|---|
| `IMM-01`, `IMM-02`, `IMM-03` | injection molding machines | 22 each |
| `VI-01` | vision inspection | 4 |
| `PB-01` | paint booth | 11 |
| `HU-01` | hydraulic unit | 5 |

- `--depth 3` prints only the first three levels
- the tree follows the factory, not the program: someone who knows the plant finds a value without a manual

## 4. Groups

```bash
./scripts/plant browse --under IMM-02 --depth 1
```

```
IMM-02
  Status
  Process
  Setpoints
  LastShot
```

- `--under IMM-02` prints only the tree below the node with that name
- below every equipment the tags are sorted into groups

| Group | What is in it | When it changes | Equipment |
|---|---|---|---|
| `Status` | running or not, the phase of the cycle | once per second | IMM |
| `Process` | live values measured during the cycle | once per second | IMM, HU-01 |
| `Setpoints` | what the operator asked for | when somebody changes one | IMM, PB-01 |
| `LastShot` | the conditions the last finished shot really got | once per shot, all together | IMM |
| `LastInspection` | the last verdict of the inspection | once per part | VI-01 |
| `LastPanel` | the conditions and the result of the last painted panel | once per panel | PB-01 |

- `MoldTemperature` exists three times below one machine: the setpoint, the live value, the value of the last shot
- the group tells which of the three it is
- seconds here are seconds of plant time: at speed x5 the live values change five times per real second

## 5. Names and NodeIds

```bash
./scripts/plant browse --under PB-01
```

```
PB-01
  Setpoints
    BoothTemperature                   24.00 degC   ns=2;s=PB-01.Setpoints.BoothTemperature
    BoothHumidity                      55.00 %      ns=2;s=PB-01.Setpoints.BoothHumidity
    Viscosity                          22.00 s      ns=2;s=PB-01.Setpoints.Viscosity
    FilmThickness                      38.00 um     ns=2;s=PB-01.Setpoints.FilmThickness
  LastPanel
    PanelNo                                3        ns=2;s=PB-01.LastPanel.PanelNo
    BoothTemperature                   24.06 degC   ns=2;s=PB-01.LastPanel.BoothTemperature
    BoothHumidity                      52.67 %      ns=2;s=PB-01.LastPanel.BoothHumidity
    Viscosity                          21.98 s      ns=2;s=PB-01.LastPanel.Viscosity
    FilmThickness                      39.74 um     ns=2;s=PB-01.LastPanel.FilmThickness
    Result                              pass        ns=2;s=PB-01.LastPanel.Result
    DefectType                          none        ns=2;s=PB-01.LastPanel.DefectType
```

| Rule | Example |
|---|---|
| the equipment ID is the one written on the machine | `IMM-02`, `PB-01` |
| a tag name is written in words, each word with a capital letter | `MoldTemperature`, `FilmThickness` |
| no unit and no abbreviation in the name | `HoldingTime`, not `HoldT_s` |
| the same thing has the same name everywhere | `BoothHumidity` in `Setpoints` and in `LastPanel` |
| NodeId = equipment, group, tag | `ns=2;s=PB-01.LastPanel.FilmThickness` |

- the area is not part of the NodeId: a machine that moves to another area keeps its NodeIds
- a NodeId never changes once clients use it; a database and a dashboard will store these strings

## 6. Data types and units

```bash
./scripts/plant browse --under IMM-02 --types
```

- `--types` prints the data type of each variable instead of its NodeId
- one machine: four groups, 22 tags

| Data type | Used for | Example |
|---|---|---|
| `Boolean` | yes or no | `Status.Running` |
| `String` | one word out of a few | `Status.Phase`, `LastPanel.Result` |
| `Int32` | a counter | `LastShot.ShotNo`, `LastPanel.PanelNo` |
| `Double` | a measured value | `Process.Pressure` |

| Unit | Meaning | Unit | Meaning |
|---|---|---|---|
| `degC` | degree Celsius | `%` | percent relative humidity |
| `MPa` | megapascal | `um` | micrometer |
| `mm` | millimeter | `A` | ampere |
| `s` | second | `g` | acceleration, 1 g = 9.81 m/s2 |

- the unit is not in the name and not in the value: it is a property of the node, `EngineeringUnit`
- a client reads the type and the unit from the server, as in episode 8
- a tag without a unit has no such property: `VibrationKurtosis` of `HU-01` is a plain number

## 7. Watch a setpoint and a result

```bash
./scripts/plant browse --watch PB-01
```

- `Setpoints` and `LastPanel` of the paint booth, read again every second
- in Isaac Sim: speed `x5`, then press `Humid air`

| What you see in the terminal | When |
|---|---|
| `Setpoints.BoothHumidity` 55 → 75 | at once |
| `LastPanel.BoothHumidity` about 75, `PanelNo` one higher | when the next panel has passed the guns |
| `LastPanel.Result` `fail`, `DefectType` `pinhole` | for about four panels out of five |

- a setpoint is what was asked for; `LastPanel` is what one panel really got
- `Ctrl + C` stops the client

## 8. Stop

- close the Isaac Sim window, or press `Ctrl + C` in its terminal

## Code

- `factory/step09_plant_server.py`: this step — step 7 plus the server
- `datalayer/tags.py`: the tag list — names, units, areas
- `datalayer/opcua_server.py`: the server, `PlantServer`
- `datalayer/browse.py`: the client

Episode 9-1 reads this code.

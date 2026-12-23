# 8. OPC UA and Our First Server

Until now we read the values of the machine from a panel on the screen. A program cannot do that.
In this episode the machine gets an OPC UA server, and a small client asks it for its values.

- why factories use OPC UA
- a server next to the machine of episode 4
- the address space: nodes, objects, variables, NodeIds
- a client that walks the tree and reads the values

## 1. Get the code

```bash
cd ~/ai_manufacturing_steps_en
git pull
./scripts/plant setup
```

- `setup` runs once more: it now also installs the OPC UA package for the Python of Isaac Sim
- that package goes into the folder `.isaac_packages` of the repository; the Isaac Sim installation is not changed
- the package is `asyncua`, version 2.0.1, for the server and for the client

## 2. Why OPC UA

| Without a standard | With OPC UA |
|---|---|
| each machine maker has its own protocol | one protocol for every machine |
| a value is a number at an address, e.g. register 40012 | a value has a name, a type and a unit |
| the meaning is in a separate manual | a client can ask the server what it has |

- OPC UA = Open Platform Communications Unified Architecture, the standard IEC 62541
- the machine runs a server; programs that want its data are clients
- many machine controllers come with an OPC UA server built in

## 3. Run the machine with a server

```bash
./scripts/plant step 8
```

- the machine and the panel of episode 4, nothing new to see in the window
- new in the terminal: `OPC UA server at opc.tcp://127.0.0.1:4840/plant`

| Part of the address | Meaning |
|---|---|
| `opc.tcp` | the OPC UA protocol over TCP |
| `127.0.0.1` | this computer only: nobody else on the network can connect |
| `4840` | the port registered for OPC UA |
| `/plant` | a name we chose for this server |

## 4. Browse the server

In a second terminal:

```bash
cd ~/ai_manufacturing_steps_en
./scripts/plant browse
```

```
connected to opc.tcp://127.0.0.1:4840/plant   namespace 2 = urn:pinklab:appliance-plant
Objects
  IMM-01
    Status
      Phase                           inject        ns=2;s=IMM-01.Status.Phase
      ShotNo                               0        ns=2;s=IMM-01.Status.ShotNo
    Process
      MoldTemperature                  61.41 degC   ns=2;s=IMM-01.Process.MoldTemperature
      MeltTemperature                 226.84 degC   ns=2;s=IMM-01.Process.MeltTemperature
      Pressure                         90.17 MPa    ns=2;s=IMM-01.Process.Pressure
      ScrewPosition                    48.20 mm     ns=2;s=IMM-01.Process.ScrewPosition
      MoldOpening                       0.00 mm     ns=2;s=IMM-01.Process.MoldOpening
```

- the client knows only the address of the server; every name in this tree came from the server
- your values differ: they are the values of the machine at that moment

## 5. The address space

| Word | Meaning | Here |
|---|---|---|
| Node | one entry of the server; everything is a node | every line of the tree |
| Object | a node that groups other nodes | `IMM-01`, `Status`, `Process` |
| Variable | a node that holds a value | `Phase`, `ShotNo`, `Pressure`, ... |
| Property | a small variable that describes another node | `EngineeringUnit` = `MPa` |
| `Objects` | the folder every OPC UA server has; our nodes start below it | |

| Part of `ns=2;s=IMM-01.Process.Pressure` | Meaning |
|---|---|
| `ns=2` | namespace 2: the nodes of our plant, `urn:pinklab:appliance-plant` |
| `s=` | the identifier is a string |
| `IMM-01.Process.Pressure` | equipment, group, tag |

- a NodeId is the address of one node: a client that knows it can read the value without browsing
- namespace 0 is the OPC UA standard itself, namespace 1 the server; ours got the number 2
- a variable has a data type: `Phase` is a String, `ShotNo` an Int32, the five process values are Double

## 6. Watch the values

```bash
./scripts/plant browse --watch IMM-01
```

- the client reads the seven values again every second
- press `Cold mold` in the panel of Isaac Sim: from the next shot on, `MoldTemperature` is about 8 degC lower in the terminal as well
- the server writes new values into its nodes twice per second
- `Ctrl + C` stops the client; the server and the machine keep running

## 7. Stop

- close the Isaac Sim window, or press `Ctrl + C` in its terminal
- the server lives inside the simulation: `./scripts/plant browse` now answers `no OPC UA server at ...`

## What this server cannot do yet

| Missing | Comes in |
|---|---|
| the other machines, the inspection, the paint booth | episode 9 |
| a client that is told when a value changes | episode 10 |
| alarms and events | episode 11 |
| setpoints that a client can write | episode 12 |
| encryption and user names | not in this course: the server only listens on this computer |

## Code

- `factory/step08_first_server.py`: this step — step 4 plus three lines for the server
- `datalayer/first_server.py`: the server, `FirstServer`
- `datalayer/browse.py`: the client
- `datalayer/tags.py`: `NAMESPACE`, `ENDPOINT`, `INJ_PROCESS`

Episode 9-1 reads the code of the full server.

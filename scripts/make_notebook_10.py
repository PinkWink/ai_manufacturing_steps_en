"""Write notebooks/10_read_and_subscribe.ipynb (the notebook of episode 10) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 10. Read and Subscribe

A notebook as an OPC UA client. The plant must be running in another terminal: `./scripts/plant step 9`

1. connect and read one value
2. poll: read again and again
3. subscribe: let the server tell us
4. one cycle of the machine as a table and as a plot
""")

md("""
## 1. Connect and read

`asyncua` is an asynchronous library: every call that talks to the server is written with `await`.
A notebook can do that directly.
""")
code("""
import sys
sys.path.insert(0, "..")            # the repository folder, one level above notebooks/
import asyncio
import logging
import pandas as pd
import matplotlib.pyplot as plt
from asyncua import Client, ua
from datalayer import tags

logging.getLogger("asyncua").setLevel(logging.ERROR)      # no notes about the session
client = Client(tags.ENDPOINT)
await client.connect()
ns = await client.get_namespace_index(tags.NAMESPACE)
print("connected to", tags.ENDPOINT, "  namespace", ns)
""")
md("A node is found by its NodeId. `read_value()` asks the server once and returns the value.")
code("""
def node(name):
    return client.get_node(ua.NodeId(name, ns))

await node("IMM-01.Process.MoldTemperature").read_value()
""")
md("`read_data_value()` returns the whole answer: the value, its status and the time the plant gave it.")
code("""
answer = await node("IMM-01.Process.MoldTemperature").read_data_value()
print("value    ", answer.Value.Value)
print("status   ", answer.StatusCode.name)
print("timestamp", answer.SourceTimestamp)
""")

md("""
## 2. Poll

Polling is reading in a loop. We read the phase of the machine four times per second, for five seconds.
""")
code("""
polled = []
for _ in range(20):
    polled.append(await node("IMM-01.Status.Phase").read_value())
    await asyncio.sleep(0.25)
print(polled)
""")
md("Twenty requests, and almost every answer repeats the one before. A change between two requests would be missed.")

md("""
## 3. Subscribe

With a subscription the client asks once, and the server sends a value whenever it changes.
The handler below is called for every value that arrives; it only stores a row.
""")
code("""
rows = []

class Collect:
    def datachange_notification(self, node, value, data):
        rows.append({"time": data.monitored_item.Value.SourceTimestamp,
                     "tag": node.nodeid.Identifier.split(".")[-1], "value": value})

watch = ["IMM-01.Status.Phase", "IMM-01.Process.Pressure", "IMM-01.Process.ScrewPosition",
         "IMM-01.Process.MoldOpening", "IMM-01.LastShot.ShotNo", "IMM-01.Setpoints.MoldTemperature"]
subscription = await client.create_subscription(500, Collect())       # publishing interval: 500 ms
handles = await subscription.subscribe_data_change([node(name) for name in watch], queuesize=10)
print("subscribed to", len(handles), "tags")
""")
md("Now we wait 70 seconds, a little more than one cycle of the machine. The values arrive in the meantime.")
code("""
await asyncio.sleep(70)
await subscription.delete()
print(len(rows), "values")
""")

md("## 4. What arrived")
code("""
data = pd.DataFrame(rows)
data["tag"].value_counts()
""")
md("""
Six tags for 70 seconds. The screw position changed almost every second, the phase a few times,
and the setpoint not at all: it was sent once, at the start. A subscription sends changes, nothing else.
""")
code("""
data[data["tag"] == "Phase"]
""")
md("One cycle as a plot. The time axis is the time of the plant, taken from the timestamps.")
code("""
wide = data[data["tag"].isin(["Pressure", "ScrewPosition", "MoldOpening"])].pivot_table(index="time", columns="tag", values="value").ffill()
axes = wide.plot(subplots=True, figsize=(10, 6), drawstyle="steps-post", grid=True)
for ax, unit in zip(axes, ["mm", "MPa", "mm"]):
    ax.set_ylabel(unit)
for _, row in data[data["tag"] == "Phase"].iterrows():
    for ax in axes:
        ax.axvline(row["time"], color="gray", lw=0.8)
    axes[0].text(row["time"], axes[0].get_ylim()[1], " " + row["value"], fontsize=8, va="bottom", rotation=40)
plt.tight_layout()
""")
md("""
The gray lines are the changes of the phase. Injection: the screw moves forward and the pressure rises.
Holding: the pressure stays at the holding pressure. Cooling: no pressure, the screw goes back. Then the mold opens.
""")
code("""
await client.disconnect()
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "10_read_and_subscribe.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")

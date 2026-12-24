"""Write notebooks/25_mobile_robot_faults.ipynb (the notebook of episode 25) from the cells below."""
from pathlib import Path

import nbformat as nbf

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md("""
# 25. Mobile Robot Faults

The robot worked for a while, and three things happened to it. We were not watching: all we have is the
logbook, `data/fleet_log.jsonl`, with every VDA 5050 message that passed the broker.

1. read the logbook
2. an order that took too long
3. orders that never started
4. minutes without a word
""")

md("""
## 1. Read the logbook

One line of the file is one message, as JSON. `received` and `topic` were added by the logbook.
""")
code("""
import pandas as pd
import matplotlib.pyplot as plt

plt.rcParams["figure.figsize"] = (11, 3.4)
plt.rcParams["axes.grid"] = True

log = pd.read_json("../data/fleet_log.jsonl", lines=True)
log["received"] = pd.to_datetime(log["received"])
log["topic"].value_counts()
""")
md("""
A state message has lists and objects inside. We pull out the few things we need, one column each.
""")
code("""
states = log[log["topic"] == "state"].copy()
states["left"] = states["nodeStates"].str.len()
states["blocked"] = states["safetyState"].str["fieldViolation"]
states["error"] = states["errors"].apply(lambda errors: errors[-1]["errorType"] if errors else "")
states["actions"] = states["actionStates"].apply(lambda actions: " ".join(a["actionStatus"] for a in actions))
states[["received", "orderId", "lastNodeId", "left", "driving", "blocked", "error", "actions"]].tail()
""")

md("""
## 2. An order that took too long

For each order: the first state message that carries its `orderId`, and the first one with no node left.
""")
code("""
active = states[states["orderId"] != ""]
orders = pd.DataFrame({"start": active.groupby("orderId")["received"].min(),
                       "end": active[active["left"] == 0].groupby("orderId")["received"].min()})
orders["seconds"] = (orders["end"] - orders["start"]).dt.total_seconds()
ax = orders["seconds"].plot.bar(ylabel="seconds until no node is left")
""")
code("""
long = orders[orders["seconds"] > 2 * orders["seconds"].median()]
long
""")
md("Two orders took much longer than the others. What did the robot report during the first one?")
code("""
slow = long.index[0]
states[states["orderId"] == slow][["received", "lastNodeId", "left", "driving", "blocked", "actions"]]
""")
md("""
One state has `blocked` true: the robot reports a violated protective field, `safetyState.fieldViolation`.
`driving` is false, nodes are left, and no action is running. Something was in its way.
The next state comes when the field is free again, and the robot drives on by itself.
""")
code("""
standing = states[states["blocked"]]
free = states[(states["received"] > standing["received"].iloc[0]) & ~states["blocked"]]["received"].iloc[0]
standing["lastNodeId"].iloc[0], (free - standing["received"].iloc[0]).total_seconds()
""")

md("""
## 3. Orders that never started

Every order the fleet control sent is in the log too. An order that the robot took shows up in a state.
""")
code("""
sent = log[log["topic"] == "order"][["received", "orderId"]]
taken = set(states["orderId"])
rejected = sent[~sent["orderId"].isin(taken)]
len(sent), len(rejected), list(rejected["orderId"])
""")
code("""
states[states["error"] != ""].groupby("error")["received"].agg(["count", "min", "max"])
""")
md("""
The robot rejected them, and says why in `errors`: `NO_ROUTE_TO_TARGET`. Its map has no way for the route
the fleet control planned. The two maps do not agree. The fleet control tried again every ten seconds, and
the totes piled up at Pick until the map was repaired.
""")

md("""
## 4. Minutes without a word

The topic `connection` tells the story in three messages.
""")
code("""
connection = log[log["topic"] == "connection"][["received", "connectionState", "headerId"]]
connection
""")
md("""
`CONNECTION_BROKEN` is the last will of episode 18: the broker says it, because the robot cannot.
This is the second long order of the bar chart. What did the robot do in the meantime?
Compare the states before and after.
""")
code("""
broken = connection[connection["connectionState"] == "CONNECTION_BROKEN"]["received"].iloc[0]
around = pd.concat([states[states["received"] < broken].tail(2), states[states["received"] > broken].head(2)])
around[["received", "orderId", "lastNodeId", "left", "driving", "actions"]]
""")
md("""
Before the gap the robot was on its way; after it, it is several nodes further, and an action is finished.
It kept its order and drove on, as the standard asks. Only the fleet control was blind for that time.

| Fault | In the logbook | Found by |
|---|---|---|
| blocked | `fieldViolation` true, standing on an edge with nodes left | the duration of each order |
| rejected orders | an order with no state; `errors` in the state | orders sent against orders taken |
| lost connection | `CONNECTION_BROKEN`; a jump in the progress | the topic `connection` |
""")

nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
out = Path(__file__).resolve().parents[1] / "notebooks" / "25_mobile_robot_faults.ipynb"
nbf.write(nb, out)
print("wrote", out, len(cells), "cells")

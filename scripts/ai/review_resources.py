"""Render a self-contained history and isolated choices without calling a model."""
import json
from pilot_record import steps
from resource_experiment import (PATH, OUT, ORDER, NODES, check, digest, reconstruct, schema,
                                 payload, decide, save, compact)


def describe(o, action, output):
    label = action["type"]
    cost = 0
    if label == "plant":
        card = o["seed_packets"][action["slot"]]
        label = f'{card["seed"]} ({action["row"]},{action["col"]})'
        cost = card["cost_sun"]
    elif label == "select_seeds":
        label = " / ".join(output["seeds"])
    else:
        label = compact(action)
    return dict(move=label, price=cost, ticks=output["n_ticks"], plan=output["stage_plan"], journal=output["journal"])


def compare():
    points, cases = reconstruct()
    check(json.loads(compact(points)) == json.loads((OUT/"ledger.json").read_text()), "Changed ledger")
    choices = {m["index"]:dict(history=describe(d["before"],d["action"],json.loads(m["output"])))
               for m,d,_ in steps(PATH) if m["index"] in NODES}
    sessions = set()
    for idx,(i,arm) in enumerate(ORDER,1):
        folder = OUT/f"{i}{arm}"
        arms,legal,o = cases[i]
        raw = (folder/"first_response.json").read_bytes()
        result = json.loads((folder/"result.json").read_text())
        check(result["success"] and result["session"] and result["session"] not in sessions
              and result["output_sha256"] == digest(raw)
              and json.loads((folder/"attempt.json").read_text())["order"] == idx
              and payload(arms[arm]) == (folder/"input.txt").read_bytes()
              and schema(arms[arm]) == (folder/"schema.json").read_bytes(), "Invalid archive")
        sessions.add(result["session"])
        action = decide(arms[arm],legal,o,raw.decode())
        check(action == result["action"],"Different action")
        choices[i][arm] = describe(o,action,json.loads(raw))
        print(idx,i,arm,len(payload(arms[arm])),len(raw),result["usage"],result["elapsed"])
    return points,choices


if __name__ == "__main__":
    points,choices = compare()
    chart = []
    for p in points:
        r = p["resources"]
        chart.append(dict(t=r["tick"], balance=r["balance"], available=r["available"],
                          income=r["total"]["income"], spent=r["total"]["spent"],
                          normal=r["normal"], equivalent=r["equivalent"], gap=p["goal"].get("gap"),
                          categories=r["categories"], action=p.get("name","终点"), cost=p.get("paid",0),
                          row=p.get("action",{}).get("row"), col=p.get("action",{}).get("col")))
    template = (OUT.parents[1]/"scripts/ai/resource_review.html.in").read_text()
    data = compact(dict(chart=chart,choices=choices)).replace("<",r"\u003c")
    page = template.replace("__DATA__", data).encode()
    destination = OUT/"resource_review.html"
    if destination.exists():
        check(destination.read_bytes() == page, "Existing review differs")
    else:
        save(destination, page)

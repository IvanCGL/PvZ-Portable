"""Verify and display the frozen experiment without launching any backend."""
import argparse
import gzip
import json
from pathlib import Path

import counterfactual as cf

ARCHIVE = cf.HERE / "diagnostics/formation_042b.json.gz"


def verify(data, local=None):
    inputs = cf.viewer_inputs([{"task": "041"}])
    run, = json.loads(gzip.decompress(cf.REPLAY.read_bytes()))["runs"]
    sessions = set()
    cf.check([n["step"] for n in data] == list(cf.STEPS), "steps")
    for j, node in enumerate(data):
        i, public = node["step"], node["snapshot"]["public"]
        frame = run["frames"][i]
        prior = [c for c in run["stage_memory"]["changes"] if c["frame"] <= i][-1]
        cf.check(frame["tick"] == public["state"]["tick"] and frame["sun"] == public["state"]["sun"]
                 and prior["intent"] == public["prior_plan"]["intent"], "boundary")
        cf.check(node["order"] == ("PAB" if j%2 == 0 else "PBA"), "order")
        requests = {"P": cf.base(node["snapshot"], cf.PROPOSE)}
        specs = {"P": cf.proposal_schema(inputs["mechanics"])}
        if node["P"]["ok"]:
            options = node["P"]["output"]["options"]
            spatial = cf.quotes(i, public["prior_plan"], options, run, inputs)
            cf.check(spatial == node["spatial"], "quote mismatch")
            pair, spec = cf.pair(node["snapshot"], options, spatial)
            requests.update(pair)
            specs.update(A=spec, B=spec)
        for arm, payload in requests.items():
            a = node[arm]
            cf.check(cf.digest(payload) == a["input_sha256"] and len(payload) == a["input_bytes"]
                     and cf.digest(cf.encode(specs[arm])) == a["schema_sha256"], "input mismatch")
            cf.check(a["extra_bytes"] == (len(payload)-len(requests["A"]) if arm == "B" else 0), "bytes")
            if a["ok"]:
                cf.validate(a["output"], specs[arm])
                # The published first responses are compact JSON, preserving their original byte order.
                cf.check(cf.digest(cf.encode(a["output"])) == a["output_sha256"], "response hash")
            if local:
                folder = local / f"{i}{arm}"
                cf.check((folder / "input.txt").read_bytes() == payload, "local payload")
                record = json.loads((folder / "result.json").read_bytes())
                if a["ok"]:
                    raw = (folder / "first_response.json").read_bytes()
                    cf.check(json.loads(raw) == a["output"] and cf.digest(raw) == a["output_sha256"], "output")
                    session = record["session_hash"]
                    cf.check(session and session not in sessions, "reused session")
                    sessions.add(session)
    return data


def publish(folder, dest):
    snapshots, _ = cf.load_nodes()
    data = [dict(json.loads((folder / f"{i}.json").read_bytes()), snapshot=snapshots[i]) for i in cf.STEPS]
    verify(data, folder)
    cf.save(dest, gzip.compress(cf.encode(data), mtime=0))


def render(data):
    run, = json.loads(gzip.decompress(cf.REPLAY.read_bytes()))["runs"]
    rendered = []
    for node in data:
        i = node["step"]
        action, = run["frames"][i]["confirmed"]
        description = action["type"] + " · " + str(action["ticks"]) + " ticks"
        if "value" in action:
            description += " · +" + str(action["value"])
        rendered.append(dict(node, action=description,
                             reservations=cf.reservations(i, node["snapshot"]["public"]["prior_plan"])))
    template = (cf.HERE / "pool_review.html.in").read_text()
    labels = template[template.index("const seeds = "):template.index("const enemyNames=")]
    return ((cf.HERE / "compare_formations.html.in").read_text().replace("__SEEDS__", labels)
            .replace("__DATA__", cf.encode(rendered).decode().replace("<", "\\u003c")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", type=Path, help="Verify local batch and create a new archive")
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--html", type=Path, default=Path("logs/task042b/compare.html"))
    args = parser.parse_args()
    if args.publish:
        publish(args.publish, args.archive)
    data = verify(json.loads(gzip.decompress(args.archive.read_bytes())))
    args.html.parent.mkdir(exist_ok=True, parents=True)
    args.html.write_text(render(data))
    for n in data:
        for arm in n["order"]:
            a = n.get(arm)
            if a:
                print(n["step"], arm, a["input_bytes"], a["extra_bytes"], a["output_bytes"],
                      a["seconds"], a.get("error", "ok"), a["usage"])

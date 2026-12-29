"""Offline by default. Three isolated historical compatibility checks, no Environment."""
import argparse
import json
from pathlib import Path
import time

from counterfactual import TRACE, check, encode, save
from journal_contract import attach
from knowledge.integration import freeze, assemble, size
from pvz_ai.codex_cli import CodexCLI, schema
from pvz_ai.llm_agent import parse_output
from spatial_history import History, LEGACY, RANGE, SPLASH, augment


def probes():
    profile = freeze(1600,"decision",spatial=True)
    history = History(LEGACY)
    with TRACE.open() as stream:
        for row in map(json.loads,stream):
            if row["kind"]=="episode_start":
                obs = row["initial"]
            elif row["kind"]=="transition":
                history.confirm(obs,row)
                obs = row["observation"]
            elif row["kind"]=="model_call" and row["call"] in (232,233,348):
                inp = row["input"]
                old = inp.pop("mechanics")
                inp["prompt"] = inp["prompt"][:-2-len(old["fragment"])]+"\n}"
                inp = attach(augment(inp,dict(melon_range=RANGE),obs,history))
                receipt = assemble(profile,old["contexts"],size(inp["instructions"]+"\n\n"+inp["prompt"]),
                                   "formation_input_version" in inp)
                inp.update(mechanics=receipt,prompt=inp["prompt"][:-2]+receipt["fragment"]+"\n}")
                check(SPLASH in inp["instructions"] and "journal" in schema(inp)["required"],"probe")
                if "seed_ids" in inp:
                    check(set(profile["spatial"]["facts"])<=set(receipt["selected"]) and
                          json.loads(inp["prompt"])["spatial_history"]["step"]==347,"repick")
                yield str(row["call"]),inp,row["legal_actions"]
                if row["call"]==348:
                    break


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--send",action="store_true")
    args = parser.parse_args()
    inputs = list(probes())
    check(len(inputs)==3,"inputs")
    args.folder.mkdir(parents=True)
    sessions = set()
    for name,inp,legal in inputs:
        folder = args.folder/name
        folder.mkdir()
        save(folder/"input.json",encode(inp))
        save(folder/"schema.json",encode(schema(inp)))
        if args.send:
            backend = CodexCLI(timeout_seconds=90).preflight()
            start = time.monotonic()
            try:
                result = backend.generate(inp)
                save(folder/"result.json",result)
                decision,_ = parse_output(result["output"],legal,stage_planning=True,journal=True,seed_ids=inp.get("seed_ids"))
                check(result["session_hash"] not in sessions,"duplicate")
                sessions.add(result["session_hash"])
                print(name,decision.action["type"],json.loads(result["output"])["journal"],result["usage"],
                      round(time.monotonic()-start,3),flush=True)
            except Exception as exc:
                save(folder/"error.json",dict(error=str(exc),details=getattr(exc,"error_details",None)))
                raise


if __name__=="__main__":
    main()

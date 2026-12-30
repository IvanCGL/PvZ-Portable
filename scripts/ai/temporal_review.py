"""Freeze, audit or submit the single offline retrospective-v2 request."""
import argparse
import json

from strategic_discovery import ROOT, COMMON, SCHEMA, cli, compact, digest, save, check, submit

BASE = ROOT / "task046a-r2/review"
OUT = ROOT / "task046b"
METHOD = ROOT.parent / "docs/ai/retrospective/METHODOLOGY_V2.md"
SOURCE_HASH = "793a4c56f285fdc8004bfdfd5614e4a19d4f0d12b974f5f3bb4279bc58a3efa4"
METHOD_HASH = "a5e2af4ca8831817732b293655f8536b442db7852c2ade8e2f4e4e02dc299bc9"


def prepare():
    source = (BASE / "input.txt").read_bytes()
    method = METHOD.read_bytes()
    check(digest(source) == SOURCE_HASH and digest(method) == METHOD_HASH, "Unapproved input")
    prior, common, data = source.rsplit(b"\n", 2)
    check(common == COMMON.encode(), "Unexpected output instructions")
    facts = json.loads(data)
    strategy = facts.pop("initialStrategy").encode()
    check(strategy == (ROOT / "task046/selection/first_review.txt").read_bytes(), "Strategy mismatch")
    prompt = prior + b"\n" + method + common
    payload = prompt + b"\n" + data
    schema = compact(SCHEMA).encode()
    meta = dict(task="review", model=cli.MODEL, reasoning_effort=cli.EFFORT, timeout_seconds=300,
                max_requests=1, application_retries=0, input_sha256=SOURCE_HASH, schema_sha256=digest(schema))
    check(schema == (BASE / "schema.json").read_bytes()
          and meta == json.loads((BASE / "request.json").read_bytes()), "Different request settings")
    meta["input_sha256"] = digest(payload)
    manifest = dict(**meta, baseline_sha256=SOURCE_HASH, methodology="retrospective-v2",
                    methodology_sha256=digest(method), prompt_sha256=digest(prompt),
                    materials_sha256=digest(data), gameplay_sha256=digest(compact(facts).encode()),
                    strategy_sha256=digest(strategy), inserted_at_byte=len(prior)+1,
                    inputs=["task046a-r2/review/input.txt", METHOD.name],
                    delta="Insert methodology verbatim before unchanged output instructions")
    return {"input.txt": payload, "schema.json": schema, "request.json": meta,
            "manifest.json": manifest, "prompt.txt": prompt, METHOD.name: method}


def run(mode, folder=OUT):
    files = prepare()
    if mode == "freeze":
        folder.mkdir()
    for name, value in files.items():
        path = folder / name
        if mode == "freeze":
            save(path, value)
        expected = value if isinstance(value, bytes) else compact(value).encode()
        check(path.read_bytes() == expected, "Changed archive: " + name)
    print(compact(files["manifest.json"]))
    if mode == "send":
        submit(folder, files["request.json"], files["input.txt"], files["schema.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "verify", "send"))
    run(parser.parse_args().mode)

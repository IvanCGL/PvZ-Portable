"""Freeze all three longitudinal reviews together before any isolated submission."""
import argparse
import json

import temporal_review as baseline
from strategic_discovery import ROOT, check, compact, digest, save, submit

OUT = ROOT / "task046c"
TEMPLATE = baseline.METHOD.with_name("DOMAIN_REVIEW_V1.md")
SOURCE = "825f54978f6446f26cb470766395de6fd04caf8500a29b43162d2a6f11543269"
EXTENSION = "cf3402ffb82a1f0bd448abcf429eb5c18492d0d01c4e73425c29f9d9313e9584"
DOMAINS = {
    "economy": "经济与资源管理。关注资源的获取、分配、投入、消耗、储备、恢复、使用效率及其对长期决策能力的影响",
    "formation": "阵型与长期结构。关注空间分配、功能配置、资产结构、相互依赖、结构风险、能力变化、调整空间及长期稳定性",
    "operations": "操作与战术执行。关注行动选择、时机、顺序、调度、执行效率、局部应变、计划落实及其对长期结果的影响",
}


def prepare():
    base = baseline.prepare()
    source = (baseline.OUT / "input.txt").read_bytes()
    template = TEMPLATE.read_bytes()
    check(source == base["input.txt"] and digest(source) == SOURCE and digest(template) == EXTENSION,
          "Unexpected source or extension")
    for name in ("schema.json", "request.json", "manifest.json"):
        item = base[name]
        check((baseline.OUT / name).read_bytes() == (item if isinstance(item, bytes) else compact(item).encode()),
              "Changed baseline " + name)
    original = base[baseline.METHOD.name]
    start = original.index("## 逐期复盘".encode())
    end = original.index("## 跨期联系".encode())
    config = base["request.json"].copy()
    del config["input_sha256"]
    files = {}
    for key, domain in DOMAINS.items():
        block = template.replace("{{领域}}".encode(), domain.encode())
        method = original[:start] + block + b"\n" + original[end:]
        payload = source.replace(original, method, 1)
        prompt, data = payload.rsplit(b"\n", 1)
        hashes = {k: base["manifest.json"][k] for k in ("materials_sha256", "strategy_sha256", "gameplay_sha256")}
        check(digest(data) == hashes["materials_sha256"] and method in prompt, "Unexpected input delta")
        meta = dict(config, input_sha256=digest(payload))
        manifest = dict(**meta, **hashes, domain=domain, baseline_sha256=SOURCE,
                        methodology="retrospective-v2 + domain-review-v1", base_method_sha256=baseline.METHOD_HASH,
                        template_sha256=EXTENSION, methodology_sha256=digest(method), prompt_sha256=digest(prompt),
                        configuration_sha256=digest(compact(config).encode()))
        files[key] = {"manifest.json": manifest, "request.json": meta, "input.txt": payload,
                      "prompt.txt": prompt, "method.md": method, "schema.json": base["schema.json"],
                      "config.json": config, TEMPLATE.name: template}
    return files


def run(mode, root=OUT):
    batch = prepare()
    if mode == "freeze":
        root.mkdir()
    hashes = {}
    for key, files in batch.items():
        folder = root / key
        if mode == "freeze":
            folder.mkdir()
        for name, obj in files.items():
            raw = obj if isinstance(obj, bytes) else compact(obj).encode()
            if mode == "freeze":
                save(folder / name, raw)
            check((folder / name).read_bytes() == raw, f"Changed {key}/{name}")
        hashes[key] = digest(compact(files["manifest.json"]).encode())
    if mode == "freeze":
        save(root / "batch.json", hashes)
    check(json.loads((root / "batch.json").read_bytes()) == hashes, "Changed batch")
    print(compact(hashes), flush=True)
    if mode == "send":
        save(root / "started.json", hashes)
        failed = []
        for key, files in batch.items():
            try:
                submit(root / key, files["request.json"], files["input.txt"], files["schema.json"])
                print(key, "archived", flush=True)
            except Exception as exc:
                failed.append(key)
                print(key, type(exc).__name__, flush=True)
        check(not failed, f"Inspect diagnostics for {failed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "verify", "send"))
    run(parser.parse_args().mode)

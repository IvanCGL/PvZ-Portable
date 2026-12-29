"""Build local replay with the original strategy and confirmed plan jumps. No CLI."""
from html import escape
import json

from agent_memory import check_memory, companion
from decision_journal import generate
from pilot_record import public_record, stage_stats
from read_trajectory import check, verify_bundles
from review_loadouts import collect, render
from spatial_history import SPLASH
from spatial_inputs import extract
from strategy_pilot import OUT, archived


def main():
    path = OUT / "game.jsonl"
    data = public_record(path)
    verify_bundles(path, OUT / "checkpoints")
    review = collect(OUT, (("Journal", path.name),))
    run, = review["runs"]
    run.update(task="045", source="logs/task045/game.jsonl", journal=generate(path), spatial_offers=extract(path), splash=SPLASH)
    check(len(run["frames"]) == run["result"]["steps"]+1, "Missing frames")
    check(run["sha256"] == run["journal"]["sha256"] == run["spatial_offers"]["sha256"], "Different runs")
    strategy = archived(OUT / "selection")[1]
    links = []
    for s in data["stages"]:
        links.append((s["start"], f'第 {s["start"]} 步 · 选卡与计划'))
        links.extend((c["step"], f'第 {c["step"]} 步 · 计划变更') for c in s["changes"]
                     if c["step"] != s["start"] and "confirmed" in c)
        links.append((s["end"], f'第 {s["end"]} 步 · 已完成 {s["flags"]} 旗'))
    with path.open() as stream:
        for r in map(json.loads, stream):
            if r["kind"] == "model_call":
                request = r["input"]
                entry = run["journal"]["entries"][r["call"] - 1]
                if "history_receipt" in request:
                    entry.update(history=json.loads(request["prompt"])["spatial_history"],
                                 receipt=request["history_receipt"])
                if "melon_range" in request:
                    entry["range"] = request["melon_range"]
            if r["kind"] == "checkpoint_saved":
                receipt = r["checkpoint"]
                side = companion(OUT / "checkpoints" / receipt["id"])
                check_memory(json.loads(side.read_bytes()), receipt, obs)
                print("verified", receipt["id"], obs["tick"])
                (OUT / f'board-{obs["wave"]["flags_completed"]}.json').write_text(
                    json.dumps(obs, ensure_ascii=False, indent=1))
            if r["kind"] in ("episode_start", "transition"):
                obs = r["initial"] if r["kind"] == "episode_start" else r["observation"]
                run["frames"][r.get("index", 0)]["packet_state"] = [
                    [p["seed"], p["cost_sun"], p["cooldown_ticks"], p["active"]] for p in obs["seed_packets"]]
    initial = ('<details class="box"><summary>初始战略原文 · 规划意图，执行情况见逐步记录</summary>'
               '<div style="white-space:pre-wrap;line-height:1.7">' + escape(strategy) + '</div></details>')
    buttons = ''.join(f'<button class="jump" onclick="show({index})">{label}</button> ' for index, label in links)
    html = render(review).replace('</header>', '</header>' + initial + '<div>' + buttons + '</div>', 1)
    (OUT / "review.html").write_text(html)
    (OUT / "stats.json").write_text(json.dumps(stage_stats(path), ensure_ascii=False, indent=1))
    print(len(run["frames"]), "frames")


if __name__ == "__main__":
    main()

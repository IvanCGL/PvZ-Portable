"""Immutable chooser-only initial guidance for the independent strategy pilot."""
from hashlib import sha256

# Exact final section of the first accepted selection, without its heading.
MEMO_SHA256 = "87e53d19622665eb9a96941aa336e96c53efe16c77d6ed04387ef1b19d2407f8"
GUIDANCE = ("initial_strategy_memo 是本局最初自选的长期指导，允许修订或放弃。"
            "以实际局面和 prior_plan 中后来确认的调整为准，不要自动恢复旧目标。"
            "自主把当前战略落实为本阶段选卡和计划。若改变长期方向，在 target_lineup 更新目标，"
            "并用已有声明简述理由。")


def with_strategy(profile, path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != MEMO_SHA256 or profile.get("economy_review"):
        raise ValueError("Expected only the original independent strategy memo")
    guide = profile["guide"] + "\n" + GUIDANCE
    return dict(profile, guide=guide, guide_sha256=sha256(guide.encode()).hexdigest(),
                initial_strategy_memo=raw.decode(), memo_sha256=MEMO_SHA256)

"""Task 045 offline requests. Freeze first, then --send once per phase."""
from strategic_discovery import ROOT, archived, check, compact, digest, rules, run_study, save
from strategy_exploration import RULE_HASH

OUT = ROOT / "task045"
SOURCE = ROOT.parent / "docs/reports/TASK_044C_ALTERNATIVES_E.md"
SOURCE_HASH = "3f97dc1f7b4ed003d170b38f9f614590c939e4cb141b0f08862619c7d373276a"
PROMPTS = {
    "selection": """你将独立挑战泳池无尽生存模式，最终目标是尽可能长期地存活。当前从全新游戏开始，没有继承的历史阵型，也没有预先指定的结束旗数。
你拥有若干独立产生的候选发展战略。请根据游戏机制、资源限制、操作能力和长期发展潜力，独立选择你希望在真实游戏中执行的战略。你可以完整采用其中一种路线，可以修改或组合不同候选方案，也可以提出有充分依据的新方案。
请考虑不同路线的潜在收益、短期代价、长期适应性、可执行性及值得验证的未知问题。最终选择一条主要发展路线。请说明这条路线的核心战略假设，为什么值得通过真实游戏进行验证，希望建立什么样的长期优势，以及什么情况下需要改变原有判断。你可以自主决定是否划分发展阶段、如何判断阶段转换，以及如何处理局势的改善或恶化。
正文依次使用以下 Markdown 二级标题，每个标题独占一行，下一行起写内容。## 所选战略、## 选择摘要、## 核心假设、## 长期目标、## 发展计划、## 预期优势、## 主要风险、## 重新评估条件、## 可观察证据、## 战略备忘录。最后一节供后续游戏独立使用，简短自足，建议不超过500个中文字符，保留根据真实局面自主调整的空间。""",
    "review": """你刚刚完成了一次由自己独立选择战略的游戏实验。请根据真实游戏记录，评价最初制定的战略及其执行过程。最初的战略假设是否得到了实际证据支持？哪些预期得到了验证？哪些预期受到质疑？哪些问题在当前实验中仍然无法判断？
请区分战略设计问题、具体执行问题、环境限制及信息不足。请分析原计划与实际行动之间的重要差异。请主动考虑，即使当前方案取得成功，是否仍然存在值得尝试的替代路线和未利用的机会。
如果允许重新开始一次游戏，你会保留什么、改变什么、优先验证什么？最后提出一项你认为最值得进行的下一轮实验，说明它的研究价值和可能推翻它的证据。"""
}


def selection():
    source = SOURCE.read_bytes()
    check(digest(source) == SOURCE_HASH, "Unexpected candidates")
    candidates, _ = source.decode().split("## 条件比较与选择")
    base = rules()
    check(digest(compact(base).encode()) == RULE_HASH, "Unexpected rule version")
    return dict(rules=base, candidates=candidates)


def export_memo():
    """Extract the accepted final section without passing other sections into gameplay."""
    from strategy_memo import MEMO_SHA256
    inputs, text, _ = archived(OUT / "selection")
    check(inputs == selection(), "Wrong selection materials")
    memo = text.split("## 战略备忘录\n")[-1].encode()
    check(digest(memo) == MEMO_SHA256, "Unexpected strategy memo")
    save(OUT / "memo.txt", memo)


def materials(label):
    if label == "selection":
        return selection()
    from pilot_record import public_record
    return dict(initialStrategy=archived(OUT / "selection")[1], gameplay=public_record(OUT / "game.jsonl"))


if __name__ == "__main__":
    run_study(OUT, PROMPTS, materials)

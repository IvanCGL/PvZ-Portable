"""Task 044C. Offline strategy exploration, using the 044B submission protocol."""
import json
from itertools import groupby

from strategic_discovery import ROOT, archived, check, compact, digest, record, rules, run_study

OUT = ROOT / "task044c"
RULE_HASH = "eda49af2fee6d7d920f0271c400d636ebe581141faef837dc53a19ef2986eb4c"
REVISION_HASH = "e26e0e88e501f7760cd35c35ccc9b6209f1fcf81556801446b8f30464293e42a"
PROMPTS = {
    "D": """你是独立战略审查者。你现在负责独立审查一套已经取得初步成功的游戏战略。该战略具有一定的实际游戏经验作为依据，但部分长期计划仍然没有经过验证。
请检查这套战略依赖了哪些重要假设。哪些得到了实际游戏证据的充分支持？哪些仅仅因为目前没有失败而被沿用？哪些可能限制未来的发展能力？哪些决策即使能够成功，也可能存在更优的替代方案？哪些条件发生变化时，原有判断可能失效？
请主动考虑现有方案的机会成本，以及尚未被充分利用的游戏条件。可以质疑原有战略的任何部分，也可以保留具有充分依据的选择。
选择你认为最值得重新审视的三项战略假设，分别说明现有证据、潜在问题、替代假设和验证方法。最后指出哪一项假设最值得优先进行实验，以及什么结果能够推翻你的判断。""",
    "E": """你是独立策略探索者。你正在研究一款具有长期资源管理、空间配置、持续战斗和跨阶段发展的无尽生存游戏。最终目标是尽可能长期存活。
请独立设计三种具有实质差异的候选战略。不同战略应当体现不同的核心假设、发展逻辑和资源配置思想。仅仅改变少量植物的位置或替换个别同类植物，不能充分体现战略差异。
允许考虑具有一定风险但可能获得更高长期收益的路线，也允许提出相对稳健的路线。
请为每种战略说明核心假设、希望建立的长期优势、如何从初始状态逐步实现、当前决策如何影响未来的发展能力、需要承担的短期和长期代价、局势符合预期时如何继续发展、局势偏离预期时如何调整、最容易失效的条件、可以通过什么小规模实验判断其潜力。
请比较这些方案在不同游戏条件下的适用性。最后分别选择你认为目前最可靠的方案和最值得探索、最可能带来额外收益的方案。允许这两个选择相同，但需要说明依据。无需假定存在唯一正确的战略。""",
    "F": """你是独立实验设计者，负责设计下一次真实游戏实验。你拥有一份历史游戏记录、一套修订后的发展方案、一份战略假设审查，以及若干独立产生的候选策略。当前研究目标是通过有限的游戏实验，发现能够改善长期生存能力的战略。
请独立评价已有材料中的主张。对于每种重要假设，请考虑现有证据是否足以支持它，如果成立能够带来多大的潜在收益，如果错误可能造成什么损失，验证它需要多少时间和资源，实验结果是否能够帮助未来的决策，是否具有容易观察和比较的结果。
请区分最适合当前直接执行的方案，以及最值得投入一次实验进行探索的方案。最终只选择一项优先进行验证的战略假设。
请为它设计一份可执行的小规模实验方案。明确说明基准策略、候选策略、主要实验变量、需要保持不变的条件、观察指标、判断标准、潜在混淆因素和停止条件。请明确给出什么结果支持你的假设，什么结果反对你的假设，以及什么情况下证据仍然不足。
实验可以允许合理的短期风险，但应考虑如何限制不可恢复的损失。如果现有候选方案均缺乏足够的研究价值，允许提出新的候选假设或建议暂缓实验。
最后生成一份简短、可供下一轮游戏智能体使用的实验战略备忘录。备忘录应保留智能体根据当前实际环境进行调整的自由。""",
}


def summarize(r):
    """Group by observed pre-action wave. Preserve all construction, no hand-picked windows."""
    steps = r["steps"]
    waves, builds, exits = [], [], []
    board = {}
    for wave, group in groupby(steps, key=lambda s: s[3]):
        rows = list(group)
        first, last = rows[0], rows[-1]
        income = spent = waits = collects = peak = 0
        legal = [0] * len(r["deck"])
        for s in rows:
            i, tick = s[:2]
            move = s[10]
            peak = max(peak, len(r["enemies"][i - 1]))
            if move[0] == "plant":
                spent += move[3]
                builds.append([i, tick, s[5] + s[6], *move[1:]])
            elif move[0] == "shovel":
                victim = board[move[1]]
                builds.append([i, tick, s[5] + s[6], "shovel", victim[2], 0, victim[1]])
            elif move[0] in ("collect_sun", "wait"):
                for slot, _ in s[9]:
                    legal[slot] += 1
                if move[0] == "collect_sun":
                    income += move[1]
                    collects += 1
                else:
                    waits += 1
            else:
                check(move == ["select_seeds"], "Unexpected action")
            updates, removed = r["changes"].get(i, ([], []))
            for key in removed:
                p = board.pop(key)
                exits.append([i, p[1], p[2]])
            board.update((p[0], p) for p in updates)
        end = last[11] + last[12]
        check(first[5] + first[6] + income - spent == end, "Unreconciled payment")
        waves.append([wave, first[0], last[0], first[1], last[1] + last[2], income, spent, end,
                      peak, waits, collects, legal])
    end_wave, flags, plants = r["snapshots"][steps[-1][0]]
    check(board == {p[0]: p for p in plants}, "Final board mismatch")
    return dict(legend="""泳池无尽，目标长期生存。仅首段实战，重选前暂停。originalPlan为当时计划，statements为当时结构化声明理由，均非执行证明。其余下列为公开观测或执行记录。格号=9×行+列，行列从0起，deck顺序为槽0起。金额含在途。
waves每行=[动作前已生成波数,首步,末步,开始tick,结束tick,拾取额,支出,期末金额,行动前可见敌人数峰值(含死亡状态),wait次数,收取次数,逐槽在等待或收取前有合法种植格的决策次数]。按动作前波数分组，推进可能跨波。次数不表示整段可用或能同时支付。
builds全部种植与铲除=[步,tick,动作前金额,槽或shovel,格号,费用,若铲除则附种类]。exits=[步,离场种类,格号]含变身、消耗、升级等，不能推出原因。finalPlants=[格号,层,种类,hp,状态]。""",
                originalPlan=r["plans"], statements={i: j["reason"] for i, j in r["declarations"].items()},
                preview=r["preview"], deck=r["deck"], initialSun=sum(steps[0][5:7]), waves=waves,
                builds=builds, exits=exits, flags=flags, finalWaveCounter=end_wave,
                finalMowerRows=list(r["mowers"].values())[-1],
                finalPlants=sorted([p[2], p[3], p[1], p[4], p[5]] for p in plants))


def materials(label):
    if label == "F":
        d, audit, sd = archived(OUT / "D")
        e, alternatives, se = archived(OUT / "E")
        check(sd != se and set(d) == {"rules", "history", "unplayedRevision"}
              and e == {"rules": d["rules"]}, "Unexpected inputs")
        check(d == json.loads(compact(materials("D"))), "Changed history or rules")
        return dict(**d, audit=audit, alternatives=alternatives)
    base = rules()
    check(digest(compact(base).encode()) == RULE_HASH, "Rules differ from 044B")
    if label == "E":
        return dict(rules=base)
    check(label == "D", "Unknown experiment")
    text = (ROOT / "task044b/C/first_review.txt").read_bytes()
    check(digest(text) == REVISION_HASH, "Changed 044B revision")
    return dict(rules=base, history=summarize(record()),
                unplayedRevision={"status": "以下为事后修订方案，未实际执行", "text": text.decode()})


if __name__ == "__main__":
    run_study(OUT, PROMPTS, materials)

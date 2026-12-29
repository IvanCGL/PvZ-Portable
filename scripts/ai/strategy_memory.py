"""Optional public-state strategy review, committed only by confirmed transitions."""
from journal_contract import instructions, valid
from knowledge.integration import compact
from resource_ledger import ResourceLedger

VERSION = "continuous-v1"
KEYS = ("development_state", "primary_goal", "goal_status", "secondary_goals",
        "tradeoff", "progress_indicator", "reconsider_when")
NOTE = ("strategy_memory 是已确认的战略意图，可随局面调整。若有 newer_plan_step，"
        "以其后来更新的 prior_plan 为准。紧急行动可临时偏离。")
EXTRA = ("\ndevelopment_state 自述当前发展状况及可能的转变。scope=PERSIST 表示将本次目标、状态、取舍、"
         "进展与复查条件作为后续指导，即使 stage_plan 为 null 或 journal 为 FOLLOW 也生效；"
         "TEMPORARY 仅本步，保留原战略。另交的阶段计划仍独立生效。选卡时确认持续指导。"
         "journal.watch 可标一个可观察复查条件。复查不要求换目标。")


def contract(choosing):
    from strategic_review import strategy_schema
    fields = strategy_schema()["properties"]
    fields.update(development_state=fields["primary_goal"],
                  scope=dict(type="string", enum=["PERSIST"] if choosing else ["PERSIST","TEMPORARY"]))
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


class StrategyMemory:
    def __init__(self):
        self.ledger = self.memory = self.rule = self.hit = None
        self.version = self.reviews = self.elapsed = self.last = 0
        self.ids = []
        self.fired = set()

    def reason(self, o):
        if o["phase"] == "seed_selection":
            return "selection"
        if o["phase"] != "playing" or self.reviews >= 3:
            return None
        if self.hit and self.elapsed-self.last >= 6000:
            return "watch"
        if self.elapsed-self.last >= 12000:
            return "periodic"
        return None

    def context(self, o):
        reason = self.reason(o)
        data = {}
        if self.memory:
            data["strategy_memory"] = self.memory
        if reason:
            from resource_experiment import resource_summary
            r = (self.ledger or ResourceLedger(o)).snapshot()
            data["resources"] = dict(resource_summary(r), pending=r["pending"])
            data["review_context"] = dict(trigger=reason, watch=self.hit)
        return data

    def attach(self, inputs, o, history):
        from strategic_review import PROMPT
        data = self.context(o)
        text = NOTE
        result = dict(inputs)
        if "review_context" in data:
            result["strategic_review"] = VERSION
            text += "\n"+PROMPT+EXTRA
            if history.steps and o["phase"] != "seed_selection":
                from spatial_history import fragment, size
                info = data["spatial_history"] = history.summary(o)
                result["history_receipt"] = dict(version=history.version, step=history.steps,
                                                 omitted=info["omitted"], bytes=size(fragment(info)))
        result["instructions"] = inputs["instructions"].replace(instructions(),instructions()+text+"\n",1)
        result["prompt"] = inputs["prompt"][:-2]+",\n"+compact(data)[1:-1]+"\n}"
        return result

    def confirm(self, before, action, step, reply, resolution):
        from decision_journal import evidence
        after = step["observation"]
        reason = self.reason(before)
        if self.ledger is None:
            self.ledger = ResourceLedger(before)
        self.ledger.confirm(action, step)
        if reason=="selection":
            self.reviews = self.last = self.elapsed = 0
            self.fired.clear()
            self.rule = self.hit = None
        elif reason:
            self.reviews += 1
            self.last = self.elapsed
            self.hit = None
        if before["phase"]=="playing":
            self.elapsed += step["executed_ticks"]
        if not resolution["cancelled"]:
            strategy = reply.get("strategy")
            if strategy and strategy["scope"]=="PERSIST":
                self.version += 1
                self.memory = dict(version=self.version, step=after["revision"],
                                   **{key:strategy[key] for key in KEYS})
            elif self.memory and resolution["committed"]:
                self.memory = dict(self.memory, newer_plan_step=after["revision"])
            journal = reply.get("journal")
            watch = journal.get("watch") if isinstance(journal,dict) else None
            if watch or resolution["committed"]:
                self.rule, self.hit = watch, None
                self.ids = [p["id"] for p in before["plants"]]
        if self.rule and self.rule not in self.fired and len(self.rule)<=50:
            matched = evidence(self.rule,after,self.ids)
            if matched:
                self.hit = dict(rule=self.rule, tick=after["tick"], evidence=matched)
                self.fired.add(self.rule)

    def export(self):
        return dict(format=VERSION, memory=self.memory, rule=self.rule, hit=self.hit, ids=self.ids,
                    fired=sorted(self.fired), elapsed=self.elapsed, last=self.last, reviews=self.reviews,
                    ledger=self.ledger.snapshot())

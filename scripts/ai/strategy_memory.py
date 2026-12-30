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
    def __init__(self, milestone=None):
        self.milestones = None
        if milestone is not None:
            from milestones import Milestones, LEGACY, VERSION as fmt
            if milestone['format'] != fmt:
                raise ValueError('Unknown milestone format')
            self.milestones = Milestones(milestone['initial'],milestone.get('measurement',LEGACY))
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
            if self.milestones:
                data['milestones'] = self.milestones.context(o)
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
            if self.milestones:
                from milestones import guidance, VERSION as fmt
                result['milestone'] = fmt
                text += "\n"+guidance(self.milestones.measurement)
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
        if self.milestones:
            self.milestones.confirm(before,action,step,self.ledger.rows[-1],reply,self.version,
                                    reason if not resolution["cancelled"] else None)
        if self.rule and self.rule not in self.fired and len(self.rule)<=50:
            matched = evidence(self.rule,after,self.ids)
            if matched:
                self.hit = dict(rule=self.rule, tick=after["tick"], evidence=matched)
                self.fired.add(self.rule)

    def export(self):
        return dict(format=VERSION, memory=self.memory, rule=self.rule, hit=self.hit, ids=self.ids,
                    fired=sorted(self.fired), elapsed=self.elapsed, last=self.last, reviews=self.reviews,
                    ledger=self.ledger.snapshot())

    def runtime(self):
        """Private companion to export(). These events never enter a prompt."""
        ledger = self.ledger
        extra = {'milestones': self.milestones.export()} if self.milestones else {}
        return dict(**extra, rows=ledger.rows, stage_start=ledger.stage_start, assets=ledger.assets,
                    removed=ledger.removed)

    @classmethod
    def restore(cls, data, obs):
        from collections import Counter
        from pvz_ai.checkpoints import remap, require

        old = data["boundary"]["episode_id"]
        new = obs["episode_id"]
        x = data["strategy"]
        runtime = data.get("strategy_runtime")
        require(x["format"] == VERSION and runtime, "Rebuild continuous strategy from parent first")
        s = cls()
        if 'milestones' in runtime:
            from milestones import Milestones
            s.milestones = Milestones.restore(runtime['milestones'],obs)
        s.memory = x["memory"]
        s.version = s.memory["version"]
        s.elapsed, s.last, s.reviews = x["elapsed"], x["last"], x["reviews"]
        require(0 <= s.last <= s.elapsed <= obs["tick"] and 0 <= s.reviews <= 3
                and 0 < s.version <= s.memory["step"] <= obs["revision"]
                and s.memory.get("newer_plan_step",0) <= obs["revision"], "Invalid strategy boundary")

        def rule(text):
            if text and text.startswith("gone:"):
                return "gone:"+remap(text[5:],old,new)
            return text

        s.rule = rule(x["rule"])
        s.ids = remap(x["ids"],old,new)
        s.fired = set(map(rule,x["fired"]))
        if x["hit"]:
            s.hit = dict(x["hit"],rule=rule(x["hit"]["rule"]),
                         evidence=remap(x["hit"]["evidence"],old,new))
            require(s.hit["tick"] <= obs["tick"] and s.hit["rule"] in s.fired, "Invalid watch")
        ledger = s.ledger = ResourceLedger(obs)
        snap = x["ledger"]
        ledger.rows = [tuple(row) for row in runtime["rows"]]
        ledger.stage_start = runtime["stage_start"]
        cursor = obs["tick"] - snap["total"]["ticks"]
        require(len(ledger.rows)==obs["revision"], "Missing ledger prefix")
        for start, end, playing, got, paid in ledger.rows:
            require(cursor == start and end >= start and type(playing) is bool
                    and got >= 0 and paid >= 0, "Invalid ledger event")
            cursor = end
        require(cursor == obs["tick"], "Ledger ends outside checkpoint")
        ledger.assets = {remap(k,old,new):v for k,v in runtime["assets"].items()}
        ledger.removed = list(runtime["removed"])
        ledger.buckets, ledger.stage_buckets = Counter(snap["categories"]), Counter(snap["stage_categories"])
        ledger.peak, ledger.peak_equivalent = snap["peak"], snap["peak_equivalent"]
        ledger.adjustment = snap["cash_adjustment"]
        require(compact(ledger.snapshot())==compact(snap), "Ledger windows differ from checkpoint")
        if s.milestones:
            totals = s.milestones.metrics.game
            require(all(totals[k] == snap["total"][k] for k in ("income","spent","active"))
                    and all(0 <= event["strategy"] <= s.version
                            for c in s.milestones.closed+[s.milestones.current] for event in c["events"]),
                    "Milestone ledger or version mismatch")
        return s

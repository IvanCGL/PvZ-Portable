"""Optional declaration in the same structured response. No actions or memory here."""
VERSION = "decision-journal-v1"
LIMIT = 50
FIELDS = ("reason", "tradeoff", "resume_when")
RELATIONS = ("FOLLOW", "ADAPT", "DEVIATE", "REPLAN", "INIT", "UNKNOWN")
CONFIG = dict(version=VERSION, limit=LIMIT)


def instructions():
    return (f"另填journal，仅写可核查摘要，每文本≤{LIMIT}字，不写思维过程。常规执行填字符串FOLLOW，未知可填null。"
            "否则填对象：relation=INIT初建/FOLLOW沿用/ADAPT调整顺序/DEVIATE暂离/REPLAN改长期目标/UNKNOWN。"
            "调整写reason，暂离另写resume_when，改目标另写tradeoff。无声明的文本填null。"
            "提交新计划时sites可列少量明确保留或预留的目标（英文种名、零基原点），无则[]。"
            "watch可为新rethink_if标一项公开条件 sun>=整数、seen:敌种或gone:植物ID。"
            "review仅在明确复查原计划rethink_if时填RETAIN/REVISE/DROP，其余null。\n")


def attach(inputs):
    base = inputs["instructions"].replace("No explanations.", "").replace("No explanation.", "")
    return dict(inputs, journal=dict(CONFIG), instructions=instructions()+base)


def schema():
    def obj(**fields):
        return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)

    text = dict(anyOf=[dict(type="null"), dict(type="string", pattern=rf"^[^\x00-\x1f\x7f-\x9f]{{1,{LIMIT}}}$")])
    site = obj(type=dict(type="string", pattern="^[a-z_]{1,40}$"),
               row=dict(type="integer", minimum=0, maximum=5), col=dict(type="integer", minimum=0, maximum=8))
    detail = obj(relation=dict(type="string", enum=list(RELATIONS)), reason=text, tradeoff=text,
                 resume_when=text, sites=dict(type="array", items=site, maxItems=8), watch=text,
                 review=dict(anyOf=[dict(type="null"), dict(type="string", enum=["RETAIN","REVISE","DROP"])]))
    return dict(anyOf=[dict(type="null"), dict(type="string", enum=["FOLLOW"]), detail])


def valid(value, spec=None):
    spec = schema() if spec is None else spec
    if "anyOf" in spec:
        return any(valid(value, item) for item in spec["anyOf"])
    kind = spec["type"]
    if kind == "null":
        return value is None
    if kind == "integer":
        return type(value) is int and spec["minimum"] <= value <= spec["maximum"]
    if kind == "string":
        import re
        return isinstance(value, str) and bool(value.strip()) and value.isprintable() and (
            value in spec["enum"] if "enum" in spec else bool(re.fullmatch(spec["pattern"], value)))
    if kind == "array":
        return isinstance(value, list) and len(value) <= spec["maxItems"] and all(valid(v, spec["items"]) for v in value)
    return (isinstance(value, dict) and value.keys() == spec["properties"].keys()
            and all(valid(v, spec["properties"][k]) for k, v in value.items()))


def normalize(answer):
    """Keep the wire schema strict. Quarantine the whole declaration, never guess intent."""
    import re
    issues = []

    def issue(path, category):
        issues.append(dict(path=path, category=category))

    def inspect(value, spec, path):
        if valid(value, spec):
            return
        if "anyOf" in spec:
            if isinstance(value, str):
                inspect(value, spec["anyOf"][1], path)
            else:
                issue(path, "type")
        elif spec["type"] == "object" and isinstance(value, dict):
            if value.keys() - spec["properties"].keys():
                issue(path, "extra_field")
            for k, field in spec["properties"].items():
                if k not in value:
                    issue(path+"."+k, "missing")
                else:
                    inspect(value[k], field, path+"."+k)
        elif spec["type"] == "array" and isinstance(value, list):
            if len(value)>spec["maxItems"]:
                issue(path, "too_many")
            for i, item in enumerate(value[:spec["maxItems"]]):
                inspect(item, spec["items"], f"{path}[{i}]")
        elif spec["type"] == "string" and isinstance(value,str):
            issue(path, "empty" if not value.strip() else "nonprintable" if not value.isprintable()
                  else "enum" if "enum" in spec else "length" if len(value)>LIMIT else "pattern")
        else:
            issue(path, "bounds" if type(value) is int and spec["type"]=="integer" else "type")

    j = answer.get("journal")
    if "journal" not in answer:
        issue("journal", "missing")
    elif isinstance(j, dict):
        inspect(j, schema()["anyOf"][2], "journal")
        rule = j.get("watch")
        if isinstance(rule, str) and not re.fullmatch(
                r"sun>=[0-9]+|seen:[a-z0-9_]+|gone:[a-zA-Z0-9]+-plant-[0-9]+",rule):
            issue("journal.watch", "syntax")
    elif not valid(j):
        issue("journal", "enum" if isinstance(j,str) else "type")
    return (dict(answer,journal=None) if issues else answer), issues

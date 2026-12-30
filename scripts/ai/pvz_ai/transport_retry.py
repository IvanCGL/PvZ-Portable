"""Optional physical CLI attempts below one frozen logical decision."""
from copy import deepcopy
from dataclasses import replace
from email.utils import parsedate_to_datetime
import math
import re
import time

from .agents import AgentLimit
from .codex_diagnostics import digest, evidence
from .llm_backend import BackendError


def retry_delay(event):
    for body in (event, event.get("error")):
        if not isinstance(body,dict):
            continue
        # A message about account exhaustion overrides an otherwise transient HTTP code.
        diagnostic = evidence({"message":body.get("message","")})
        if diagnostic["category"] in ("quota","authentication","permission","context_limit","cli_config"):
            return -1
        headers = body.get("headers")
        fields = {k.lower().replace("-","_"):v for k,v in body.items()}
        if isinstance(headers,dict):
            fields.update({k.lower().replace("-","_"):v for k,v in headers.items()})
        raw = fields.get("retry_after")
        if raw is None:
            match = re.search(r"(?i)\bretry[- ]after[: ]+([0-9.]+)",str(body.get("message","")))
            if not match:
                continue
            raw = match[1]
        try:
            seconds = float(raw)
        except (ValueError, TypeError):
            try:
                seconds = parsedate_to_datetime(str(raw)).timestamp()-time.time()
            except (TypeError, ValueError, OverflowError):
                return -1
        return max(0,math.ceil(seconds)) if math.isfinite(seconds) else -1


def eligible(code, d):
    p = d["process"]
    if (not p["started"] or not (p["natural_exit_observed"] or p["cleanup_returncode"] is not None)
            or d["response_seen"] or d["turn_completed"] or d["os_error"]
            or code not in ("api_timeout","api_transport","rate_limited","cli_error")):
        return False
    transient = {408,429,500,502,503,504}
    for item in [d["failure"],d["stderr"],*d["notices"]]:
        if not item:
            continue
        if (item["category"] not in ("api_transport","rate_limited","cli_error","unknown")
                or item.get("retry_after")==-1
                or item["http_status"] is not None and item["http_status"] not in transient):
            return False
    failure = d["failure"]
    if failure:
        return (failure["category"] in ("api_transport","rate_limited")
                or failure["http_status"] in transient)
    return code=="api_timeout" and d["location"] in ("stream","stdout","stderr","wait_exit")


class Attempts:
    def __init__(self, limit, record, backoff=(3,10)):
        if limit < 1 or any(x<0 or not math.isfinite(x) for x in backoff):
            raise ValueError("Invalid retry budget")
        self.limit, self.record, self.backoff = limit, record, backoff
        self.used = 0

    def generate(self, cli, inputs, logical, attempts, prior=0):
        from .codex_cli import schema
        frozen = deepcopy(inputs)
        fingerprints = dict(input_sha256=digest(frozen),schema_sha256=digest(schema(frozen)))
        for n in range(prior+1,len(self.backoff)+2):
            delay = self.backoff[n-2] if n>1 else 0
            if attempts:
                for item in attempts[-1]["diagnostics"]["notices"]:
                    delay = max(delay,item.get("retry_after",0))
            if self.used>=self.limit:
                raise AgentLimit("call_limit")
            if time.monotonic()+delay>=cli.batch_deadline:
                raise AgentLimit("wall_limit")
            if delay:
                time.sleep(delay)
            traces = []
            def capture(trace):
                traces.append(trace)
                if cli.on_trace:
                    cli.on_trace(trace)
            backend = replace(cli,on_trace=capture,recover_complete=True)
            start = time.monotonic()
            code = "interrupted"
            try:
                answer = backend.generate(deepcopy(frozen))
                code = None
                return answer
            except BackendError as exc:
                code = str(exc)
                if not traces or not eligible(code,traces[0].details(code)) or n>len(self.backoff):
                    raise
            finally:
                if traces:
                    trace = traces[0]
                    details = deepcopy(trace.details(code))
                    self.used += int(details["process"]["started"])
                    row = dict(logical_decision_id=logical, transport_attempt=n,
                               physical_count=self.used, backoff_seconds=delay,
                               elapsed_seconds=time.monotonic()-start, session_hash=trace.session_hash,
                               usage=trace.usage, error=code, diagnostics=details, timing=trace.times,
                               retry_eligible=eligible(code,details),received_response=details["response_seen"],
                               action_dispatched=False, **fingerprints)
                    attempts.append(row)
                    self.record(row)


def audit(cfg, row, used):
    from .codex_cli import schema
    def require(ok):
        if not ok:
            raise ValueError("Invalid transport history")
    index = row["call"]
    replay = cfg["replay"]
    require(row["replayed"]==(index<=replay))
    attempts = row["transport"]
    if index<=replay:
        require(not attempts and row["usage"] is None)
        return used
    pending = index==replay+1 and "pending_sha256" in cfg
    wire = row["wire_input"] if pending else row["input"]
    if pending:
        require(digest(wire)==cfg["pending_sha256"])
    require(len(attempts)<=1+len(cfg["backoff"])-int(pending) and (attempts or row["error"]))
    for j,x in enumerate(attempts):
        n = j+1+int(pending)
        d = x["diagnostics"]
        used += int(d["process"]["started"])
        require(x["logical_decision_id"]==cfg["offset"]+index and x["transport_attempt"]==n
                and used==x["physical_count"]<=cfg["limit"] and not x["action_dispatched"]
                and x["input_sha256"]==digest(wire)==d["request"]["input_sha256"]
                and x["schema_sha256"]==digest(schema(wire))==d["request"]["schema_sha256"]
                and x["received_response"]==d["response_seen"]
                and (not j or all(x["backoff_seconds"]>=notice.get("retry_after",0)
                                  for notice in attempts[j-1]["diagnostics"]["notices"]))
                and x["error"]==d["error"] and x["retry_eligible"]==eligible(x["error"],d)
                and x["backoff_seconds"]>=(cfg["backoff"][n-2] if n>1 else 0)
                and (j+1==len(attempts) or x["retry_eligible"]))
    if not row["error"]:
        require(attempts[-1]["error"] is None and attempts[-1]["received_response"]
                and attempts[-1]["usage"]==row["usage"])
    return used

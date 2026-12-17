"""Reduce untrusted CLI diagnostics to closed-vocabulary observations, never raw text."""

from hashlib import sha256
import json
import re


def digest(obj):
    return sha256(json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()).hexdigest()


# Both code and type are untrusted. Never copy arbitrary strings, even short ones.
_CODES = {
    "authentication": ("invalid_api_key", "invalid_token", "token_expired", "authentication_error", "unauthorized"),
    "permission": ("forbidden", "access_denied", "permission_denied", "permission_error"),
    "local_permission": ("eacces", "eperm", "sandbox_denied"),
    "quota": ("insufficient_quota", "quota_exceeded", "usage_limit_reached", "insufficient_balance"),
    "rate_limited": ("rate_limit_exceeded", "rate_limit_error", "too_many_requests"),
    "model_unavailable": ("model_not_found", "model_unavailable", "unsupported_model"),
    "context_limit": ("context_length_exceeded",),
    "schema_rejected": ("invalid_json_schema", "invalid_schema"),
    "api_transport": ("connection_error", "connection_reset", "stream_disconnected", "network_error"),
    "cli_error": ("invalid_request_error", "server_error", "api_error", "internal_error"),
}
_CODES = {value: category for category, values in _CODES.items() for value in values}
_HTTP = {401: "authentication", 403: "permission", 429: "rate_limited"}
_STATUS = re.compile(r"\b(?:http(?:/\d(?:\.\d)?)?(?:\s+status)?|(?:response|unexpected)\s+status|status)"
                     r"(?:\s+code)?(?:\s*[:=]\s*|\s+)([45]\d\d)(?=$|[\s,:;)]|\.(?:\s|$))", re.I)
_REASON = re.compile(r"^\s*(401(?=\s+unauthorized\b)|403(?=\s+forbidden\b)|429(?=\s+too many requests\b))", re.I)
_PHRASES = (
    ("quota", r"insufficient[_ ]quota|usage limit reached|quota exceeded|insufficient balance|out of credits"),
    ("model_unavailable", r"model_not_found|model (?:is )?(?:not supported|not available)|does not have access to model|not supported when using"),
    ("rate_limited", r"rate limit(?:ed| exceeded)?|too many requests"),
    ("authentication", r"unauthorized|authentication failed|invalid token|refresh token expired|not logged in"),
    ("permission", r"forbidden|permission denied|access denied|operation not permitted"),
    ("context_limit", r"context length|context window|context_length_exceeded"),
    ("schema_rejected", r"invalid schema|invalid_json_schema|invalid json schema"),
    ("cli_config", r"unexpected argument|unknown feature|error loading config|invalid value for"),
    ("api_transport", r"stream disconnected|reconnecting|connection (?:reset|refused|closed|failed|timed out)|"
                      r"network (?:error|unreachable)|dns (?:error|failure)|error sending request|"
                      r"failed to connect|broken pipe|transport error"),
)
_LOCAL = re.compile(r"\b(?:sandbox(?:-exec)?|os error (?:1|13)|eacces|eperm|file system|filesystem|"
                    r"open file|read file|write file|operation not permitted)\b|(?:^|\s)/(?:\S+/)", re.I)


def evidence(event, source="cli_event"):
    """Only examine the error envelope. Never scan serialized events, IDs, items or prompts."""
    nested = event.get("error")
    fields = nested if isinstance(nested, dict) else event
    message = nested if isinstance(nested, str) else fields.get("message", event.get("message"))
    text = message[:8192] if isinstance(message, str) else ""
    # Bare numbers and IDs are not statuses. Ignore URLs and credential-bearing lines.
    text = re.sub(r"(?i)\b[a-z]+://\S+", "", text)
    text = re.sub(r"(?im)\b(?:(?:authorization|cookie|api[_-]?key|token)\s*[:=]|bearer\s+).*$", "", text)
    kind = fields.get("type") if fields is not event else event.get("error_type")
    code = fields.get("code", event.get("code"))
    code, kind = (s if isinstance(s, str) and s.lower() in _CODES else None for s in (code, kind))
    status = status_source = None
    for obj in (fields, event):
        for key in ("http_status", "http_status_code", "status_code", "status"):
            val = obj.get(key)
            if type(val) in (int, str) and re.fullmatch(r"[45][0-9]{2}", str(val)):
                status, status_source = int(val), key
                break
        if status:
            break
    if status is None:
        match = _STATUS.search(text) or _REASON.search(text)
        if match:
            status, status_source = int(match[1]), "message"
    category, basis, summary = "cli_error", "unknown", "unrecognized diagnostic (content withheld)"
    for value, key in ((code, "error_code"), (kind, "error_type")):
        if value and _CODES[value.lower()] != "cli_error":
            category, basis, summary = _CODES[value.lower()], key, value
            break
    if basis == "unknown" and status is not None:
        category, basis, summary = _HTTP.get(status, "cli_error"), "http_status", f"HTTP {status}"
    if basis == "unknown":
        for name, phrases in _PHRASES:
            match = re.search(r"\b(?:" + phrases + r")\b", text, re.I)
            if match:
                category, basis, summary = name, "phrase", match[0].lower()
                break
    if category == "permission" and status is None and basis == "phrase" and _LOCAL.search(text):
        category = "local_permission"
    if category == "local_permission":
        origin = "local"
    elif category == "api_transport":
        origin = "transport"
    elif (status is not None or category in ("model_unavailable", "quota", "rate_limited")
          or category == "authentication" and basis in ("error_code", "error_type")):
        origin = "remote"
    else:
        origin = "unknown"
    return dict(source=source, error_type=kind, error_code=code, http_status=status,
                status_source=status_source, summary=summary[:80], category=category,
                inferred_origin=origin, basis=basis)


def classify(message):
    return evidence({"message": message})["category"]

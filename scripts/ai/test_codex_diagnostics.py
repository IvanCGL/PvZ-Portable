"""Offline CLI streams and a mock Environment. No game, login or model."""
from io import StringIO
import json
import signal
import sys
from unittest import TestCase
from unittest.mock import Mock, patch

from diagnose_codex import diagnose
from pvz_ai import Budgets, Environment, Runner
from pvz_ai.codex_cli import CodexAgent, CodexCLI, decode, schema
from pvz_ai.codex_diagnostics import classify, digest, evidence
from pvz_ai.llm_backend import BackendError
from read_trajectory import read_episodes
from test_codex_cli import OFFLINE, events, inputs_for, jobs

REQ = dict(instructions="synthetic", prompt="{}", single_fact=True)
SECRET = "canary-401-403-429-secret"
RECONNECT = {"type": "error", "message": "Reconnecting... 1/5 (stream disconnected)"}
DENIAL = {"type": "turn.failed", "error": {"type": "permission_error", "code": "access_denied",
          "status_code": 403, "message": f"Bearer {SECRET}"}}


def child(rows, end="sys.exit(1)", stderr=""):
    data = b"".join(json.dumps(r).encode() + b"\n" for r in rows)
    script = ("import sys, time, signal, os; sys.stdin.buffer.read(); "
              f"print({stderr!r},file=sys.stderr,flush=True); "
              f"sys.stdout.buffer.write({data!r}); sys.stdout.flush(); {end}")
    return patch("pvz_ai.codex_cli.command", return_value=[sys.executable, "-c", script])


class DiagnosticsTests(TestCase):
    def test_evidence(self):
        for text in ("429", "thread_id=f403-429", "request 401", "failure 403", "status 429-x",
                     "URL https://example.invalid/issue?status=403", "unknown account 4032"):
            self.assertEqual(classify(text), "cli_error")
            self.assertIsNone(evidence(dict(message=text))["http_status"])
        for msg, status in (("HTTP/2 401", 401), ("unexpected status 403 Forbidden", 403),
                            ("status code: 429", 429), ("503 xyz", None)):
            self.assertEqual(evidence({"message": msg})["http_status"], status)
        remote = evidence(DENIAL)
        self.assertEqual((remote["category"], remote["inferred_origin"], remote["http_status"]),
                         ("permission", "remote", 403))
        self.assertEqual(remote["error_code"], "access_denied")
        for code, expected in (("insufficient_quota", "quota"), ("model_not_found", "model_unavailable"),
                               ("invalid_token", "authentication"), ("rate_limit_exceeded", "rate_limited")):
            item = evidence(dict(error=dict(code=code, message="connection reset")))
            self.assertEqual((item["basis"], item["category"]), ("error_code", expected))
        unknown = evidence({"type": "error", "id": "auth-403", "message": SECRET, "code": SECRET})
        self.assertEqual((unknown["inferred_origin"], unknown["error_code"]), ("unknown", None))
        self.assertNotIn(SECRET, json.dumps(unknown))
        self.assertEqual(classify("permission denied"), "permission")
        self.assertEqual(classify("failed to open file: permission denied (os error 13)"), "local_permission")
        self.assertEqual(classify("sandbox-exec: Operation not permitted"), "local_permission")

    def test_terminal_and_nonterminal(self):
        base = events('{"answer":7}').splitlines()
        spec = schema(REQ)

        def replay(event, exit_code=0, parts=base):
            data = b"\n".join([*parts[:2], json.dumps(event).encode(), *parts[2:]])
            return decode(exit_code, data, b"", spec)

        self.assertEqual(json.loads(replay(RECONNECT)["output"]), {"answer": 7})
        for event in (DENIAL, dict(RECONNECT, will_retry=False), dict(RECONNECT, type="turn.failed"),
                      dict(type="error", message="unknown"), dict(type="error", message="HTTP 403")):
            with self.assertRaises(BackendError):
                replay(event)
        for opts in (dict(exit_code=1), dict(parts=base[:-1]), dict(parts=base[:2]+base[2:][::-1]),
                     dict(parts=events('{"answer":true}').splitlines()),
                     dict(parts=events('{"answer":0,"answer":2}').splitlines())):
            with self.assertRaises(BackendError):
                replay(RECONNECT, **opts)

    def test_shutdown_and_bounded_evidence(self):
        cli = CodexCLI(timeout_seconds=1, _runtime=OFFLINE)
        with child([RECONNECT]*25 + [DENIAL], "sys.exit(7)"), self.assertRaisesRegex(BackendError, "permission") as err:
            cli.generate(REQ)
        d = err.exception.error_details
        self.assertTrue(d["turn_failed"])
        self.assertFalse(d["response_seen"] or d["turn_completed"])
        self.assertEqual(d["location"], "cli_event")
        self.assertEqual((len(d["events"]), len(d["notices"])), (12, 4))
        self.assertEqual(d["events"][-1]["type"], "turn.failed")
        self.assertEqual(d["failure"]["http_status"], 403)
        self.assertNotIn(SECRET, json.dumps(d))
        proc = d["process"]
        self.assertTrue(proc["natural_exit_observed"])
        self.assertEqual(proc["exit_code"], 7)
        self.assertFalse(proc["termination_requested"])
        self.assertIsNone(proc["cleanup_returncode"])
        with child([], "os.kill(os.getpid(),signal.SIGTERM)"), self.assertRaises(BackendError) as err:
            cli.generate(REQ)
        proc = err.exception.error_details["process"]
        self.assertEqual(proc["signal"], signal.SIGTERM)
        self.assertTrue(proc["natural_exit_observed"])
        self.assertFalse(proc["kill_sent"])
        with child([RECONNECT], "time.sleep(3)"), self.assertRaisesRegex(BackendError, "api_timeout") as err:
            cli.generate(REQ)
        d = err.exception.error_details
        proc = d["process"]
        self.assertTrue(proc["kill_sent"] and proc["termination_requested"])
        self.assertFalse(proc["natural_exit_observed"])
        self.assertIsNone(proc["signal"])
        self.assertIsNone(proc["exit_code"])
        self.assertEqual(proc["cleanup_returncode"], -signal.SIGKILL)
        self.assertEqual(proc["termination_reason"], "timeout")
        self.assertEqual(d["notices"][0]["category"], "api_transport")

    def test_reconnect_and_tool_guard(self):
        cli = CodexCLI(timeout_seconds=3, _runtime=OFFLINE)
        rows = list(map(json.loads, events('{"answer":7}').splitlines()))
        rows.insert(2, RECONNECT)
        with child(rows, "sys.exit(0)", stderr="Cookie: " + SECRET):
            reply = cli.generate(REQ)
        d = reply["cli_diagnostics"]
        self.assertEqual(d["notices"][0]["category"], "api_transport")
        self.assertEqual(d["stderr"]["category"], "unknown")
        self.assertNotIn(SECRET, json.dumps(reply))
        self.assertTrue(d["response_seen"] and d["turn_completed"])
        self.assertFalse(d["turn_failed"] or d["process"]["termination_requested"])
        rows.insert(3, {"type": "item.started", "item": {"type": "command_execution", "text": SECRET}})
        with child(rows, "time.sleep(5)"), self.assertRaisesRegex(BackendError, "unexpected_tool") as err:
            cli.generate(REQ)
        d = err.exception.error_details
        self.assertTrue(d["process"]["kill_sent"])
        self.assertEqual(d["process"]["termination_reason"], "unexpected_tool")
        self.assertNotIn(SECRET, json.dumps(d))

    def test_stderr_and_invalid_output(self):
        cli = CodexCLI(timeout_seconds=3, _runtime=OFFLINE)
        text = (f"Permission denied (os error 13) /Users/{SECRET}/settings\n"
                f"Authorization: Bearer {SECRET}\nCookie: {SECRET}\nuser={SECRET}@example.com")
        with child([], stderr=text), self.assertRaisesRegex(BackendError, "local_permission") as err:
            cli.generate(REQ)
        d = err.exception.error_details
        self.assertEqual(d["location"], "stderr")
        self.assertEqual(d["stderr"]["inferred_origin"], "local")
        self.assertNotIn(SECRET, json.dumps(d))
        with patch("pvz_ai.codex_cli.command", return_value=["/does-not-exist/"+SECRET]), \
                self.assertRaisesRegex(BackendError, "cli_launch") as err:
            cli.generate(REQ)
        self.assertFalse(err.exception.error_details["process"]["started"])
        self.assertNotIn(SECRET, json.dumps(err.exception.error_details))
        rows = list(map(json.loads, events(SECRET).splitlines()))
        with child(rows, "sys.exit(0)"), self.assertRaisesRegex(BackendError, "invalid_json") as err:
            cli.generate(REQ)
        d = err.exception.error_details
        self.assertTrue(d["response_seen"] and d["turn_completed"])
        self.assertEqual(d["location"], "decode")
        self.assertNotIn(SECRET, json.dumps(d))

    @patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE)
    def test_agent_to_trajectory(self, preflight):
        case, _ = next(jobs("pool"))
        env = Mock(config=Environment("-", "-", level=21).config)
        env.start.return_value = {"state": "ready", "max_step_ticks": 1000}
        env.reset.return_value = dict(case["observation"], revision=0)
        env.get_legal_actions.return_value = case["legal_actions"]
        records = StringIO()
        with child([{"type": "thread.started", "thread_id": SECRET},
                    {"type": "item.completed", "item": {"type": "reasoning", "text": SECRET}},
                    RECONNECT, DENIAL], stderr="Cookie: " + SECRET):
            Runner(env, CodexAgent(400), Budgets(4, 1000, 5), trajectory=records).run()
        env.step.assert_not_called()
        self.assertNotIn(SECRET, records.getvalue())
        call = json.loads(records.getvalue().splitlines()[1])
        d = call["error_details"]
        self.assertEqual(d["request"]["call"], 1)
        self.assertEqual(d["request"]["input_sha256"], digest(call["input"]))
        self.assertEqual(d["request"]["schema_sha256"], digest(schema(call["input"])))
        self.assertEqual(d["request"]["cli_version"], OFFLINE.version)
        self.assertEqual(len(call["session_hash"]), 64)
        self.assertIsNone(call["usage"])
        self.assertIn("cleanup_end", call["timing"])
        self.assertEqual(d["failure"]["error_type"], "permission_error")
        records.seek(0)
        result, = read_episodes(records)
        self.assertEqual((result["reason"], result["model_calls"], result["steps"]), ("permission", 1, 0))

    def test_fixed_control_and_stop(self):
        case, _ = next(jobs("pool"))
        req = inputs_for(case, "original")
        rows = [dict(call=n, input=req, session_hash="old", run_id="test", legal_actions=case["legal_actions"])
                for n in (196, 195)]
        success = dict(output='{"choice":0,"n_ticks":100}', session_hash="new")
        for replies, count in (([success, dict(success, session_hash="two")], 2),
                               ([BackendError("permission")], 1), ([BackendError("quota")], 1),
                               ([BackendError("authentication")], 1), ([BackendError("local_permission")], 1)):
            log = StringIO()
            with patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE), \
                    patch.object(CodexCLI, "generate", side_effect=replies) as send:
                diagnose(rows, log)
            self.assertEqual(send.call_count, count)
            calls = [r["source_call"] for r in map(json.loads, log.getvalue().splitlines()) if r["event"] == "begin"]
            self.assertEqual(calls, [196, 195][:count])

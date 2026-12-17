"""Offline checks only. Synthetic CLI events never enter experimental data."""

import json
import os
from pathlib import Path
from io import StringIO
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import evaluate
from compare_backends import FOLLOWUP, compatible_config, execute, inputs_for, jobs, review
from pvz_ai import LLMAgent
from pvz_ai.codex_cli import CallTrace, CodexCLI, classify, decode, environment, run, schema, Runtime, supported_version
from pvz_ai.llm_backend import BackendError
from read_trajectory import compact_choices


def events(text, item_type="agent_message"):
    rows = [{"type": "thread.started", "thread_id": "offline"},
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": item_type, "text": text}},
            {"type": "turn.completed", "usage": {"input_tokens": 50, "output_tokens": 10,
                                                 "cached_input_tokens": 20, "other": "ignored"}}]
    return b"\n".join(json.dumps(r).encode() for r in rows)


HELP = b"--output-schema --ephemeral --json --sandbox --model --skip-git-repo-check"
OFFLINE = Runtime("/test/codex", "0.178.0-alpha.5")


class PreflightTests(unittest.TestCase):
    def test_core_only(self):
        for value in ("0.177.0", "0.177.0-beta.3", "0.177.4", "0.178.0-alpha.5",
                      "0.177.12-rc.1+apple.2", "0.1000.0", "1.0.0+mac"):
            self.assertTrue(supported_version(value), value)
        for value in ("0.176.999", "0.99.10000-alpha", "0.177", "0.177.x", "1.0.0-",
                      "0.177.0+build extra", "", None):
            self.assertFalse(supported_version(value), value)

    def test_read_legacy_config_without_cli(self):
        legacy = dict(FOLLOWUP.config, version="0.177.4")
        del legacy["cli_min_version"], legacy["cli_version"]
        with patch("pvz_ai.codex_cli.check_runtime") as preflight:
            self.assertTrue(compatible_config(legacy, FOLLOWUP))
            self.assertNotIn("cli_version", legacy)
            current = dict(FOLLOWUP.config, cli_version=OFFLINE.version)
            self.assertTrue(compatible_config(current, FOLLOWUP))
            self.assertFalse(compatible_config(dict(current, reasoning_effort="high"), FOLLOWUP))
            self.assertFalse(compatible_config(dict(current, cli_version="0.17.1"), FOLLOWUP))
            preflight.assert_not_called()

    @patch("pvz_ai.codex_cli.shutil.which", return_value=OFFLINE.executable)
    @patch("pvz_ai.codex_cli.isolated", side_effect=lambda args: args)
    @patch("pvz_ai.codex_cli.run")
    def test_local_once(self, invoke, *_):
        from pvz_ai.codex_cli import CodexAgent
        invoke.side_effect = [(0, b"codex-cli 0.178.0-alpha.5", b""), (0, b"", b"Logged in using ChatGPT"),
                              (0, HELP, b""), (0, events('{"answer":1}'), b""), (0, events('{"answer":2}'), b"")]
        agent = CodexAgent(2)
        self.assertEqual(agent.config["cli_min_version"], "0.177.0")
        self.assertEqual(agent.config["cli_version"], OFFLINE.version)
        self.assertEqual((agent.config["model"], agent.config["reasoning_effort"]), ("gpt-6.2-sol", "low"))
        self.assertEqual(invoke.call_count, 3)
        self.assertEqual(invoke.call_args.args[0][-1], "--help")
        self.assertTrue(all(len(call.args) == 3 for call in invoke.call_args_list))
        for index in (1, 2):
            agent.reset(index)
            agent.set_deadline(time.monotonic() + 10)
            agent.backend.generate({"single_fact": True, "instructions": "test", "prompt": "test"})
        self.assertEqual(invoke.call_count, 5)
        self.assertEqual(sum(c.args[0][-1] == "--version" for c in invoke.call_args_list), 1)

    @patch("pvz_ai.codex_cli.shutil.which", return_value=OFFLINE.executable)
    @patch("pvz_ai.codex_cli.isolated", side_effect=lambda args: args)
    @patch("pvz_ai.codex_cli.run")
    def test_reject_before_game(self, invoke, _, which):
        ok = (0, b"codex-cli 0.177.0", b"")
        login = (0, b"", b"Logged in using ChatGPT")
        for calls, reason in [([], "cli_missing"), ([(0, b"codex-cli 0.99.99", b"")], "cli_version"),
                              ([ok, (1, b"", b"offline")], "chatgpt_login_required"),
                              ([ok, login, (1, b"", b"denied")], "cli_options_or_isolation")]:
            which.return_value = OFFLINE.executable if calls else None
            invoke.side_effect = calls
            argv = ["evaluate", "-", "-", "--agent", "llm", "--backend", "codex"]
            with patch.object(sys, "argv", argv), patch("evaluate.Environment") as env, \
                    patch("evaluate.evaluate") as start, patch("sys.stderr", new_callable=StringIO) as errors:
                self.assertEqual(evaluate.main(), 3)
                env.assert_not_called()
                start.assert_not_called()
                outcome = json.loads(errors.getvalue())
                self.assertEqual((outcome["reason"], outcome["episodes"], outcome["model_calls"]), (reason, 0, 0))
                self.assertEqual(outcome["cli_version"], calls[0][1].split()[1].decode() if calls else None)


class CodexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, _ = next(jobs("probe"))
        cls.req = inputs_for(cls.case, "original")

    def test_public_pairing(self):
        pairs = list(jobs("codex"))
        self.assertEqual(pairs, list(jobs("apple")))
        self.assertEqual(len(pairs), 32)
        for x, key in pairs:
            req = inputs_for(x, key)
            prompt = json.loads(req["prompt"])
            self.assertEqual(compact_choices(prompt, x["observation"]), x["legal_actions"])
            self.assertEqual(set(prompt) - {"question"},
                             {"state", "legal_actions", "n_ticks_range", "calls_left_including_this"})
            self.assertEqual(prompt["calls_left_including_this"], 450)
            self.assertEqual(req, inputs_for(dict(x, labels={}, run_id="redacted"), key))
            if key != "original":
                self.assertEqual(schema(req)["properties"], {"answer": {"type": "integer"}})

    def test_schema_and_events(self):
        spec = schema(self.req)
        self.assertEqual(spec["properties"]["choice"]["maximum"], len(self.case["legal_actions"]) - 1)
        for s in ('{}', '{"choice":0,"n_ticks":true}', '{"choice":-1,"n_ticks":100}',
                  '{"choice":0,"n_ticks":1001}', '{"choice":0,"n_ticks":99}',
                  '{"choice":0,"choice":1,"n_ticks":100}', '{"choice":0,"n_ticks":100,"extra":2}'):
            with self.assertRaises(BackendError):
                decode(0, events(s), b"", spec)
        with self.assertRaisesRegex(BackendError, "unexpected_tool"):
            decode(0, events("irrelevant", "command_execution"), b"", spec)
        for raw in (b"invalid", b"", events("{}") + b"\n" + events("{}")):
            with self.assertRaisesRegex(BackendError, "cli_events"):
                decode(0, raw, b"", spec)
        reply = decode(0, events('{"answer":0}'), b"", schema({"single_fact": True}))
        self.assertEqual(reply["usage"], {"input_tokens": 50, "output_tokens": 10, "cached_input_tokens": 20})

    @patch("pvz_ai.codex_cli.shutil.which", return_value="/test/codex")
    @patch("pvz_ai.codex_cli.isolated", side_effect=lambda args: args)
    @patch("pvz_ai.codex_cli.run")
    def test_agent_and_isolation(self, invoke, *_):
        invoke.side_effect = [(0, b"codex-cli 0.177.4", b""),
                              (0, b"", b"Logged in using ChatGPT\n"), (0, HELP, b""),
                              (0, events('{"choice":1,"n_ticks":100}'), b"")]
        agent = LLMAgent(CodexCLI(), max_retries=0, max_calls=450)
        decision = agent.decide(self.case["observation"], self.case["legal_actions"])
        self.assertEqual(decision.action, self.case["legal_actions"][1])
        args, folder, _, payload = invoke.call_args.args
        self.assertFalse(Path(folder).exists())
        for flag in ("--ephemeral", "--ignore-user-config", "--no-daemon", "read-only",
                     'forced_login_method="chatgpt"', "--output-schema"):
            self.assertIn(flag, args)
        self.assertNotIn("resume", args)
        self.assertEqual(payload.decode(), self.req["instructions"] + "\n\n" + self.req["prompt"])
        with patch.dict(os.environ, {"OPENAI_API_KEY": "dummy", "CODEX_API_KEY": "dummy",
                                     "CODEX_THREAD_ID": "dummy", "OPENAI_BASE_URL": "dummy"}):
            self.assertFalse(set(environment()) & {"OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_THREAD_ID",
                                                    "OPENAI_BASE_URL"})

    @patch("pvz_ai.codex_cli.shutil.which", return_value="/test/codex")
    @patch("pvz_ai.codex_cli.run")
    def test_reject_other_login(self, invoke, *_):
        invoke.side_effect = [(0, b"codex-cli 0.177.4", b""), (0, b"", b"API login")]
        with self.assertRaisesRegex(BackendError, "chatgpt_login_required"):
            CodexCLI().generate(self.req)
        self.assertEqual(invoke.call_count, 2)

    def test_failure_classes_and_timeout(self):
        for text, code in (("401 unauthorized", "authentication"), ("usage limit reached", "quota"),
                           ("HTTP 429", "rate_limited"), ("403 forbidden", "permission"),
                           ("model_not_found", "model_unavailable"), ("invalid schema", "schema_rejected")):
            self.assertEqual(classify(text), code)
        with TemporaryDirectory() as folder, self.assertRaisesRegex(BackendError, "api_timeout"):
            run([sys.executable, "-c", "import time; time.sleep(5)"], folder, CallTrace(0.1, float("inf")))

    def test_stream_timing(self):
        data = events('{"answer":42}')
        script = ("import sys, time; sys.stderr.write('x'*100000); sys.stdin.buffer.read(); "
                  f"sys.stdout.buffer.write({data[:60]!r}); sys.stdout.flush(); time.sleep(0.05); "
                  f"sys.stdout.buffer.write({data[60:]!r})")
        trace = CallTrace(3, float("inf"))
        with TemporaryDirectory() as folder:
            result = run([sys.executable, "-c", script], folder, trace, b"x"*100000)
        self.assertEqual(decode(*result, schema({"single_fact": True}))["usage"], trace.usage)
        marks = [trace.times[k] for k in ("launch_start", "launch_end", "first_event", "response",
                                          "turn_completed", "exit")]
        self.assertEqual(marks, sorted(marks))
        self.assertLess(marks[2], marks[3])

    def test_stream_timeout_reaped(self):
        script = ("import os, time; open('pid', 'w').write(str(os.getpid())); "
                  """print('{"type":"turn.started"}', flush=True); time.sleep(5)""")
        with TemporaryDirectory() as folder:
            trace = CallTrace(90, time.monotonic() + 0.5)
            with self.assertRaisesRegex(BackendError, "api_timeout"):
                run([sys.executable, "-c", script], folder, trace, b"snapshot")
            with self.assertRaises(ProcessLookupError):
                os.kill(int((Path(folder) / "pid").read_text()), 0)
        self.assertIn("first_event", trace.times)
        self.assertNotIn("turn_completed", trace.times)
        self.assertLessEqual(trace.times["timeout"], trace.times["exit"])
        self.assertLess(trace.times["exit"], 3)
        self.assertIsNone(trace.usage)

    def test_stream_rejects_tool(self):
        trace = CallTrace(1, float("inf"))
        with self.assertRaisesRegex(BackendError, "unexpected_tool"):
            trace.event(b'{"type":"item.started","item":{"type":"command_execution"}}')

    def followup(self, replies, truncated=False):
        with patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE), \
                TemporaryDirectory() as folder, patch.object(CodexCLI, "generate", side_effect=replies) as call:
            path = Path(folder) / "offline"
            with path.open("x") as stream:
                execute("followup", FOLLOWUP, stream)
            if truncated:
                path.write_text("\n".join(path.read_text().splitlines()[:-2]))
            summary = review(path, "followup")
            self.assertEqual(call.call_count, summary["attempts"])
            return summary

    def test_fixed_schedule_and_no_retry(self):
        schedule = list(jobs("followup"))
        self.assertEqual([(c["id"], k) for c, k in schedule[:2]], [("D03", "original"), ("D02", "payable")])
        self.assertEqual(schedule[2:], list(jobs("apple")))
        # An incorrect integer on D02 is still a valid probe. Invalid formal outputs consume one slot.
        replies = [dict(output='{"answer":-3}' if key != "original" else '{"choice":0,"n_ticks":100}',
                        session_hash=str(i)) for i, (_, key) in enumerate(schedule)]
        replies[2] = BackendError("invalid_answer")
        replies[5] = BackendError("invalid_choice")
        result = self.followup(replies)
        self.assertEqual((result["stop"], result["attempts"], result["probes"]["valid"]), ("complete", 34, 2))
        self.assertEqual((result["formal"]["failed"], result["formal"]["valid_actions"]), (2, 7))
        self.assertIsNone(result["formal"]["usage"])
        self.assertEqual(self.followup(replies[:2] + [BackendError("api_timeout")])["formal"]["attempts"], 1)
        self.assertEqual(self.followup(replies[:2] + [replies[0]])["stop"], "reused_session")

    def test_probe_gate_and_aborted_attempt(self):
        one = dict(output='{"choice":0,"n_ticks":100}', session_hash="one")
        for replies in ([BackendError("permission")], [one, BackendError("invalid_answer")],
                        [one, BackendError("unexpected_tool")], [one, KeyboardInterrupt()]):
            result = self.followup(replies)
            self.assertEqual(result["formal"]["unattempted"], 32)
            self.assertEqual(result["probes"]["failed"], 1)
        result = self.followup([BackendError("quota")], truncated=True)
        self.assertEqual((result["stop"], result["attempts"], result["valid"]), ("incomplete", 1, 0))

    def test_batch_budget_includes_probes(self):
        with patch("compare_backends.time.monotonic", side_effect=[0, 3299, 3299, 3300, 3300, 3300]):
            result = self.followup([dict(output='{"choice":0,"n_ticks":100}', session_hash="one")])
        self.assertEqual((result["stop"], result["attempts"]), ("batch_timeout", 1))

    def test_blocker_ends_batch(self):
        with patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE), \
                TemporaryDirectory() as folder, patch.object(CodexCLI, "generate", side_effect=BackendError("quota")) as call:
            path = Path(folder) / "offline"
            with path.open("x") as stream:
                execute("codex", CodexCLI(), stream)
            summary = review(path, "codex")
            self.assertEqual((call.call_count, summary["unattempted"], summary["stop"]), (1, 31, "quota"))
            self.assertIsNone(summary["tasks"]["payable"]["correct"])
            self.assertIsNone(summary["usage"])
            self.assertEqual(summary["tasks"]["gap"]["attempts"], 0)

    def test_deadline_prevents_generation(self):
        with patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE), \
                TemporaryDirectory() as folder, patch.object(CodexCLI, "generate") as call:
            path = Path(folder) / "offline"
            with path.open("x") as stream, patch("compare_backends.time.monotonic", side_effect=[0, 901]):
                execute("codex", CodexCLI(), stream)
            summary = review(path, "codex")
            self.assertEqual((call.call_count, summary["unattempted"], summary["stop"]), (0, 32, "batch_timeout"))

    def test_no_retry_on_timeout(self):
        with patch("pvz_ai.codex_cli.check_runtime", return_value=OFFLINE), \
                TemporaryDirectory() as folder, patch.object(CodexCLI, "generate",
                                                         side_effect=BackendError("api_timeout")) as call:
            path = Path(folder) / "offline"
            with path.open("x") as stream:
                execute("codex", CodexCLI(), stream)
            report = review(path, "codex")
            self.assertEqual((call.call_count, report["stop"], report["valid"]), (1, "api_timeout", 0))


if __name__ == "__main__":
    unittest.main()

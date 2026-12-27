"""Offline retrospective checks. Never launch a game or the real CLI."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import retrospective as review
from test_codex_cli import events


class RetrospectiveTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.guide = self.project / review.GUIDE
        self.guide.parent.mkdir(parents=True)
        self.guide.write_bytes((review.cli.PROJECT / review.GUIDE).read_bytes())
        self.folder = self.project / "logs/first"
        self.data = dict(scope=dict(first_step=9, last_step=10), steps=[[9], [10]])
        for name in ("PROJECT", "check_runtime", "command", "run"):
            mock = patch.object(review.cli, name, self.project) if name == "PROJECT" else patch.object(review.cli, name)
            mock.start()
            self.addCleanup(mock.stop)
        review.cli.check_runtime.return_value = review.cli.Runtime("offline", "offline")

    def test_new_guide_only_affects_new_inputs(self):
        args = ["unused.jsonl", "--steps", "9", "10", "--out", str(self.folder)]
        with patch.object(review, "records", return_value=self.data):
            review.main(args)
            with self.assertRaises(ValueError):
                review.main(args)
            original = self.guide.read_bytes()
            updated = "方法版本 `review-method-v987`\r\n下一版离线样本\r\n".encode()
            self.guide.write_bytes(updated)
            other = self.folder.with_name("next")
            review.main(args[:-1] + [str(other)])
        for folder, guide in ((self.folder, original), (other, updated)):
            meta = json.loads((folder / "request.json").read_bytes())
            payload = (folder / "input.txt").read_bytes()
            self.assertEqual(meta["method_path"], review.GUIDE.as_posix())
            self.assertIn(f'方法版本 `{meta["method_version"]}`'.encode(), guide)
            self.assertEqual(payload[:meta["method_bytes"]], guide)
            self.assertEqual(payload.count(guide), 1)
            self.assertEqual(meta["method_sha256"], sha256(guide).hexdigest())
            self.assertEqual(meta["input_sha256"], sha256(payload).hexdigest())
            self.assertEqual(meta["max_requests"], 0)
        review.cli.check_runtime.assert_not_called()
        review.cli.run.assert_not_called()

    def test_no_implicit_fallback(self):
        for text in ("", "方法版本 `review-method-v3`\n" * 2):
            self.guide.write_text(text, encoding="utf8")
            with self.assertRaises(ValueError):
                review.prepare(self.data, self.folder, 120, True)
        self.assertFalse(self.folder.exists())
        review.cli.check_runtime.assert_not_called()

    def test_chain_requires_final_receipt_and_keeps_local_steps(self):
        receipt = {"id": "end"}
        parent = dict(result={"steps": 2}, engineering=None, checkpoints=[receipt],
                      last_snapshot=dict(phase="seed_selection", tick=20))
        child = dict(result={"steps": 1}, engineering=None, resumed_from=receipt, initial_tick=20)
        paths = [Path("a/game.jsonl"), Path("b/game.jsonl")]
        facts = self.project / "facts.txt"
        facts.write_text("单独核对", encoding="utf8")

        def sample(path, windows, *, chain_report):
            return dict(scope={"run_id": path.parent.name}, stages=[{"steps": 1}, {"steps": 0}],
                        loadouts=[{"chosen": ["seed"]}, {"chosen": None}], timeline=[[1]])

        with patch.object(review, "overview", side_effect=sample), patch.object(
                review, "summarize", side_effect=[parent, child] * 3):
            data = review.chain(paths, facts)
            meta, payload, _ = review.prepare(data, self.folder, 120)
            self.assertEqual([s["run_id"] for s in meta["scope"]["sources"]], ["a", "b"])
            body = json.loads(payload.splitlines()[-1])
            self.assertEqual(body["fact_checks"], "单独核对")
            self.assertEqual([r["timeline"] for r in body["runs"]], [[[1]], [[1]]])
            self.assertTrue(all(len(r["loadouts"]) == len(r["stages"]) == 1 for r in body["runs"]))
            for origin, tick in (({"id": "older"}, 20), (receipt, 10)):
                child.update(resumed_from=origin, initial_tick=tick)
                with self.assertRaisesRegex(ValueError, "direct continuation"):
                    review.chain(paths)
        review.cli.run.assert_not_called()

    def test_distillation_keeps_provenance_separate(self):
        prior = self.project / "logs/prior"
        prior.mkdir(parents=True)
        text = "原始复盘".encode()
        response = json.dumps({"review": text.decode()}).encode()
        review.save(prior / "first_review.txt", text)
        review.save(prior / "first_response.json", response)
        review.save(prior / "result.json", dict(success=True, text_sha256=sha256(text).hexdigest(),
                                                response_sha256=sha256(response).hexdigest()))
        facts = self.project / "corrections.txt"
        facts.write_text("核对材料", encoding="utf8")
        output = "  保留原文\n" * 250

        def simulate(argv, temp, trace, payload):
            self.assertTrue(payload.startswith(self.guide.read_bytes()))
            self.assertEqual(json.loads(payload.splitlines()[-1]), dict(review=text.decode(), fact_checks="核对材料"))
            for line in events(json.dumps({"review": output})).splitlines():
                trace.event(line)
            return 0, b"", b""

        review.cli.run.side_effect = simulate
        data = review.distillation(prior, "example-v1", facts)
        request = review.prepare(data, self.folder, 120, True)
        review.submit(self.folder, *request)
        record = review.cli.load_experience(self.folder / "experience.json")
        self.assertEqual(record["text"], output)
        self.assertEqual(record["source_sha256"], sha256(text).hexdigest())
        self.assertEqual(record["input_sha256"], request[0]["input_sha256"])
        self.assertEqual(record["method_version"], request[0]["method_version"])
        self.assertNotIn("prior_experience", request[0])
        previous = self.folder / "experience.json"
        archive = self.project / "logs/next"
        args = [str(prior), "--distill", "example-v2", "--facts", str(facts),
                "--prior-experience", str(previous)]
        review.main(args + ["--out", str(archive)])
        meta = json.loads((archive / "request.json").read_bytes())
        self.assertEqual(meta["prior_experience"], dict(path="logs/first/experience.json", version="example-v1",
                         text_sha256=record["text_sha256"], input_sha256=record["input_sha256"]))
        self.assertEqual(meta["scope"]["source_sha256"], sha256(text).hexdigest())
        self.assertEqual(json.loads((archive / "input.txt").read_bytes().splitlines()[-1]),
                         dict(review=text.decode(), fact_checks="核对材料", prior_experience=output))
        previous.write_text(json.dumps(dict(record, text="changed")))
        with self.assertRaisesRegex(ValueError, "digest"):
            review.main(args)
        with self.assertRaisesRegex(ValueError, "requires --distill"):
            review.main(["unused", "--overview", "--prior-experience", str(previous)])
        (prior / "first_review.txt").write_text("edited")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            review.distillation(prior, "example-v2")
        review.cli.run.assert_called_once()

    def test_first_output_and_actual_request(self):
        raw = '{ "review": "  自由文本。  " }'

        def simulate(argv, temp, trace, payload):
            self.assertEqual(payload, (self.folder / "input.txt").read_bytes())
            self.assertTrue(payload.startswith(self.guide.read_bytes()))
            self.assertEqual(json.loads(payload.splitlines()[-1]), self.data)
            for line in events(raw).splitlines():
                trace.event(line)
            return 0, b"", b""

        review.cli.run.side_effect = simulate
        request = review.prepare(self.data, self.folder, 45, True)
        review.submit(self.folder, *request)
        with self.assertRaises(ValueError):
            review.submit(self.folder, *request)
        review.cli.run.assert_called_once()
        self.assertEqual((self.folder / "first_response.json").read_bytes(), raw.encode())
        self.assertEqual((self.folder / "first_review.txt").read_bytes(), json.loads(raw)["review"].encode())
        result = json.loads((self.folder / "result.json").read_bytes())
        self.assertTrue(result["success"])
        self.assertEqual(result["input_sha256"], request[0]["input_sha256"])

    def test_incomplete_turn_keeps_message_without_retry(self):
        def timeout(argv, temp, trace, payload):
            for line in events("unfinished").splitlines()[:-1]:
                trace.event(line)
            raise review.cli.BackendError("api_timeout")

        review.cli.run.side_effect = timeout
        with self.assertRaises(review.cli.BackendError):
            review.submit(self.folder, *review.prepare(self.data, self.folder, 60, True))
        review.cli.run.assert_called_once()
        self.assertEqual((self.folder / "first_response.json").read_bytes(), b"unfinished")
        self.assertFalse((self.folder / "first_review.txt").exists())
        result = json.loads((self.folder / "result.json").read_bytes())
        self.assertEqual((result["success"], result["error"], result["attempts"]), (False, "api_timeout", 1))

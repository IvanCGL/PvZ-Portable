"""Optional real parent checks, with CLI generation disabled."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import resume_continuous as r
from pvz_ai import Environment
from pvz_ai.checkpoints import ValidationError
from pvz_ai.codex_cli import CodexCLI
from strategy_memory import StrategyMemory


@unittest.skipUnless(r.SOURCE.exists(), "Requires Task046 archive")
class Resume(unittest.TestCase):
    def test_prefix(self):
        env, _, obs = r.rebuild()
        d = env["data"]
        s = StrategyMemory.restore(d,obs)
        self.assertEqual(s.version,7)
        self.assertEqual(s.reason(obs),"selection")
        self.assertEqual(json.loads(r.canonical(s.export()["ledger"])),d["strategy"]["ledger"])
        d["strategy_runtime"]["rows"].pop()
        with self.assertRaises(ValidationError):
            StrategyMemory.restore(d,obs)


    @unittest.skipUnless((r.OUT/"summary.jsonl").exists(),"Requires completed continuation")
    def test_continuation(self):
        from continuation_archive import start_record, archive, PATH, materials, read
        start = start_record()
        prefix = read(r.PARENT/"ledger.json")
        branch = archive(PATH,start=start,by_source=prefix[-1]["by_source"])
        first = branch["ledger"][0]
        self.assertEqual(first["global_step"],667)
        self.assertEqual(first["available"],100)
        for key in ("income","spent"):
            self.assertEqual(first["stage"][key],0)
            self.assertEqual(first["total"][key],prefix[-1]["total"][key])
        self.assertEqual(first["version"],8)
        self.assertEqual(branch["reviews"][0]["prior"]["newer_plan_step"],662)
        if read(r.OUT/"summary.jsonl")["outcome"]!="lost":
            with self.assertRaisesRegex(ValueError,"No natural loss"):
                materials("review")


def probe():
    import shutil
    with tempfile.TemporaryDirectory(dir=r.ROOT) as tmp:
        root = Path(tmp)
        copy = shutil.copytree(r.SOURCE,root/r.KEY)
        r.companion(copy).parent.mkdir()
        shutil.copyfile(r.companion(r.SOURCE),r.companion(copy))
        with patch.object(r,"ROOT",root), patch.object(r,"OUT",root/"task046a"), \
                patch.object(r,"SOURCE",copy), patch.object(r,"Environment",lambda binary,assets,**kw:
                    Environment(binary,r.PARENT.parent.parent/"assets",**kw)), \
                patch.object(CodexCLI,"generate",side_effect=AssertionError), \
                patch.object(CodexCLI,"preflight",lambda self:self), \
                patch.object(r.Runner,"_play") as play:
            r.main()
            play.assert_called_once()
            inputs = json.loads((r.OUT/"first-input.json").read_text())
            print(json.loads(inputs["prompt"])["resources"])


if __name__=="__main__":
    probe()

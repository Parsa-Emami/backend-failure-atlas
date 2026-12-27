import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from backend_failure_atlas.cli import evidence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from first_run_report import main


class TestFirstRunReport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.paths = [Path(temp.name) / (v + ".json") for v in ("broken", "fixed")]
        self.records = [evidence("BFA-001", v) for v in ("broken", "fixed")]
        for path, record in zip(self.paths, self.records):
            path.write_text(json.dumps(record), encoding="utf-8")

    def invoke(self, broken=10, fixed=0):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["--broken", str(self.paths[0]), "--broken-exit", str(broken),
                         "--fixed", str(self.paths[1]), "--fixed-exit", str(fixed)])
        self.assertNotIn(str(self.paths[0].parent), out.getvalue())
        self.assertNotIn("PRIVATE", out.getvalue())
        return code, out.getvalue()

    def test_real_pair_allowlists_output(self):
        self.records[0]["extra"] = "PRIVATE"
        self.paths[0].write_text(json.dumps(self.records[0]), encoding="utf-8")
        code, output = self.invoke()
        self.assertEqual(code, 0)
        self.assertIn("Broken: exit=10 ; outcome=invariant_violation ; first_scope_effects=3", output)
        self.assertIn("Fixed: exit=0 ; outcome=invariant_holds ; first_scope_effects=1", output)

    def test_no_partial_report_on_mismatch(self):
        for change in ({"case_id": "BFA-002"}, {"engine": "postgres"}, {"variant": "broken"},
                       {"schema_version": True}, {"observed": {"first_scope_effects": True}},
                       {"diagnostic": "PRIVATE"}, {"outcome": "test_failure"}):
            with self.subTest(change=change):
                self.paths[1].write_text(json.dumps({**self.records[1], **change}), encoding="utf-8")
                code, output = self.invoke()
                self.assertEqual(code, 1)
                self.assertNotIn("Broken: exit=", output)

    def test_bad_exit_or_missing_files(self):
        self.assertEqual(self.invoke(broken=20)[0], 1)
        self.assertEqual(self.invoke(fixed=10)[0], 1)
        for value in (b"PRIVATE", b"[]", b"{}" * 9000, b"\xff"):
            self.paths[0].write_bytes(value)
            self.assertEqual(self.invoke()[0], 1)
        self.paths[0].unlink()
        self.assertEqual(self.invoke()[0], 1)

    def test_ambiguous_or_incomplete_json_cannot_confirm_a_pair(self):
        fixed = self.records[1]
        valid = json.dumps(fixed)
        samples = [
            '{"case_id":"PRIVATE",' + valid[1:],
            valid.replace('"first_scope_effects": 1', '"first_scope_effects": 3, "first_scope_effects": 1'),
            '{"extra": NaN,' + valid[1:],
            json.dumps({k: v for k, v in fixed.items() if k != "diagnostic"}),
        ]
        for sample in samples:
            with self.subTest(sample=sample):
                self.paths[1].write_text(sample, encoding="utf-8")
                code, output = self.invoke()
                self.assertEqual(code, 1)
                self.assertNotIn("Broken: exit=", output)

    def test_evidence_size_limit_includes_the_last_allowed_byte(self):
        payload = json.dumps(self.records[1]).encode("utf-8").ljust(16_384)
        self.paths[1].write_bytes(payload)
        self.assertEqual(self.invoke()[0], 0)
        self.paths[1].write_bytes(payload + b" ")
        self.assertEqual(self.invoke()[0], 1)

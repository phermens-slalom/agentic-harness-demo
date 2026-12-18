import tempfile
import unittest
from pathlib import Path

from harness.factory.bootstrap import security_harness


class SecurityHarnessTests(unittest.TestCase):
    def test_scan_flags_problems(self):
        with tempfile.TemporaryDirectory() as d:
            r = Path(d)
            (r / "AGENTS.md").write_text("x")
            (r / "a.py").write_text("import langchain\nlocation = 'global'\n")
            checks = {f.check for f in security_harness.scan(r).findings}
            self.assertEqual(checks, {"required file", "framework", "residency"})

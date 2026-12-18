from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from harness.control_plane.policy import RiskPolicy
from harness.control_plane.scorers import (
    SCORERS_DIR,
    load_scorers,
    run_scorers,
    scorer_report,
)

from tests.app.harness.control_plane.scorers.helpers import BASE, finished_outcome, run
from tests.helpers import ROOT


def _eval(*args: str) -> tuple[int, dict]:
    out = Path(tempfile.mkdtemp()) / "report.json"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "evals" / "run_evals.py"), "--out", str(out), *args],
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        cwd=ROOT,
    )
    return proc.returncode, (json.loads(out.read_text()) if out.exists() else {"stderr": proc.stderr})


class Isolation(unittest.TestCase):
    def test_scorers_never_change_a_decision_tier_or_approver(self):
        rc_off, off = _eval("--scorers", "off")
        rc_on, on = _eval("--scorers", "scripted")
        self.assertEqual((rc_off, rc_on), (0, 0))
        self.assertEqual(off["scorers"], {"mode": "off"})
        self.assertEqual(on["scorers"]["mode"], "scripted")
        self.assertGreater(len(on["tasks"]), 50)
        self.assertEqual(off["tasks"], on["tasks"])  # decision, tier, approvers, reason, iterations, tokens
        self.assertEqual(off["metrics"], on["metrics"])
        self.assertTrue(all("approvers" in t for t in on["tasks"]))

    def test_scorers_are_reported_per_scorer(self):
        _, report = _eval("--scorers", "scripted")
        per = report["scorers"]["per_scorer"]
        self.assertEqual(sorted(per), ["plan-quality", "review-grounding"])
        for s in per.values():
            self.assertGreater(s["scored"], 0)
            self.assertEqual(s["errors"], {})
            self.assertEqual(sum(s["label_distribution"].values()), s["scored"])
            self.assertIsNotNone(s["pass_rate"])
        self.assertNotIn("rationale", json.dumps(report["scorers"]))

    def test_a_scorer_error_is_reported_not_raised_and_cannot_fail_the_run(self):
        defs = load_scorers()

        class Broken:
            async def ask(self, *a, **k):
                raise RuntimeError("boom")

        out = finished_outcome()
        results = run(run_scorers(out, defs, Broken(), "t", model_id="m"))
        report = scorer_report("scripted", defs, results)
        self.assertEqual(report["per_scorer"]["plan-quality"]["errors"], {"RuntimeError": 1})
        self.assertEqual({r["status"] for r in report["results"]}, {"error"})
        self.assertNotIn("boom", json.dumps(report))

    def test_a_bad_definition_is_a_configuration_error(self):
        d = Path(tempfile.mkdtemp())
        (d / "demo").mkdir()
        (d / "demo" / "scorer.md").write_text(BASE.replace("Grade the plan.\n", ""), encoding="utf-8")
        rc, _ = _eval("--scorers", "scripted", "--scorer-dir", str(d))
        self.assertNotEqual(rc, 0)
        rc_off, _ = _eval("--scorers", "off", "--scorer-dir", str(d))  # off never reads definitions
        self.assertEqual(rc_off, 0)

    def test_workflow_and_gate_do_not_import_scorers(self):
        nodes = sorted((ROOT / "app/harness/control_plane/nodes").glob("*.py"))
        self.assertIn(
            "merge_gate.py", {f.name for f in nodes}, "scanned no gate nodes; was the folder moved?"
        )
        files = [ROOT / "app/harness/factory/workflow.py", *nodes]
        for f in files:
            for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [(node.module or "")] + [a.name for a in node.names]
                self.assertFalse(any("scorers" in n for n in names), f"{f.name} imports a scorer module")
        code = textwrap.dedent(
            """
            import sys
            import harness.factory.workflow, harness.control_plane.nodes.merge_gate  # noqa: F401
            sys.exit(1 if any("scorers" in m for m in sys.modules if m.startswith("harness")) else 0)
            """
        )
        proc = subprocess.run(
            [sys.executable, "-c", code], check=False, env={**os.environ, "PYTHONPATH": str(ROOT / "app")}
        )
        self.assertEqual(proc.returncode, 0)

    def test_scorer_rubrics_are_tier_3(self):
        p = RiskPolicy.load(phase=3)
        self.assertEqual(p.tier_for_file("evals/scorers/plan-quality/scorer.md"), 3)
        self.assertEqual(SCORERS_DIR.name, "scorers")

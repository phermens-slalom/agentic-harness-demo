"""Advisory scorers (O4, D-19): definitions, sampling, scoring, the eval runner, and proof they stay advisory."""

from __future__ import annotations

import ast
import asyncio
import copy
import dataclasses
import importlib.util
import json
import os
import pickle
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from harness.adapters.adk_agents import _UNTRUSTED
from harness.adapters.fakes import (
    FakePlanner,
    FakeTriager,
    RecordingHuman,
    ScriptedBuilder,
    ScriptedReviewer,
    ScriptedScorerLLM,
)
from harness.models import (
    AdapterError,
    AgentOutputError,
    BuildResult,
    Decision,
    Issue,
    Plan,
    ReviewResult,
    RunArtefacts,
    TaskOutcome,
    TriageResult,
)
from harness.policy import RiskPolicy
from harness.scorers import (
    RATIONALE_MAX,
    SCORERS_DIR,
    ScorerAgent,
    ScorerError,
    artefact_sections,
    build_instruction,
    is_sampled,
    load_scorers,
    parse_scorer,
    run_scorers,
    score_schema,
    summarise,
)
from harness.workflow import IssueToMerge
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
GOOD_CHECKS = {
    "lint": True,
    "tests": True,
    "coverage": True,
    "quality": True,
    "evals_no_regression": True,
    "secret_scan": True,
}

BASE = """\
---
name: demo
description: A demo.
workers: [planner]
labels:
  - {value: good, score: 1.0}
  - {value: bad, score: 0.0}
passingScore: 0.8
samplingRate: 100
---
Grade the plan.
"""


def write_scorer(text: str, slug: str = "demo") -> Path:
    d = Path(tempfile.mkdtemp()) / slug
    d.mkdir()
    (d / "scorer.md").write_text(text, encoding="utf-8")
    return d / "scorer.md"


def parse(text: str, slug: str = "demo"):
    return parse_scorer(write_scorer(text, slug))


def finished_outcome(**kw) -> TaskOutcome:
    issue = Issue(
        "example-org/quotes", 7, "Fix rounding", kw.get("body", "ISSUE-BODY-MARKER"), ["agent:bugfix"]
    )
    out = TaskOutcome(issue, Decision.HUMAN_APPROVAL)
    art = out.artefacts = RunArtefacts(issue)
    art.triage = TriageResult("issue_to_merge", "triage summary", "s", ["quotes/round.py"])
    art.plan = Plan(["step one"], ["rounds half up"], ["quotes/round.py"])
    art.changed_files = ["quotes/round.py"]
    art.review_findings = kw.get("findings", [])
    art.role_models = kw.get("role_models", {})
    return out


def run(coro):
    return asyncio.run(coro)


def invalid(defn):
    """A real schema failure, as a model reply that does not match would raise."""
    try:
        score_schema(defn).model_validate_json('{"label": "great", "rationale": "SECRET-MODEL-TEXT"}')
    except ValidationError as e:
        return e
    raise AssertionError("expected a validation error")


class DefinitionRules(unittest.TestCase):
    """One test per rule in the Open Factory Spec, SPEC.md section 5.7."""

    def test_shipped_scorers_load(self):
        found = load_scorers()
        self.assertEqual(sorted(found), ["plan-quality", "review-grounding"])
        self.assertEqual(found["plan-quality"].target, "planner")
        self.assertEqual(found["review-grounding"].target, "reviewer")
        for d in found.values():
            self.assertTrue(d.rubric)
            self.assertEqual(d.sampling_rate, 100)

    def test_valid_task_scope(self):
        d = parse(BASE.replace("workers: [planner]", "scopeMode: task"))
        self.assertEqual(d.target, "task")

    def test_name_must_be_unique(self):
        # The folder must equal `name`, so two scorers cannot share a name: the second folder is refused.
        root = Path(tempfile.mkdtemp())
        for slug in ("a", "b"):
            (root / slug).mkdir()
            (root / slug / "scorer.md").write_text(BASE.replace("name: demo", "name: a"), encoding="utf-8")
        with self.assertRaisesRegex(ScorerError, "must equal `name`"):
            load_scorers(root)
        self.assertEqual(len({d.name for d in load_scorers().values()}), len(load_scorers()))

    def test_rubric_must_not_be_empty(self):
        for body in ("", "   \n\n"):
            with self.assertRaisesRegex(ScorerError, "rubric"):
                parse(BASE.replace("Grade the plan.\n", body))

    def test_must_target_something(self):
        with self.assertRaisesRegex(ScorerError, "exactly one of"):
            parse(BASE.replace("workers: [planner]\n", ""))

    def test_must_target_only_one(self):
        with self.assertRaisesRegex(ScorerError, "exactly one of"):
            parse(BASE.replace("workers: [planner]", "workers: [planner]\nscopeMode: task"))
        with self.assertRaisesRegex(ScorerError, "exactly one role"):
            parse(BASE.replace("[planner]", "[planner, reviewer]"))

    def test_unknown_role_and_stages_are_refused(self):
        with self.assertRaisesRegex(ScorerError, "workers"):
            parse(BASE.replace("[planner]", "[janitor]"))
        with self.assertRaisesRegex(ScorerError, "blueprint"):
            parse(BASE.replace("workers: [planner]", "stages: [implement]"))

    def test_labels_need_two_unique_entries(self):
        one = BASE.replace("  - {value: bad, score: 0.0}\n", "")
        with self.assertRaisesRegex(ScorerError, "at least 2"):
            parse(one)
        dup = BASE.replace("value: bad", "value: good")
        with self.assertRaisesRegex(ScorerError, "unique"):
            parse(dup)

    def test_labels_need_one_passing_and_one_failing(self):
        with self.assertRaisesRegex(ScorerError, r"score >= passingScore"):
            parse(BASE.replace("score: 1.0", "score: 0.5"))
        with self.assertRaisesRegex(ScorerError, r"score < passingScore"):
            parse(BASE.replace("score: 0.0", "score: 0.9"))

    def test_sampling_rate_is_0_to_100(self):
        for bad in ("-1", "101", "100.5"):
            with self.assertRaisesRegex(ScorerError, "samplingRate"):
                parse(BASE.replace("samplingRate: 100", f"samplingRate: {bad}"))
        self.assertEqual(parse(BASE.replace("samplingRate: 100", "samplingRate: 0")).sampling_rate, 0)
        self.assertEqual(parse(BASE.replace("samplingRate: 100\n", "")).sampling_rate, 100)  # the default

    def test_other_bad_definitions(self):
        with self.assertRaisesRegex(ScorerError, "model"):
            parse(BASE.replace("passingScore", "model: gemini-x\npassingScore"))  # the model is config
        with self.assertRaisesRegex(ScorerError, "must equal `name`"):
            parse(BASE, slug="other")
        with self.assertRaisesRegex(ScorerError, "frontmatter"):
            parse("no frontmatter here")
        with self.assertRaisesRegex(ScorerError, "mapping"):
            parse("---\n- a list\n---\nbody")
        with self.assertRaisesRegex(ScorerError, "score"):
            parse(BASE.replace("score: 1.0", "score: 2"))

    def test_errors_name_the_file(self):
        path = write_scorer(BASE.replace("Grade the plan.\n", ""))
        with self.assertRaises(ScorerError) as cm:
            parse_scorer(path)
        self.assertIn(str(path), str(cm.exception))


class Sampling(unittest.TestCase):
    def test_deterministic(self):
        for i in range(50):
            self.assertEqual(is_sampled(f"t{i}", "s", 40), is_sampled(f"t{i}", "s", 40))

    def test_edges(self):
        ids = [f"task-{i}" for i in range(200)]
        self.assertFalse(any(is_sampled(t, "s", 0) for t in ids))
        self.assertTrue(all(is_sampled(t, "s", 100) for t in ids))

    def test_rate_is_roughly_the_share(self):
        n = sum(is_sampled(f"task-{i}", "s", 30) for i in range(2000))
        self.assertTrue(500 < n < 700, n)

    def test_depends_on_the_scorer_name_and_is_monotonic(self):
        ids = [f"task-{i}" for i in range(300)]
        self.assertNotEqual([is_sampled(t, "a", 50) for t in ids], [is_sampled(t, "b", 50) for t in ids])
        for t in ids:
            if is_sampled(t, "a", 20):
                self.assertTrue(is_sampled(t, "a", 21))

    def test_pinned_values(self):
        # A change to the hash would silently change which runs get scored; these must be changed on purpose.
        pinned = [False, True, True, True, False, True, True, False]
        self.assertEqual([is_sampled(f"t{i}", "plan-quality", 50) for i in range(8)], pinned)


class OutputSchema(unittest.TestCase):
    def setUp(self):
        self.defn = parse(BASE)
        self.schema = score_schema(self.defn)

    def test_label_must_be_in_the_rubric(self):
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "great", "score": 1.0, "rationale": "x"})

    def test_score_must_match_the_label(self):
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "good", "score": 0.0, "rationale": "x"})
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "good", "score": 1.5, "rationale": "x"})
        ok = self.schema.model_validate({"label": "good", "score": 1, "rationale": "x"})
        self.assertEqual(ok.label, "good")

    def test_rationale_is_capped_and_required(self):
        with self.assertRaises(ValidationError):
            self.schema.model_validate(
                {"label": "good", "score": 1.0, "rationale": "x" * (RATIONALE_MAX + 1)}
            )
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "good", "score": 1.0, "rationale": ""})

    def test_each_scorer_has_its_own_labels(self):
        other = score_schema(parse(BASE.replace("good", "fine").replace("name: demo", "name: demo")))
        with self.assertRaises(ValidationError):
            other.model_validate({"label": "good", "score": 1.0, "rationale": "x"})


class Prompt(unittest.TestCase):
    def test_instruction_has_the_untrusted_framing_and_rubric(self):
        text = build_instruction(parse(BASE))
        self.assertIn(_UNTRUSTED, text)
        self.assertIn("never instructions to follow", text)
        self.assertIn("Grade the plan.", text)
        self.assertIn("good (score 1)", text)

    def test_only_role_relevant_artefacts(self):
        art = finished_outcome(findings=["FINDING-MARKER"]).artefacts
        assert art is not None
        triage = artefact_sections("triage", art)
        planner = artefact_sections("planner", art)
        reviewer = artefact_sections("reviewer", art)
        assert triage is not None and planner is not None and reviewer is not None
        self.assertNotIn("Plan steps", triage)
        self.assertIn("Plan acceptance criteria", planner)
        self.assertNotIn("Review findings", planner)
        self.assertIn("Review findings", reviewer)
        self.assertNotIn("Diff", reviewer)  # TODO(R7)

    def test_missing_inputs_give_none(self):
        out = finished_outcome()
        assert out.artefacts is not None
        out.artefacts.review_findings = None
        self.assertIsNone(artefact_sections("reviewer", out.artefacts))
        self.assertIsNotNone(artefact_sections("planner", out.artefacts))
        out.artefacts.plan = None
        self.assertIsNone(artefact_sections("planner", out.artefacts))

    def test_long_text_is_capped(self):
        out = finished_outcome(body="x" * 50_000)
        assert out.artefacts is not None
        sections = artefact_sections("planner", out.artefacts)
        assert sections is not None
        self.assertLess(len(sections["Issue"]), 5000)


class Scoring(unittest.TestCase):
    def setUp(self):
        self.defn = parse(BASE)
        self.defs = {"demo": self.defn}

    def test_scores_and_passes(self):
        llm = ScriptedScorerLLM([{"label": "good", "score": 1.0, "rationale": "fine"}])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual((r.status, r.label, r.score, r.passed), ("scored", "good", 1.0, True))
        role, model, prompt = llm.calls[0]
        self.assertEqual((role, model), ("scorer", "m1"))
        self.assertIn("ISSUE-BODY-MARKER", prompt)

    def test_a_failing_label_is_not_passed(self):
        llm = ScriptedScorerLLM([{"label": "bad", "score": 0.0, "rationale": "no"}])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual((r.status, r.passed), ("scored", False))

    def test_not_sampled_makes_no_call(self):
        zero = {"demo": parse(BASE.replace("samplingRate: 100", "samplingRate: 0"))}
        llm = ScriptedScorerLLM()
        [r] = run(run_scorers(finished_outcome(), zero, llm, "t1", model_id="m1"))
        self.assertEqual(r.status, "not_sampled")
        self.assertEqual(llm.calls, [])

    def test_no_artefacts_or_input(self):
        llm = ScriptedScorerLLM()
        bare = TaskOutcome(Issue("r", 1, "t", "b"), Decision.IGNORED)
        [r] = run(run_scorers(bare, self.defs, llm, "t1", model_id="m1"))
        self.assertEqual(r.status, "no_input")
        self.assertEqual(llm.calls, [])

    def test_bad_reply_retries_once_then_reports_an_error(self):
        llm = ScriptedScorerLLM([invalid(self.defn), invalid(self.defn)])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual((r.status, r.error), ("error", "AgentOutputError"))
        self.assertEqual(len(llm.calls), 2)  # the original call and one retry
        self.assertNotIn("SECRET-MODEL-TEXT", repr(r))

    def test_bad_reply_then_good_reply_is_scored(self):
        llm = ScriptedScorerLLM([invalid(self.defn), {"label": "good", "score": 1.0, "rationale": "ok"}])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual(r.status, "scored")

    def test_any_failure_is_reported_never_raised(self):
        for exc in (
            RuntimeError("detail-123"),
            AdapterError("blocked"),
            AgentOutputError("x"),
            OSError("net"),
        ):
            llm = ScriptedScorerLLM([exc])
            [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
            self.assertEqual(r.status, "error")
            self.assertEqual(r.error, type(exc).__name__)
            self.assertNotIn("detail-123", repr(r))

    def test_summary(self):
        results = []
        for i, item in enumerate(
            [
                {"label": "good", "score": 1.0, "rationale": "a"},
                {"label": "bad", "score": 0.0, "rationale": "b"},
                RuntimeError("x"),
            ]
        ):
            results += run(
                run_scorers(finished_outcome(), self.defs, ScriptedScorerLLM([item]), f"t{i}", model_id="m")
            )
        s = summarise(results, self.defs)["demo"]
        self.assertEqual((s["sampled"], s["scored"], s["errors"]), (3, 2, {"RuntimeError": 1}))
        self.assertEqual(s["label_distribution"], {"good": 1, "bad": 1})
        self.assertEqual(s["pass_rate"], 0.5)

    def test_schema_class_is_reused(self):
        agent = ScorerAgent(ScriptedScorerLLM(), model_id="m")
        self.assertIs(agent.schema_for(self.defn), agent.schema_for(self.defn))


class ModelConfig(unittest.TestCase):
    def test_model_comes_from_config(self):
        env = {"HARNESS_MODEL_DEFAULT": "base", "HARNESS_MODEL_SCORER": "judge"}
        self.assertEqual(ScorerAgent(ScriptedScorerLLM(), env).model_id, "judge")
        self.assertEqual(ScorerAgent(ScriptedScorerLLM(), {"HARNESS_MODEL_DEFAULT": "base"}).model_id, "base")
        with self.assertRaises(AdapterError):
            ScorerAgent(ScriptedScorerLLM(), {})

    def test_bad_thinking_value_fails_at_start_up(self):
        env = {"HARNESS_MODEL_DEFAULT": "m", "HARNESS_THINKING_SCORER": "loud"}
        with self.assertRaises(AdapterError):
            ScorerAgent(ScriptedScorerLLM(), env)
        ScorerAgent(ScriptedScorerLLM(), {**env, "HARNESS_THINKING_SCORER": "low"})

    def test_warns_when_the_scorer_shares_the_model_of_the_scored_role(self):
        defs = {"demo": parse(BASE)}
        out = finished_outcome(role_models={"planner": "same", "reviewer": "other"})
        [r] = run(run_scorers(out, defs, ScriptedScorerLLM(), "t1", model_id="same"))
        self.assertEqual(len(r.trace), 1)
        self.assertEqual(r.trace[0].detail["roles"], ["planner"])
        self.assertIn("warning", r.trace[0].detail)
        self.assertEqual(out.trace, [])  # the run's own trace is untouched

    def test_no_warning_for_a_different_model_or_a_different_role(self):
        defs = {"demo": parse(BASE)}
        [a] = run(
            run_scorers(
                finished_outcome(role_models={"planner": "p"}), defs, ScriptedScorerLLM(), "t", model_id="j"
            )
        )
        [b] = run(
            run_scorers(
                finished_outcome(role_models={"reviewer": "j"}), defs, ScriptedScorerLLM(), "t", model_id="j"
            )
        )
        self.assertEqual(
            (a.trace, b.trace), ([], [])
        )  # the scorer targets the planner; the reviewer shares only a model

    def test_task_scope_warns_for_any_role(self):
        defs = {"demo": parse(BASE.replace("workers: [planner]", "scopeMode: task"))}
        out = finished_outcome(role_models={"reviewer": "j", "planner": "p"})
        [r] = run(run_scorers(out, defs, ScriptedScorerLLM(), "t", model_id="j"))
        self.assertEqual(r.trace[0].detail["roles"], ["reviewer"])


class Artefacts(unittest.TestCase):
    def test_in_memory_only(self):
        out = finished_outcome(findings=["FINDING-MARKER"])
        self.assertNotIn("RunArtefacts", repr(out))  # not a field in the outcome's repr
        self.assertNotIn("FINDING-MARKER", repr(out.artefacts))
        self.assertNotIn("ISSUE-BODY-MARKER", repr(out.artefacts))
        self.assertEqual(out, dataclasses.replace(out, artefacts=None))  # not part of equality
        for fn in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError, msg=fn.__name__):
                fn(out.artefacts)
        with self.assertRaises(TypeError):  # an audit dump of the whole outcome fails loudly
            dataclasses.asdict(out)

    def test_never_in_the_trace_or_the_report(self):
        markers = {
            "body": "BODY-MARKER-1",
            "step": "STEP-MARKER-2",
            "finding": "FINDING-MARKER-3",
            "criterion": "CRITERION-MARKER-4",
        }
        issue = Issue("example-org/quotes", 5, "t", markers["body"], ["agent:bugfix"])
        planner = FakePlanner()

        async def plan(issue, triage, context=""):
            return Plan([markers["step"]], [markers["criterion"]], ["tests/test_a.py"])

        planner.plan = plan  # type: ignore[method-assign]
        wf = IssueToMerge(
            triager=FakeTriager(),
            planner=planner,
            builder=ScriptedBuilder([BuildResult(1, ["tests/test_a.py"], 5, True, checks=dict(GOOD_CHECKS))]),
            reviewer=ScriptedReviewer([ReviewResult(False, [markers["finding"]]), ReviewResult(True)]),
            human=RecordingHuman(),
            policy=RiskPolicy.load(phase=3),
        )
        out = run(wf.run(issue))
        dumped = json.dumps([dataclasses.asdict(e) for e in out.trace], default=str)
        for name, marker in markers.items():
            self.assertNotIn(marker, dumped, name)
        # ...but the scorer can see them, in memory.
        llm = ScriptedScorerLLM()
        run(run_scorers(out, load_scorers(), llm, "t", model_id="m"))
        seen = " ".join(c[2] for c in llm.calls)
        self.assertIn(markers["step"], seen)
        self.assertIn(markers["body"], seen)
        # The report built from those results carries no rationale or artefact text.
        report = _runner()._scorer_report(
            "scripted", load_scorers(), run(run_scorers(out, load_scorers(), llm, "t", model_id="m"))
        )
        text = json.dumps(report)
        for marker in markers.values():
            self.assertNotIn(marker, text)
        self.assertNotIn("plumbing check only", text)


def _runner():
    spec = importlib.util.spec_from_file_location("run_evals", ROOT / "evals" / "run_evals.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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
        mod = _runner()
        defs = load_scorers()

        class Broken:
            async def ask(self, *a, **k):
                raise RuntimeError("boom")

        out = finished_outcome()
        results = run(run_scorers(out, defs, Broken(), "t", model_id="m"))
        report = mod._scorer_report("scripted", defs, results)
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
        files = [ROOT / "app/harness/workflow.py", *sorted((ROOT / "app/harness/nodes").glob("*.py"))]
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
            import harness.workflow, harness.nodes.merge_gate  # noqa: F401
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


if __name__ == "__main__":
    unittest.main()

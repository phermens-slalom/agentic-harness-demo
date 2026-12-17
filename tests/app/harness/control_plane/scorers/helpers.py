from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from harness.control_plane.scorers import (
    parse_scorer,
    score_schema,
)
from harness.models import (
    Decision,
    Issue,
    Plan,
    RunArtefacts,
    TaskOutcome,
    TriageResult,
)
from pydantic import ValidationError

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

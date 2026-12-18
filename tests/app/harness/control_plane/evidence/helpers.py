from __future__ import annotations

from harness.control_plane.evidence.gate import GateRecorder
from harness.evidence import EvidenceV1, Stage, Subject, Verb
from harness.models import BuildResult, Decision, GateResult, Issue, ReviewResult

ISSUE = Issue("example-org/quotes", 42, "Fix rounding", "Customer says the total is wrong.", ["agent:bugfix"])
CHECKS = {
    "lint": True,
    "tests": True,
    "coverage": True,
    "quality": True,
    "evals_no_regression": True,
    "secret_scan": True,
}
BUILD = BuildResult(7, ["svc/quote.py"], 30, True, checks=CHECKS)
REVIEW = ReviewResult(approved=True)
GATE = GateResult(Decision.HUMAN_APPROVAL, 2, "phase 3, tier 2: approvals needed from app_team", ["app_team"])


def record(**over) -> EvidenceV1:
    fields = {
        "stage": Stage.VERIFY,
        "verb": Verb.DECIDE,
        "agent_id": "agent-1",
        "subject": Subject(repository="example-org/quotes", issue_number=42),
        "inputs": {"tier": 2},
        "decision": {"outcome": "human_approval"},
    }
    return EvidenceV1.model_validate({**fields, **over})


class MemoryLedger:
    """An AuditPort that keeps records in a list, or fails on demand."""

    def __init__(self, fail: Exception | None = None) -> None:
        self.records: list[EvidenceV1] = []
        self.fail = fail

    def write(self, rec: EvidenceV1) -> None:
        if self.fail:
            raise self.fail
        self.records.append(rec)


def recorder(audit) -> GateRecorder:
    return GateRecorder(audit, "agent-1")

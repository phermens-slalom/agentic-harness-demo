"""One evidence record per advisory scorer result (CP2, O4, D-19).

Stage Verify, verb Record. A record holds the scorer name, the rubric revision (a hash of the rubric text), the
label and the score, and the rationale size-capped and redacted. It holds no artefact text. This module is
imported by the eval runner only; the workflow never imports the scorers or this module (D-19).

A score is advisory, so a record that cannot be written is reported to the caller and never raised: it must not
change a run. (Contrast the gate record, which fails closed.)
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from pathlib import Path

from ...evidence import EvidenceV1, Stage, Subject, Verb
from ...models import AuditWriteError, TaskOutcome
from ...ports import AuditPort
from ..policy import POLICY_DIR
from ..scorers import ScorerDefinition, ScoreResult
from .gate import policy_hash
from .redact import redact_text


def rubric_revision(defn: ScorerDefinition) -> str:
    return hashlib.sha256(defn.rubric.encode("utf-8")).hexdigest()


def score_record(
    result: ScoreResult,
    defn: ScorerDefinition,
    outcome: TaskOutcome,
    *,
    agent_id: str,
    policy_commit_sha: str | None = None,
    policy_dir: Path = POLICY_DIR,
) -> EvidenceV1:
    art = outcome.artefacts
    # Anything the scorer saw is withheld from its own rationale: a model can quote the issue back.
    withhold = [outcome.issue.title, outcome.issue.body, outcome.reason]
    if art is not None:
        withhold += [art.diff, *(art.review_findings or [])]
    return EvidenceV1(
        stage=Stage.VERIFY,
        verb=Verb.RECORD,
        agent_id=agent_id,
        subject=Subject(
            repository=outcome.issue.repo, issue_number=outcome.issue.number, pr_number=outcome.pr_number
        ),
        policy_sha=policy_commit_sha,
        inputs={
            "policy_hash": policy_hash(policy_dir),
            "scorer": defn.name,
            "rubric_revision": rubric_revision(defn),
            "target": result.target,
            "status": result.status,
            "label": result.label,
            "score": result.score,
            "rationale": redact_text(result.rationale, withhold=withhold),
        },
        decision={"kind": "advisory_score", "passed": result.passed},
    )


def record_scores(
    audit: AuditPort,
    results: Iterable[ScoreResult],
    definitions: Mapping[str, ScorerDefinition],
    outcome: TaskOutcome,
    *,
    agent_id: str,
) -> int:
    """Write one record per scored result. Returns how many were not stored (0 is the healthy case)."""
    failed = 0
    for r in results:
        if r.status != "scored" or r.scorer not in definitions:
            continue  # nothing was graded, so there is no score to record
        try:
            audit.write(score_record(r, definitions[r.scorer], outcome, agent_id=agent_id))
        except AuditWriteError:
            failed += 1
    return failed

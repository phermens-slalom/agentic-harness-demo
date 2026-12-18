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
from ...models import TaskOutcome
from ...ports import AuditPort
from ..policy import POLICY_DIR
from ..scorers import ScorerDefinition, ScoreResult
from .gate import policy_hash
from .redact import redact_identifier, redact_text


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
    policy_hash_value: str | None = None,
) -> EvidenceV1:
    art = outcome.artefacts
    # Anything the scorer saw is withheld from its own rationale: a model can quote the issue back.
    withhold = [outcome.issue.title, outcome.issue.body, outcome.reason]
    if art is not None:
        # Everything `artefact_sections` can show a scorer, so a rationale cannot carry it into the ledger.
        withhold += [art.diff, *(art.review_findings or []), *(art.changed_files or [])]
        if art.triage is not None:
            withhold += [art.triage.summary, *art.triage.files]
        if art.plan is not None:
            withhold += [*art.plan.steps, *art.plan.acceptance_criteria, *art.plan.files]
    return EvidenceV1(
        stage=Stage.VERIFY,
        verb=Verb.RECORD,
        agent_id=agent_id,
        subject=Subject(
            repository=outcome.issue.repo, issue_number=outcome.issue.number, pr_number=outcome.pr_number
        ),
        policy_sha=policy_commit_sha,
        inputs={
            "policy_hash": policy_hash_value if policy_hash_value is not None else policy_hash(policy_dir),
            "task_id": redact_identifier(result.task_id, cap=128),
            "run_id": outcome.run_id,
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
    policy_hash_value: str | None = None,
    policy_commit_sha: str | None = None,
) -> int:
    """Write one record per scored result. Returns how many were not stored (0 is the healthy case)."""
    failed = 0
    hashed = policy_hash_value  # given (the run's own), or computed on first use inside the protected path, then kept
    for r in results:
        if r.status != "scored" or r.scorer not in definitions:
            continue  # nothing was graded, so there is no score to record
        try:
            if hashed is None:
                hashed = policy_hash()
            audit.write(
                score_record(
                    r,
                    definitions[r.scorer],
                    outcome,
                    agent_id=agent_id,
                    policy_commit_sha=policy_commit_sha,
                    policy_hash_value=hashed,
                )
            )
        except Exception:  # noqa: BLE001 - building or storing the record failed; a score never stops a run
            failed += 1
    return failed

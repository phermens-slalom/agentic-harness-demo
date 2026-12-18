"""One evidence record per gate decision (CP2, D-07).

The record is built from what the gate decided and what it was shown. Building and writing it reads the decision
and changes nothing: the gate has already decided, and nothing here is passed back to it. If the ledger cannot
store the record, `record` raises `AuditWriteError` and the workflow escalates instead of acting (D-01, fail closed).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from ...evidence import MAX_ITEMS, EvidenceV1, Stage, Subject, Verb
from ...models import BuildResult, GateResult, Issue, ReviewResult, TraceEvent
from ...ports import AuditPort
from ..nodes.tamper_check import find_tampering
from ..policy import POLICY_DIR
from .redact import redact_identifier, redact_text

# Tamper findings by category: the prefix of each deterministic message in `tamper_check`.
_TAMPER_CATEGORIES = (
    ("deleted test file", "deleted_test_file"),
    ("deleted test function", "deleted_test_function"),
    ("added test skip", "added_skip_marker"),
    ("net removal of", "removed_asserts"),
    ("edited eval baseline", "edited_baseline"),
    ("edited test configuration", "edited_test_config"),
    ("edited pytest configuration", "edited_pytest_config"),
    ("lowered numeric eval threshold", "lowered_threshold"),
)


def policy_hash(directory: Path = POLICY_DIR) -> str:
    """SHA-256 over the names and bytes of every file under `policy/`, in sorted order."""
    h = hashlib.sha256()
    for path in sorted(p for p in directory.rglob("*") if p.is_file()):
        h.update(path.relative_to(directory).as_posix().encode())
        h.update(b"\0")
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
        h.update(b"\0")
    return h.hexdigest()


def tamper_categories(diff: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for message in find_tampering(diff):
        category = next((c for prefix, c in _TAMPER_CATEGORIES if message.startswith(prefix)), "other")
        counts[category] = counts.get(category, 0) + 1
    return counts


def guard_findings(trace: Sequence[TraceEvent]) -> dict[str, object]:
    """Input guard hits so far in the run: counts and rule ids (identifiers). Never the matched text."""
    hits = [e.detail for e in trace if e.node == "input_guard"]
    rules = sorted({str(r) for d in hits for r in d.get("rules", [])})
    return {
        "blocked": sum(1 for d in hits if d.get("blocked")),
        "shadow_hits": sum(1 for d in hits if d.get("shadow")),
        **_listed("rule_ids", rules, str),
    }


def _listed(name: str, items: Sequence[Any], one: Callable[[Any], Any] | None = None) -> dict[str, Any]:
    """A list for a record. Past `MAX_ITEMS` the record keeps the first `MAX_ITEMS`, says it was cut and carries a
    digest of the whole list, so a long list is still tied to what the gate saw (it is never dropped silently)."""
    make = one if one is not None else (lambda p: redact_identifier(p, cap=200))
    out: dict[str, Any] = {name: [make(i) for i in items[:MAX_ITEMS]]}
    if len(items) > MAX_ITEMS:
        digest = hashlib.sha256("\n".join(repr(i) for i in items).encode()).hexdigest()
        out[f"{name}_truncated"] = True
        out[f"{name}_sha256"] = digest
    return out


class GateRecorder:
    """Writes the record for one gate decision to an `AuditPort`.

    `agent_id` is the agent's inventory ID. `TODO(CP3)`: the inventory does not exist yet, so the caller names it.
    `policy_commit_sha` is None until policy is pinned to a commit (`PolicySource.commit_sha`).
    """

    def __init__(
        self,
        audit: AuditPort,
        agent_id: str,
        *,
        policy_commit_sha: str | None = None,
        policy_dir: Path = POLICY_DIR,
        policy_hash_value: str | None = None,
        task_id: str | None = None,
    ) -> None:
        self._audit, self._agent_id = audit, agent_id
        self._sha = policy_commit_sha
        self._task_id = task_id  # an eval task's ID, so its records join to its score records
        # Hashed once, when the recorder is built (the workflow builds it beside the policy it loads), so every
        # record names the policy the run started with and not whatever the files hold at write time.
        # `TODO(AI governance team)`: a custom `RiskPolicy` built from elsewhere needs its own hash passed in.
        self._policy_hash = policy_hash_value if policy_hash_value is not None else policy_hash(policy_dir)

    @property
    def policy_hash_value(self) -> str:
        """The hash of `policy/` taken when this recorder was built."""
        return self._policy_hash

    @property
    def policy_commit_sha(self) -> str | None:
        return self._sha

    def build(
        self,
        issue: Issue,
        build: BuildResult,
        review: ReviewResult,
        gate: GateResult,
        *,
        trace: Sequence[TraceEvent] = (),
        role_models: Mapping[str, str] | None = None,
        builder_id: str = "builder-agent",
        raw_outcome: str | None = None,
        run_id: str | None = None,
    ) -> EvidenceV1:
        # Nothing the gate was shown may come back out through free text, even by accident.
        held = [issue.title, issue.body, build.diff, *build.comments, *review.blocking_findings]
        # Identifiers come from the diff and CI, so they are not masked against the diff (that would blank a
        # capability's host and path); they are masked against what a person or attacker wrote.
        held_ids = [issue.title, issue.body, *build.comments, *review.blocking_findings]
        return EvidenceV1(
            stage=Stage.VERIFY,
            verb=Verb.DECIDE,
            agent_id=self._agent_id,
            subject=Subject(repository=issue.repo, issue_number=issue.number, pr_number=build.pr_number),
            policy_sha=self._sha,
            inputs={
                "policy_hash": self._policy_hash,
                "run_id": run_id,
                **({"task_id": redact_identifier(self._task_id, cap=128)} if self._task_id else {}),
                "tier": gate.tier,
                **_listed("changed_paths", build.changed_files),
                # The gate tiers and picks approvers from the old paths of a rename too, so they are evidence.
                **_listed("previous_paths", build.previous_paths),
                "changed_path_count": len(build.changed_files),
                "lines_changed": build.lines_changed,
                "ci_green": build.ci_green,
                # A list, not a dict keyed by name: a check named `auth` is a name here and not a payload key, and two
                # names that redact alike cannot overwrite each other's state.
                **_listed(
                    "checks",
                    sorted(build.checks.items()),
                    lambda kv: {
                        "name": redact_identifier(kv[0], withhold=held_ids, cap=64),
                        "state": "pass" if kv[1] else "fail",
                    },
                ),
                "reviewer_approved": review.approved,
                "guard_findings": guard_findings(trace),
                "tamper_findings": tamper_categories(build.diff),
                "model_ids": {
                    str(r)[:64]: redact_identifier(m, cap=128) for r, m in sorted((role_models or {}).items())
                },
            },
            decision={
                "outcome": gate.decision.value,
                "reason": redact_text(gate.reason, withhold=held),
                "required_approvers": [redact_identifier(a, cap=128) for a in gate.required_approvers],
                "new_capabilities": [redact_identifier(c, cap=200) for c in gate.new_capabilities[:50]],
                # Set only when a reviewer-problem hold changed the gate's own answer: what the gate said first.
                **({"gate_outcome": raw_outcome} if raw_outcome else {}),
            },
            actors=sorted({review.reviewer_id, builder_id}),
        )

    def record(
        self,
        issue: Issue,
        build: BuildResult,
        review: ReviewResult,
        gate: GateResult,
        *,
        trace: Sequence[TraceEvent] = (),
        role_models: Mapping[str, str] | None = None,
        builder_id: str = "builder-agent",
        raw_outcome: str | None = None,
        run_id: str | None = None,
    ) -> EvidenceV1:
        """Build and store the record. Raises `AuditWriteError` if it was not stored."""
        rec = self.build(
            issue,
            build,
            review,
            gate,
            trace=trace,
            role_models=role_models,
            builder_id=builder_id,
            raw_outcome=raw_outcome,
            run_id=run_id,
        )
        self._audit.write(rec)
        return rec

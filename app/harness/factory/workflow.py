"""issue_to_merge workflow: the Build and Verify stages of the golden workflow.

Stages 1-4 and 7-8 (frame, register, provision, connect, release, operate) are
human-gated or handled by the bootstrap CLI; see policy/golden_workflow.yaml. Each trace
event carries the stage id of the node that produced it.

    issue -> triage/route -> plan (+HITL if tier 2+) -> build loop (sandbox, capped)
          -> reviewer agent -> deterministic merge gate -> auto-merge | human approval
    any node -> escalate

Written as a plain async orchestrator over ports so it is testable offline and
auditable line by line. Each method below maps 1:1 onto an ADK 2.0 Workflow node;
see docs/tech/ADK_PORT.md for the port, which you do once you've verified the 2.x
Workflow API in `adk web` against the version you pin.
"""

from __future__ import annotations

import asyncio
import dataclasses
import uuid
from collections.abc import Sequence

from ..control_plane.decisions import MergeGateDecisions
from ..control_plane.evidence.gate import GateRecorder
from ..control_plane.golden import GoldenWorkflow
from ..control_plane.nodes.input_guard import InputGuard
from ..control_plane.policy import RiskPolicy, Routing
from ..control_plane.residency import ResidencyError
from ..models import (
    AdapterError,
    AgentProblem,
    AuditWriteError,
    Decision,
    Issue,
    RunArtefacts,
    TaskOutcome,
    TraceEvent,
)
from ..ports import Builder, DecisionPort, GitHubPort, HumanGate, Planner, Reviewer, Triager
from .repo_context import build_repo_context


class IssueToMerge:
    def __init__(
        self,
        *,
        triager: Triager,
        planner: Planner,
        builder: Builder,
        reviewer: Reviewer,
        human: HumanGate,
        policy: RiskPolicy | None = None,
        routing: Routing | None = None,
        golden: GoldenWorkflow | None = None,
        guard: InputGuard | None = None,
        egress_hosts: Sequence[str] = (),
        repo: GitHubPort | None = None,
        decisions: DecisionPort | None = None,
        gate_recorder: GateRecorder | None = None,
    ):
        self.triager, self.planner, self.builder = triager, planner, builder
        self.reviewer, self.human = reviewer, human
        # Hosts the agent spec declares. TODO(AI governance team): read them from the repo's spec once the
        # GitHub client can read repo files (R2/R6); until then every non-allowlisted host is undeclared.
        self.egress_hosts = tuple(egress_hosts)
        # Read-only repo access for planner/reviewer context. None = no repo context (offline default).
        self.repo = repo
        self.guard = guard  # None = no input scanning (default; opt in via InputGuard.load)
        self.policy = policy or RiskPolicy.load()
        self.routing = routing or Routing.load()
        self.golden = golden or GoldenWorkflow.load()
        # "May this merge?" is asked of the control plane through DecisionPort (D-20).
        self.decisions: DecisionPort = MergeGateDecisions(self.policy) if decisions is None else decisions
        # None = no ledger (the default). With one, each gate decision is recorded before anything acts on it (CP2).
        self.gate_recorder = gate_recorder

    async def run(self, issue: Issue, *, trace_prefix: Sequence[TraceEvent] = ()) -> TaskOutcome:
        """`trace_prefix` holds events from before the workflow started (an automation's shadow-mode alert hit), so
        they are in the trace the gate record is built from."""
        out = TaskOutcome(
            issue=issue, decision=Decision.IGNORED, run_id=str(uuid.uuid4()), trace=list(trace_prefix)
        )
        # Kept for advisory scorers only (O4, D-19). Nothing below reads it back, and it is never traced.
        art = out.artefacts = RunArtefacts(issue)

        def trace(node: str, **detail):
            out.trace.append(TraceEvent(node, detail, self.golden.stage_for_node(node)))

        # 1. Route (deterministic first: no agent:* label -> harness ignores it)
        if self.routing.workflow_for(issue.labels) != "issue_to_merge":
            out.reason = "no matching agent:* route label"
            trace("route", result="ignored")
            return out

        # 1b. Input guard (deterministic): untrusted issue text is scanned before any LLM reads it
        if blocked := await self._scan("issue", f"{issue.title}\n\n{issue.body}", trace):
            return await self._escalate(out, trace, blocked)

        # 1c. Config checks that must be visible in the trace (no content, only names)
        planner_model = getattr(self.planner, "model_id", None)
        if planner_model and planner_model == getattr(self.reviewer, "model_id", None):
            trace("config", warning="reviewer model matches planner model", model=planner_model)
        for role, agent in (
            ("triage", self.triager),
            ("planner", self.planner),
            ("reviewer", self.reviewer),
        ):
            if model_id := getattr(agent, "model_id", None):
                art.role_models[role] = model_id
        for role, agent in (("planner", self.planner), ("reviewer", self.reviewer)):
            skills = getattr(agent, "provenance", None)
            if skills:
                trace("behaviour_artefacts", role=role, skills=[x.as_trace() for x in skills])

        # 2. Triage (LLM)
        try:
            triage = await self.triager.triage(issue)
        except (AdapterError, ResidencyError) as e:
            return await self._escalate(out, trace, f"triage failed: {e}")
        art.triage = triage
        trace("triage", summary=triage.summary, size=triage.estimated_size)
        if triage.problem:
            return await self._escalate_problem(out, trace, "triage", triage.problem)
        if triage.estimated_size == "l":
            return await self._escalate(out, trace, "triage sized task as large; needs splitting")

        # 3. Plan (LLM) + spec gate (HITL)
        context, blocked = await self._repo_context(issue, triage.files, "planner", trace)
        if blocked:
            return await self._escalate(out, trace, blocked)
        try:
            plan = await self.planner.plan(issue, triage, context)
        except (AdapterError, ResidencyError) as e:
            return await self._escalate(out, trace, f"planning failed: {e}")
        art.plan = plan
        if plan.problem:
            return await self._escalate_problem(out, trace, "planner", plan.problem)
        plan_tier = self.policy.tier_for_change(plan.files, 0)
        policy_requires_approval = self.policy.plan_approval == "always" or (
            self.policy.plan_approval == "tier_at_least_2" and plan_tier >= 2
        )
        requires_approval = policy_requires_approval or plan.needs_human_approval
        trace(
            "plan",
            steps=len(plan.steps),
            files=plan.files,
            predicted_tier=plan_tier,
            needs_approval=requires_approval,
            approval_rule=self.policy.plan_approval if policy_requires_approval else "llm_additional",
        )
        if requires_approval and not await self.human.approve_plan(issue, plan):
            return await self._escalate(out, trace, "human rejected plan")

        # 4. Build loop (sandbox), capped by iterations and token budget
        feedback, build = None, None
        review_context: str | None = None
        reviewer_problem: AgentProblem | None = None  # remembered: a rejected loop must not forget it
        for i in range(1, self.routing.max_build_iterations + 1):
            out.build_iterations = i
            build = await self.builder.build(issue, plan, feedback)
            out.tokens_used += build.tokens_used
            out.pr_number = build.pr_number
            art.changed_files = list(build.changed_files)
            trace("build", iteration=i, passed=build.passed, lines=build.lines_changed)
            # PR comments are attacker-influenceable and the builder reads them: scan before anything else.
            if build.comments and (
                blocked := await self._scan("pr_comment", "\n\n".join(build.comments), trace)
            ):
                return await self._escalate(out, trace, blocked)
            if out.tokens_used > self.routing.max_tokens_per_task:
                return await self._escalate(out, trace, "token budget exceeded")
            if not build.passed:
                feedback = self._attempt_note(i + 1) + (
                    f"CI failed: {build.ci_summary or ', '.join(build.failing_checks)}"
                )
                if blocked := await self._scan("build_feedback", feedback, trace):
                    return await self._escalate(out, trace, blocked)
                continue

            # 5. Review (LLM, different identity from builder)
            if review_context is None:
                review_context, blocked = await self._repo_context(issue, plan.files, "reviewer", trace)
                if blocked:
                    return await self._escalate(out, trace, blocked)
            try:
                review = await self.reviewer.review(issue, plan, build, review_context)
            except (AdapterError, ResidencyError) as e:
                return await self._escalate(out, trace, f"review failed: {e}")
            art.review_findings = list(review.blocking_findings)
            trace("review", approved=review.approved, findings=len(review.blocking_findings))
            if review.problem:
                # Recorded, never escalated on its own: until R7 the reviewer sees file names only, so
                # missing_context is common. It forces human approval below instead (it only adds a human).
                if blocked := await self._record_problem(trace, "reviewer", review.problem):
                    return await self._escalate(out, trace, blocked)
                reviewer_problem = review.problem
            if not review.approved and i < self.routing.max_build_iterations:
                feedback = (
                    self._attempt_note(i + 1) + "Review findings:\n" + "\n".join(review.blocking_findings)
                )
                # The reviewer's findings can quote attacker-influenced diff text and go to the builder.
                if blocked := await self._scan("review_feedback", feedback, trace):
                    return await self._escalate(out, trace, blocked)
                continue

            # 6. Merge gate (deterministic)
            try:
                gate = self.decisions.decide(build, review, egress_hosts=self.egress_hosts)
            except AdapterError as e:  # fail closed: no decision means a person decides
                return await self._escalate(out, trace, f"merge decision failed: {e}")
            # The decision the run acts on is the gate's, unless a reviewer that reported a problem holds a
            # would-be merge for a person. The ledger records that effective decision.
            effective, held = gate, False
            if reviewer_problem and gate.decision is Decision.AUTO_MERGE:
                # A reviewer that said it could not judge properly must not be the last word on a merge.
                held = True
                effective = dataclasses.replace(
                    gate,
                    decision=Decision.HUMAN_APPROVAL,
                    reason=f"{gate.reason}; reviewer reported a problem: {reviewer_problem.category.value}",
                    required_approvers=[
                        *self.policy.base_approvers,
                        *(a for a in gate.required_approvers if a not in self.policy.base_approvers),
                    ],
                )
            if self.gate_recorder is not None:
                try:  # record first, then act: a decision that cannot be recorded is not acted on (D-01)
                    await asyncio.to_thread(
                        self.gate_recorder.record,
                        issue,
                        build,
                        review,
                        effective,
                        trace=list(out.trace),
                        role_models=dict(art.role_models),
                        raw_outcome=gate.decision.value if held else None,
                        run_id=out.run_id,
                    )
                except AuditWriteError as e:  # its message holds no record content
                    return await self._escalate(out, trace, f"ledger write failed: {e}")
                except Exception as e:  # noqa: BLE001 - building the record failed; the type only, never the message
                    return await self._escalate(out, trace, f"ledger write failed ({type(e).__name__})")
            out.decision, out.tier, out.reason = gate.decision, gate.tier, gate.reason
            out.required_approvers = gate.required_approvers
            trace(
                "merge_gate",
                decision=gate.decision.value,
                tier=gate.tier,
                reason=gate.reason,
                approvers=gate.required_approvers,
                new_capabilities=gate.new_capabilities,
            )
            if held and reviewer_problem:
                out.decision, out.reason = effective.decision, effective.reason
                out.required_approvers = effective.required_approvers
                trace(
                    "problem_hold",
                    role="reviewer",
                    category=reviewer_problem.category.value,
                    decision=out.decision.value,
                    approvers=out.required_approvers,
                )
            if gate.decision is Decision.ESCALATED:
                return await self._escalate(out, trace, gate.reason)
            if out.decision is Decision.HUMAN_APPROVAL:
                await self.human.notify(issue, f"PR #{build.pr_number} ready for review: {out.reason}")
            return out

        reason = f"build loop hit cap of {self.routing.max_build_iterations}"
        if build:
            missing_checks = self.policy.missing_checks(build.checks)
            if missing_checks:
                reason += "; required checks not reported: " + ", ".join(missing_checks)
        return await self._escalate(out, trace, reason)

    def _attempt_note(self, attempt: int) -> str:
        """Shows the builder the real limit it works within: which attempt this is, and how many remain."""
        cap = self.routing.max_build_iterations
        left = cap - attempt
        tail = "this is the last attempt" if left <= 0 else f"{left} more after this one"
        return f"Attempt {attempt} of {cap} ({tail}). "

    async def _record_problem(self, trace, role: str, problem: AgentProblem) -> str | None:
        """Trace a problem an agent reported. Returns a guard block reason, or None to carry on.

        The category is always traced. The detail is model text, so it is traced only when a guard is
        configured and its scan comes back clean (no block, no shadow hit); otherwise it is dropped.
        """
        detail = ""
        if problem.detail and self.guard:
            g = await asyncio.to_thread(self.guard.check, "agent_problem", problem.detail)
            if not g.ok or g.shadow_hit:
                trace(
                    "input_guard",
                    surface="agent_problem",
                    blocked=not g.ok,
                    shadow=g.shadow_hit,
                    rules=list(g.rule_ids),
                )
            if not g.ok:
                return g.reason
            if not g.shadow_hit:
                detail = problem.detail
        event: dict = {"role": role, "category": problem.category.value}
        if detail:
            event["detail"] = detail
        # Reviewer reports belong to the verify stage; triage and planner reports to the build stage.
        trace("reviewer_problem" if role == "reviewer" else "agent_problem", **event)
        return None

    async def _escalate_problem(
        self, out: TaskOutcome, trace, role: str, problem: AgentProblem
    ) -> TaskOutcome:
        """An agent said it cannot do its job properly: stop and ask a person. The reason is the category only."""
        if blocked := await self._record_problem(trace, role, problem):
            return await self._escalate(out, trace, blocked)
        return await self._escalate(out, trace, f"{role} reported a problem: {problem.category.value}")

    async def _repo_context(
        self, issue: Issue, named_files: list[str], role: str, trace
    ) -> tuple[str, str | None]:
        """Read-only repo context for `role`, scanned by the input guard. Returns (text, block_reason)."""
        if self.repo is None:
            return "", None
        ctx = await build_repo_context(self.repo, issue.repo, self.routing.repo_context, named_files)
        # Names and sizes only: never file content in the trace.
        trace("repo_context", role=role, files=ctx.included, skipped=len(ctx.skipped), bytes=ctx.size)
        if blocked := await self._scan("repo_context", ctx.text, trace):
            return "", blocked
        return ctx.text, None

    async def _scan(self, surface: str, text: str, trace) -> str | None:
        """Scan untrusted text with the input guard; return the block reason, or None to carry on.

        The scanner may call a network service (Model Armor), so it runs in a worker thread rather
        than on the event loop. The trace records the surface and rule ids, never the text.
        """
        if not self.guard:
            return None
        g = await asyncio.to_thread(self.guard.check, surface, text)
        if not g.ok or g.shadow_hit:
            trace(
                "input_guard", surface=surface, blocked=not g.ok, shadow=g.shadow_hit, rules=list(g.rule_ids)
            )
        return None if g.ok else g.reason

    async def _escalate(self, out: TaskOutcome, trace, reason: str) -> TaskOutcome:
        out.decision, out.reason = Decision.ESCALATED, reason
        trace("escalate", reason=reason)
        await self.human.notify(out.issue, f"Escalated: {reason}")
        return out

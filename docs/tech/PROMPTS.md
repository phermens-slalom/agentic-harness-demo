# Prompts and agent signals

How the harness's agents are instructed, and how they tell the harness they are stuck. This is roadmap item
[H4](../ROADMAP.md#h4--unhobble-prompts-and-agent-signals). Prompts, skills and builder profiles change behaviour,
so a change to them is tier 3 and needs a behaviour eval. The builder is the GitHub Copilot coding agent today; Antigravity ([enterprise controls](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-settings)) is a candidate builder (D-23, proposed; residency Q36).

The principles come from [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/) (claude.dev, Dec 2026). They are
model-agnostic. The live before/after comparison for this repo waits on the live
evals in [E1](../ROADMAP.md#e1--live-eval-replay-against-closed-prs-from-representative-repositories). Until then
the dry-run evals only prove the orchestration, not how a model responds to the wording.

## Principles, applied here

| Principle | What it means here | Where |
|---|---|---|
| Give the goal, the reasons and the completion criteria, not a fixed script | The builder is told which issue to resolve and gets the acceptance criteria as its definition of done. The plan's steps are a suggested approach it may depart from if it explains why in the PR body. Triage, planner and reviewer prompts open with their goal. | `CopilotBuilder._instructions`, the `_INSTRUCTION` text in `adk_agents.py`, `agent-builder.agent.md` |
| Show the real limits | Every feedback message to the builder says "Attempt n of N" and how many remain. The reviewer is told it sees file names and repo context but not the diff. R5 adds time and premium requests. | `IssueToMerge._attempt_note`, `AdkReviewer`, [R5](../ROADMAP.md#r5--operational-controls-kill-switch-allowlist-concurrency-time-and-budget-caps) |
| Let an unattended agent report a problem instead of guessing | Triage, plan and review output carry an optional `problem`. The builder asks Copilot to write a "Problems" section in the PR body. | `ProblemOut`, `AgentProblem`, `agent-builder.agent.md` |
| Say why each kept rule exists | Each rule in the template's `AGENTS.md` and `prompts.py` has a short reason, for example the PR size limit points to `max_lines_for_tier_1` in the harness policy. No new rules and no capitals or emphatic words. | `agent-template/AGENTS.md`, `agent/prompts.py` |
| Adjust effort with config, not emphasis | `HARNESS_THINKING_DEFAULT` and `HARNESS_THINKING_<ROLE>` (see [ADK port notes](ADK_PORT.md)). Unset means the model's default. | `thinking_for()` |

A prompt is not authorisation. Permissions, egress, residency and merge rights stay in code, GitHub settings and
IAM. Nothing on this page loosens a gate, an approval, a threshold or a cap.

## Problem reports

A `problem` has a category (`missing_context`, `ambiguous_or_contradictory_issue`, `out_of_scope`,
`environment_failure`, `other`) and a detail of at most 300 characters. The rules:

- **It can only add human involvement,** the same principle as D-04. It never skips a step, lowers a tier or
  changes who must approve.
- **Triage or planner problem: the run escalates.** Nothing is built on a guess. This holds at every phase, including
  where plan approval would not otherwise be asked for.
- **Reviewer problem: recorded, and a would-be auto-merge becomes human approval.** The gate does not see the
  problem and is unchanged; the workflow raises the outcome afterwards and keeps the gate's approvers. It does not
  escalate because, until [R7](../ROADMAP.md#r7--the-reviewer-sees-the-diff-and-lockout-uses-real-github-identities)
  the reviewer sees only file names, so `missing_context` is expected and escalating would stop nearly every live run.
  R7 revisits this once the reviewer sees the diff.
- **Only the category leaves the model's text.** Escalation reasons, notifications and exception messages use the
  category. The detail is model text, so it is put in the trace only when a guard is configured and the scan of
  the `agent_problem` surface is clean. With no guard, or on a hit (including a shadow-mode hit), it is dropped.
- **The builder's "Problems" section is not parsed yet.** `TODO(R2)`: read it from the PR when the real GitHub client
  exists, scan it, and escalate on it.

## Changing a prompt or a skill

A prompt or a skill can make an agent worse as well as better, and a reasonable-looking edit can do it quietly. These
rules come from the [AgentOpt comparison](comparisons/AGENTOPT.md) and are the standard a reviewer holds a change to:

- **Accept a change only when held-out evidence supports it.** Cases the agent was tuned on do not count. Today the
  evidence is a tier 3 review and a behaviour eval. A step that compares the current and the candidate text, with a
  no-skill run for a skill, is planned in [E4](../ROADMAP.md#e4--evidence-for-skill-and-prompt-changes) and is not built.
  Held-out cases are the holdout set from E3, which is not built either.
- **Re-run the skill and prompt evals when the model changes.** The same skill can help one model and hurt another, so
  a result for the old model says little about the new one.
- **Record the model-and-harness pair with every result.** That means the model, its thinking setting and the builder
  or harness version. A result without them cannot be compared later.
- **Gains differ by model.** A stronger model can be left more decisions, which is what the goal-and-reasons wording in
  the table above does, and a weaker one may need more guidance. Which decisions to leave is a question for evidence
  (E1, E4), not for taste. The gate, the tiers and the approvers are never among them.

Nothing here edits a prompt or a skill automatically. A person proposes the change, and the evidence is attached to the
pull request.

## From the internal-factory comparison

Three short points from the [internal-factory comparison](comparisons/INTERNAL_FACTORY.md). None changes a prompt today.

- **A lesson reaches an agent only through a reviewed change.** What a person learns about a recurring defect binds no
  agent until it is written into a binding file (`AGENTS.md`, `policy/`, a prompt, a skill) by a pull request. A ledger of
  recurring defects that would show when that is earned is planned in [O6](../ROADMAP.md#o6--a-findings-ledger-with-recurrence-counts)
  and is not built.
- **A question is not a problem report.** A report stops the run and asks a person, with a fixed category and no model
  text. A question that waits for knowledge and costs no attempt is a possible later addition, not planned (a note on
  [H4](../ROADMAP.md#h4--unhobble-prompts-and-agent-signals)).
- **Observation is not action.** `AGENTS.md` now says that reading state authorises no change. It is guidance for the
  people and agents who work on this repository, and review enforces it.

## Measuring it

Three questions are open and are to be measured with E1, not changed now: whether triage and planning as two
calls earn their cost (Q24), whether the planner should read files through a scanned read tool (Q25), and whether
the `repo_context` caps are too small (Q26). See the [open questions](../ROADMAP.md#open-questions).

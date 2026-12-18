# An internal spec-driven software factory and this harness

How the concepts in a private, internal software factory line up with the parts of this harness. It is a reading aid,
not a claim that we follow that factory. The factory turns a written specification into a graph of small units of work,
gives each to a coding agent in its own working copy, checks what comes back with deterministic gates and an LLM judge,
and lands what passes through a merge queue. This harness decides, with plain code, whether one agent-built change may
merge, and a person approves at phases 1 and 2. They share a conviction (the checking decides, not the agent's own
report) and differ in most mechanism. For other outside practice, see [Harness engineering](HARNESS_ENGINEERING.md) and
[Symphony](SYMPHONY.md).

**Sources and limits.** Read on 15 December 2026, read-only, from a private repository that is not linked here. The
revision read is commit `e704645` on that repository's working branch. This page is written in anonymous mode: it does
not name the project, its tools or its people, and it quotes and copies nothing from it.

- **Read:** the architecture description (in full), the vocabulary file, the section headings of its standards document,
  the operator guidance file, the operations note on its evidence packets, and the section headings of its decision log.
- **Not read:** the code, the tests, most of the decision log, the standards document's body, and the individual
  specifications. Nothing was run. Every statement about the factory is therefore what its own documents say, not what
  its code does, and the page does not say whether any of it works.
- **Not checked:** the documents describe themselves as a target design in places and as implemented in others. This page
  does not try to tell which. A later revision may change any of it.
- **Confidentiality:** no figures, dates, identifiers, product names or paths from the factory are given. Statuses below
  are about this harness only.

## Mapping

Status: **Done** (built and tested), **Partly** (built in part, or with fakes), **Planned** (a roadmap item lists it
under "Done when"), **Different** (we chose another design on purpose), **Not planned** (including an idea that appears
only in a "Consider" note on a roadmap item).

| Concept | In the factory | In this harness | Status | Notes |
|---|---|---|---|---|
| Intent compiled to a graph | A specification in a fixed grammar is parsed mechanically into one unit per user story with declared dependencies, and the graph is validated whole (cycles, dangling edges, unknown names) before anything runs | One issue is one run: triage, plan, build, review, gate ([`workflow.py`](../../../app/harness/factory/workflow.py)). Nothing relates one issue to another | Different | The harness has no multi-unit plan. Blockers between issues are a "Consider" note on [R4](../../ROADMAP.md#r4--webhook-ingress-via-a-queue) |
| Acceptance criteria fixed at dispatch | Criteria are parsed mechanically and hashed when work is handed out. A later edit shows as a drift flag, never as moved goalposts | The planner writes `acceptance_criteria` ([`models.py`](../../../app/harness/models.py), `Plan`). A person approves the plan at phases 1 and 2, and the builder and reviewer both receive it. Nothing records which exact plan was approved | Partly | [R9](../../ROADMAP.md#r9--pin-the-approved-plan-by-content-hash) plans a content hash of the approved plan, recorded in the trace |
| Cheapest signal first | Declared commands run before the LLM judge, which is skipped when a command already failed | The reviewer agent runs only after the builder's checks pass: a failed build feeds back to the builder and `continue`s before review (`workflow.py`, step 5; `test_ci_failure_feeds_back_then_succeeds`) | Done | The ordering is the same. The factory's judge scores per acceptance scenario, ours gives one approve-or-not verdict |
| An LLM never inside the merge gate | The judge runs before CI, and merge-queue checks are deterministic only | [`merge_gate.decide`](../../../app/harness/control_plane/nodes/merge_gate.py) calls no model. It does take the reviewer's `approved` flag as an input, and an unapproved review can only hold a merge back (`HUMAN_APPROVAL`) | Different | Our reviewer's verdict is an input to the gate, though never a way past it. AGENTS.md states the invariant. See [D-19](../../ROADMAP.md#decisions) for the advisory scorers |
| Judge feedback passed on in full | A retry receives the judge's findings verbatim | Review findings and CI failures go to the builder as the next feedback message, after an input-guard scan (`workflow.py`, step 5) | Done | We scan the text first because a finding can quote attacker-influenced diff text |
| A verdict names what "verified" meant | Every result row carries a digest and a one-line summary of the exact verification configuration, so a pass is relative to a named definition | A gate decision names its tier and reason in the in-memory trace. The audit row in [O1](../../ROADMAP.md#o1--opentelemetry-traces-and-an-append-only-audit-log-of-gate-decisions) is to carry a hash of `policy/` and the policy revision | Planned | O1 is not built |
| Evidence written before routing | The result row is written before any decision that depends on it, and written again idempotently if redelivered | The trace is in memory on the outcome and is lost with the process. [R3](../../ROADMAP.md#r3--port-to-an-adk-20-workflow-with-persistent-sessions) and O1 add a durable store and an append-only audit log | Partly | Order matters when O1 lands: record the decision, then act on it |
| Retry ladder | Retry with feedback within a bound, then a specialist debugging role once, then a person | A capped build loop (`max_build_iterations`, 4), then escalation ([`routing.yaml`](../../../policy/routing.yaml)) | Partly | No debugging role. Nothing here suggests one |
| Speculative merge checked before landing | A merge queue builds the combined tree of queued changes and runs the suite on it, so a green check on the branch alone is treated as weak evidence | No merge queue and no `merge_group` trigger exist in this repository (a search of it found neither). The gate is published as a check run by [R1](../../ROADMAP.md#r1--publish-the-gate-as-a-required-check-run-and-generate-codeowners-from-policy), which is planned | Not planned | A "Consider" note on R1 records the point. A pull request's own check is evidence, not proof |
| Landed state read from git | A change counts as landed only when a commit on the default branch says so, or a person attested it in the specification's header, and the two are kept apart | The harness never decides what has landed. The merge gate's decision is its whole output | Not planned | Nothing here compiles a remainder of work from what has landed. Revert and rejection are captured as human outcomes in [O3](../../ROADMAP.md#o3--shadow-the-gate-at-the-next-phase-capture-human-decisions-set-promotion-criteria) |
| A question is not an escalation | An agent that needs knowledge parks its node and asks a person for free text, which costs no attempt. A decision between fixed choices is a different channel with an expiry | An agent reports a `problem` with a fixed category, which only adds human involvement ([H4](../../ROADMAP.md#h4--unhobble-prompts-and-agent-signals), [Prompts](../PROMPTS.md)). There is no free-text channel | Different | A "Consider" note on H4 records the distinction. The category-only rule is deliberate: model text never reaches a reason or a notification |
| Silence is a decision | An escalation expires after a set time and defaults to the safe outcome. A late or unoffered answer is refused by name and recorded | `HumanGate.approve_plan` is a port with a fake and has no expiry ([`ports.py`](../../../app/harness/ports.py)). A durable pause is [R3](../../ROADMAP.md#r3--port-to-an-adk-20-workflow-with-persistent-sessions) and a GitHub-native gate is [W5](../../ROADMAP.md#w5--a-github-native-humangate-now-ready-for-an-external-process-orchestrator-later) | Planned | A "Consider" note on R3 asks that an approval expire to "rejected", not wait for ever |
| Spend attributed without the agent's help | Each attempt gets its own scoped credential, so spend is read from the gateway, not from the agent's own count. It is recorded, not enforced | `tokens_used` comes from the builder, and the Copilot builder reports 0 (`routing.yaml`). [R5](../../ROADMAP.md#r5--operational-controls-kill-switch-allowlist-concurrency-time-and-budget-caps) counts premium requests per loop | Partly | A "Consider" note on R5 records that a number the agent cannot influence is the better source |
| Work preserved when an attempt fails | The working copy's commits are saved to the branch on every exit, including a timeout or a kill | The builder works in GitHub's own environment, and its pull request and branch survive a failed run | Different | No harness code deletes a branch or closes a pull request |
| A ledger of recurring defects | Each open defect or risk is one ledger entry with its mechanism, its evidence and a count of recurrences. A defect class that keeps recurring is promoted into the binding standards, and the ledger is what makes "recurred" a fact | Run outcomes and scorer results feed [O3](../../ROADMAP.md#o3--shadow-the-gate-at-the-next-phase-capture-human-decisions-set-promotion-criteria)'s harvest into draft golden tasks. Nothing counts a defect class across runs | Planned | [O6](../../ROADMAP.md#o6--a-findings-ledger-with-recurrence-counts) plans it. Which counts as "recurred" is Q35 |
| Lessons versus binding rules | What an operator learns stays in memory and binds no agent. It reaches an agent only when written into the next specification's plan as a named hazard. A standard changes only once a class has recurred | Binding material is `AGENTS.md`, the template's instructions and `policy/`, all tier 3 ([D-02](../../ROADMAP.md#decisions)). Skills are pinned by hash. There is no step that asks whether a lesson has earned a place there | Partly | O6's "Done when" adds the step: a promotion is a reviewed pull request that cites the ledger |
| Observation is not action | The guidance for an operator session says that reading state (a status, a finding, a ledger row) authorises no change, and that a fetch, a merge, a dispatch, an answer to an escalation or a push each needs its own stated intent | [`AGENTS.md`](../../../AGENTS.md) now has one invariant line saying so. It binds the agents that work on this repository and is enforced only by review | Partly | Wording only. No test checks an agent's behaviour against it |
| Signed-off evidence for a release | An immutable archive per unit of work holds a machine-readable manifest, a readable report, a digest of the manifest and the exact bytes of attached reports. The tool never fetches, runs or uploads anything it is given. Publishing is a separate step | The release review pack in [W3](../../ROADMAP.md#w3--release-review-pack) is planned as markdown and JSON | Planned | W3's "Done when" now asks for the archive properties: an immutable bundle, a manifest digest, exact attached bytes, bounded sizes and unknown values left as unknown |
| Operator guidance held to tests | The operator guidance file is checked by a test: every command it names must resolve, every path it cites must exist, and it may not state a status that a live source answers | `tests/docs/test_links.py` checks links and heading anchors only. Commands and paths in `AGENTS.md` are not checked | Planned | [H7](../../ROADMAP.md#h7--light-doc-freshness-checks) now includes the command-and-path check |
| Refine before dispatch | A person reads a specification, its plan and its tasks together and checks every reuse claim and line reference against the actual tree before starting work. A plan that cites a moved function costs the implementer a search | The planner reads capped, scanned repo context ([`repo_context.py`](../../../app/harness/factory/repo_context.py), R6), and a person approves the plan at phases 1 and 2 | Partly | We have no check that a file the plan names exists. The planner's `files` list only sets the predicted tier |
| A read-only projection for dashboards | After an epic ends, one versioned directory exports what the stores already hold. It is never a second authority, and a failure of the export affects no verdict | O1 plans traces and an audit table, and [O2](../../ROADMAP.md#o2--emit-prior-requirements-success-metrics) plans metric views over it | Planned | A "Consider" note on O1 and O2 records the rule: telemetry reads decisions and never takes part in them |

## Deliberate differences

- **The factory decides alone, within its own repository. This harness defaults to a person.** Its landing path is
  automatic once the checks pass. Here nothing auto-merges at phases 1 and 2, and from phase 3 only tier 1 can (D-11,
  [O3](../../ROADMAP.md#o3--shadow-the-gate-at-the-next-phase-capture-human-decisions-set-promotion-criteria)). The factory
  records a person's work as an exception to count. Here a person approving is part of the control.
- **One run per issue, not a graph.** Our unit is a governed change to one repository's code, with a tier from the
  files it touches. A graph of dependent stories would need a way to carry a blocker between issues, which is not decided.
- **The reviewer agent's verdict is an input to the gate.** The factory keeps its judge out of CI altogether. Ours can
  only add human involvement (an unapproved review turns a would-be auto-merge into approval by a person), and the gate
  still decides.
- **Model text never reaches a reason.** An agent's reported problem is a fixed category, and its detail reaches the
  trace only after a clean scan. A free-text channel from an agent to a person would be a new path for untrusted text.
- **Controls are policy files that an agent cannot edit.** The factory's binding standards are one document an
  implementer is told to obey. Ours are `policy/` and the agent steering files, tier 3, approved by named people.

## Not taken

- **Specification-to-graph compilation, stories and dependency edges.** See the first row.
- **A debugging role in the retry ladder.** One builder, one reviewer, a capped loop.
- **Landed-state reconciliation and remainder derivation.** There is no multi-unit plan to reconcile.
- **A merge queue.** Only as a "Consider" note on R1.
- **A free-text question channel and a chat-based escalation bridge.** An agent's `problem` stays a category.
- **Host supervision (units, memory probes, an out-of-band alert).** This harness runs on Cloud Run, where the platform
  restarts it. An alert that does not depend on the thing it reports on is worth remembering for R5, but nothing is
  planned.
- **Offline per-epic export bundles.** O1's audit table and O2's views cover the use.

Three ideas are taken as roadmap items: pinning the approved plan by content hash
([R9](../../ROADMAP.md#r9--pin-the-approved-plan-by-content-hash)), a findings ledger with recurrence counts
([O6](../../ROADMAP.md#o6--a-findings-ledger-with-recurrence-counts)), and an immutable evidence-packet format for the
release review pack ([W3](../../ROADMAP.md#w3--release-review-pack)). The doc-freshness item
([H7](../../ROADMAP.md#h7--light-doc-freshness-checks)) is extended rather than duplicated. The rest are "Consider" notes
on R1, R3, R4, R5, H4, O1, O2 and D-15, and one open question (Q35, how many recurrences earn a place in the binding
files).

## Related

[Harness engineering](HARNESS_ENGINEERING.md) · [Symphony](SYMPHONY.md) · [Open Factory Spec](OPEN_FACTORY_SPEC.md) · [AgentOpt](AGENTOPT.md) · [Prompts and agent signals](../PROMPTS.md) · [Roadmap decisions](../../ROADMAP.md#decisions)

# Symphony and this harness

How the concepts in OpenAI's Symphony orchestrator line up with the parts of this harness. It is a reading aid, not a
claim that we follow Symphony. Symphony turns an issue tracker into a control plane that keeps one coding agent running
per open task. This harness decides, with plain code, whether one agent-built change may merge. They overlap less than
the names suggest, and most rows below say so. For the companion page on OpenAI's engineering practices, see
[Harness engineering](HARNESS_ENGINEERING.md).

**Sources and limits.** Read on 14 December 2026 from copies saved by the project owner:

- A PDF print of the OpenAI post
  [An open-source spec for Codex orchestration: Symphony](https://openai.com/index/open-source-codex-orchestration-symphony/)
  (27 April 2026, by Alex Kotliarskyi, Victor Zhu and Zach Brock), read in full.
- A copy of [`SPEC.md`](https://github.com/openai/symphony/blob/main/SPEC.md) from the `openai/symphony` repository
  (2,312 lines, "Draft v1 (language-agnostic)"). The commit the copy came from was not recorded, and it has not been
  compared with the file on GitHub, so section numbers below (written "SPEC 8.4") are those of the copy. Sections 1 to 3,
  4.1.1 to 4.1.3, 5, 6, 7, 8, 9, 10.5, 11.3 to 11.5, 12, 13.1 to 13.5, 14, 15 and 18 were read closely. Sections 4.1.4
  to 4.2, 10.1 to 10.4, 10.6 to 10.7, 11.1, 13.6 to 13.7, 16, 17 and Appendix A were not. The reference implementation
  (in Elixir) was not read.

The post says how OpenAI uses Symphony. The spec defines the service. Where they differ, the table names which one a cell
relies on. CI watching, rebasing, follow-up issues and proof-of-work videos are in the post but not in the spec (a
search of the copy found none of them): in Symphony they are agent behaviour, set by the workflow prompt and the tools
the agent is given. The post's figures, such as the 500% rise in landed pull requests on some teams in the first three
weeks, are OpenAI's own and are not checked here. A later revision of either source may change any of this, so
re-check this page when the spec moves. Anything about Symphony that is not named here has not been checked.

**Symphony's trust posture.** The spec does not set one. It asks each implementation to document its own approval,
sandbox and operator-confirmation posture (SPEC 10.5, 15.1) and says it does not mandate sandbox strength beyond what the
coding agent and host provide (SPEC 2.2). Its example "high-trust" posture auto-approves command and file changes and
fails any turn that asks for user input. Workspace isolation and path checks are required but are not a substitute for
an approval and sandbox policy (SPEC 15.1), and the spec says implementations should not treat tracker data or tool
arguments as trustworthy (SPEC 15.5). The post describes OpenAI's own use, on its own devboxes, as a reference
implementation it does not plan to maintain as a product.

## Mapping

Status: **Done** (built and tested), **Partly** (built in part, or with fakes), **Planned** (a roadmap item lists it
under "Done when"), **Different** (we chose another design on purpose), **Not planned** (including an idea that appears
only in a "Consider" note on a roadmap item).

| Concept | In Symphony | In this harness | Status | Notes |
|---|---|---|---|---|
| Tracker as control plane | The issue tracker (Linear in the spec) is the control plane. Every open task gets an agent, and the ticket's status is the state machine (post; SPEC 1) | A GitHub issue with an `agent:*` route label starts work. [`routing.yaml`](../../../policy/routing.yaml) maps labels to a workflow, and an issue with no such label is ignored ([`workflow.py`](../../../app/harness/factory/workflow.py), step 1). An automation can open such an issue (D-18, [Automations](../AUTOMATIONS.md)) | Partly | The label is a trigger, not a state machine: a run is one call (`IssueToMerge.run`) with its state in memory, and its outcome is a `Decision`. A hosted trigger waits on R2, R3 and R4 |
| `WORKFLOW.md` config and hot reload | One repository-owned file: YAML front matter for tracker, polling, workspace, hooks, agent and Codex settings, plus the prompt. Detecting changes and re-applying them without a restart is required, and an invalid reload keeps the last good config (SPEC 5, 6.2) | Policy is several files in [`policy/`](../../../policy/), validated by strict schemas that reject unknown keys ([`policy_validation/`](../../../app/harness/control_plane/policy_validation/loader.py)). Prompts are in code and the template. Skills are pinned in `policy/skills.lock.yaml` | Different | Policy is read when the workflow object is built. No file watcher exists (a search of `app/` found none). See "Deliberate differences" |
| Poll loop, dispatch and reconciliation | A tick every 30 s by default: reconcile running issues, validate config, fetch candidates, sort by priority, dispatch while slots remain. Reconciliation stops a run whose issue became terminal or inactive (SPEC 8.1, 8.2, 8.5) | No poll loop and no daemon. `IssueToMerge.run(issue)` handles one issue per call and never re-reads the issue once it has started. Webhook ingress through a queue is R4 (D-06) and resumable runs are R3. A schedule can fire an automation, dry-run only today (R8) | Planned | R4 is event-driven, not polling. Reconciliation (stop a run whose issue was closed or unlabelled) is only a "Consider" note on [R3](../../ROADMAP.md#r3--port-to-an-adk-20-workflow-with-persistent-sessions) |
| Per-issue workspaces and path safety | A directory per issue under one root. The agent's working directory must be that workspace, the path must stay inside the root, and the key allows only `[A-Za-z0-9._-]`, with a hash added if anything was replaced. Hooks run on create, before and after a run, and before removal (SPEC 9) | No workspaces. The builder is the Copilot coding agent in GitHub's own environment ([`copilot_builder.py`](../../../app/harness/factory/adapters/copilot_builder.py), [`copilot-setup-steps.yml`](../../../agent-template/.github/workflows/copilot-setup-steps.yml)). The Cloud Run sandbox builder is a stub that raises `NotImplementedError` ([`sandbox_builder.py`](../../../app/harness/factory/adapters/sandbox_builder.py)). Path checks exist for reads only: [`safe_path`](../../../app/harness/factory/repo_context.py) refuses absolute paths and `..`, and a deny list stops secrets reaching a model | Different | Isolation is GitHub's, or the sandbox's if it is ever built (D-10). The triage, planner and reviewer agents are built with no tools ([`adk_agents.py`](../../../app/harness/factory/adapters/adk_agents.py)), so no tool of theirs reaches a filesystem |
| Concurrency limits | A global cap (10 by default) and an optional cap per tracker state (SPEC 5.3.5, 8.3) | None for the harness as a whole. Each automation has `max_open_issues` ([`automations.yaml`](../../../policy/automations.yaml)). R5 plans a cap per repository, a daily task cap and a pause label | Planned | [R5](../../ROADMAP.md#r5--operational-controls-kill-switch-allowlist-concurrency-time-and-budget-caps) |
| Retries, backoff and stall detection | A clean exit schedules a continuation after 1 s. A failure retries after `min(10 s × 2^(attempt−1), 5 min)`. A run with no agent activity for 5 minutes is killed and retried, a turn times out after an hour, and a worker takes at most 20 turns (SPEC 5.3, 7.3, 8.4, 8.5) | A capped build loop: failing CI or a reviewer that does not approve sends feedback to the builder, at most `max_build_iterations` (4) times, then the task escalates ([`workflow.py`](../../../app/harness/factory/workflow.py), [`routing.yaml`](../../../policy/routing.yaml)). The ADK adapters retry once on a schema failure (R6). Any other adapter failure escalates at once. No backoff, stall detection or wall-clock limit exists | Partly | A failure goes to a person, not to a timer. R5 plans a wall-clock cap. Backoff, stall detection and reconciliation are "Consider" notes on R3 and R5 |
| Blocked-by dependencies | The issue model carries `blocked_by` as best-effort metadata. Whether an issue may be dispatched, blockers included, is decided by the tracker adapter's `dispatchable` flag, and the scheduler does not interpret blockers itself (SPEC 4.1.1, 11.3). The post describes agents starting only unblocked tasks, such as a React upgrade blocked on a Vite migration | None. Each issue runs alone, and nothing relates one issue to another | Not planned | A "Consider" note on [R4](../../ROADMAP.md#r4--webhook-ingress-via-a-queue). How a blocker would be recorded on a GitHub issue is not decided |
| Agent-filed follow-up issues | Post only: while working or reviewing, agents file new issues for out-of-scope improvements, which people schedule later. Many are then picked up by agents. The spec leaves ticket writes to the agent's tools (SPEC 11.5) | None. The triage, planner and reviewer agents have no tools. The only code that creates an issue is the automation path (`GitHubPort.create_issue`, "used only by automations"). An agent's reported `problem` (H4) can only add a human | Not planned | Open question Q32: whether agents should file follow-ups, and how such an issue would stay unrouted until a person labels it |
| Hand-off to human review | A successful run can end at a workflow-defined hand-off state such as Human Review, not at Done. The post's board has Human Review, then Merging after human approval (SPEC 1, 11.5; post) | The outcome is `Decision.HUMAN_APPROVAL` with `required_approvers`, and a notification on the PR ([`workflow.py`](../../../app/harness/factory/workflow.py)). `Decision.ESCALATED` notifies with the reason. At phase 1 every agent PR needs a person ([`risk_tiers.yaml`](../../../policy/risk_tiers.yaml)) | Partly | The human step is a port with a fake (`HumanGate`). A durable pause is R3 and a GitHub-native gate is W5 |
| Approval posture | Implementation-defined. Each implementation documents its approval, sandbox and operator-confirmation posture. A run must not stall indefinitely on an approval or user-input request (SPEC 10.5, 15.1) | Fixed in policy and code, not per deployment: risk tiers by path and named approvers ([`risk_tiers.yaml`](../../../policy/risk_tiers.yaml), [`raci.yaml`](../../../policy/raci.yaml)), plan approval by a person in phases 1 and 2 (D-04), and `auto_merge_tiers: []` at phases 1 and 2. The input guard scans untrusted text first | Different | See "Deliberate differences". Phase promotion is evidence-based (D-11, O3) |
| CI watching | Post: before a ticket reaches Merging the system watches CI. This is workflow and agent behaviour, not in the spec | The builder waits for the PR's required checks (`GitHubPort.wait_for_checks`) and feeds a failure back to the builder. The merge gate escalates on a failing or unreported required check (G1, [`merge_gate.py`](../../../app/harness/control_plane/nodes/merge_gate.py)) | Partly | `wait_for_checks` is a port with a fake until R2. Missing evidence is never read as green |
| Rebase, conflict resolution and flaky retry | Post: the system rebases when needed, resolves conflicts and retries flaky checks. Not in the spec | None. A red check is red | Not planned | A rerun that turns a failure green needs a recorded rule for what counts as flaky, and none exists. No harness code merges or rebases (the port has no such call) |
| Proof of work | Post: the agent hands over a review packet, including a video of the feature working in the real product. Not in the spec | The evidence is the gate's decision, tier and reason, the reviewer's findings, the check results and the trace ([`TaskOutcome`](../../../app/harness/models.py)). A durable audit row is O1 and a release review pack is W3 | Partly | Nothing drives an app or records video. See the app-legibility row on the [harness engineering page](HARNESS_ENGINEERING.md) |
| Observability | Structured `key=value` logs carrying `issue_id`, `issue_identifier` and `session_id`. An optional runtime snapshot (running and retrying sessions, token totals, the latest rate-limit payload) and an optional HTTP dashboard (SPEC 13.1 to 13.3) | Each node adds a `TraceEvent` carrying its stage id, held in memory on the outcome. It records names and categories, not text. There is no exporter, snapshot or dashboard. Traces and an append-only audit log are O1 (D-07) | Partly | In-memory only today |
| Keeping tracker tokens from agents | Ticket writes run inside the orchestrator with its credential, as tools the agent calls. The agent process gets results, not the token, and credential variables are removed from its environment (SPEC 10.5, 15.3). The post uses a dynamic `linear_graphql` tool for this | Only the harness holds GitHub App credentials, and there are no personal tokens (AGENTS.md, [Security](../../SECURITY.md)). The triage, planner and reviewer agents have no tools, so they never hold a token. The builder is Copilot, which runs under GitHub's own token handling | Partly | The real GitHub client is R2 (blocked on an authentication decision). What credentials GitHub gives a Copilot session has not been reviewed here |
| Budgets | The spec has no token or money budget. It has `max_turns`, timeouts, concurrency limits and token and rate-limit accounting for reporting (SPEC 5.3, 13.5) | `max_build_iterations` (4) and `max_tokens_per_task` (400,000) in [`routing.yaml`](../../../policy/routing.yaml), enforced in `workflow.py`. The token cap applies only if the builder reports tokens, and Copilot reports 0, so the iteration cap is the real limit there | Partly | R5 plans a wall-clock cap, a premium-request cap, a daily cap and a kill switch |
| Hardening guidance | Do not assume tracker data, repository content or tool arguments are trustworthy. Filter which issues are eligible, narrow tools and credentials (SPEC 15.5) | The input guard scans every untrusted surface before a model reads it ([Input guard](../INPUT_GUARD.md)). Only labelled issues are eligible, and an automation names exact repositories. Capability and tamper checks run in the gate, and residency is checked in the adapters | Partly | Model Armor has run only against a fixture authored from the documented response shape, never a live template (S2) |

## Deliberate differences

- **Fixed steps, not an agent-run state machine.** Symphony's post says rigid state machines worked less well than giving
  agents objectives, and its prompt-and-tools design follows that. Our orchestrator is plain code that is read line by
  line, and no model chooses the next step (the same choice as in the [Open Factory Spec page](OPEN_FACTORY_SPEC.md)).
  Models do bounded jobs, and the builder is told the goal, the acceptance criteria and a suggested approach (H4). The
  reason is the merge gate: it never calls an LLM, so every decision can be tested and explained.
- **Human accountability, not a posture left to each deployment.** Symphony's own workflow has a human review state before
  Merging, so the contrast is not "no humans". The difference is where the rules live. The spec leaves approval and
  sandboxing to each implementation. Here they are policy that is reviewed as a pull request (D-02, tier 3), with named
  approvers, tiers by path, and nothing auto-merging at phases 1 and 2. VISION says humans stay accountable.
- **Event-driven, not polling.** We plan webhook ingress through a queue, with delivery de-duplication and an idempotency
  key per issue (D-06, R3, R4). A poll loop would be a second way to start work that must be reviewed and audited.
- **No hot reload.** Symphony re-reads `WORKFLOW.md` while running. Our policy files control the gate, so they are tier 3
  and change only through a reviewed pull request. Changing the rules of a run that is in flight would be hard to audit.
- **Opt-in, not every open task.** "For every open task, guarantee that an agent is running in its own workspace" is the
  post's core idea. Here work starts only from an `agent:*` label applied by a person, or from an automation that opens a
  labelled issue. The label is the trigger, and the input guard runs before any model reads the text.
- **Caps are ours.** Symphony bounds turns, time and concurrency but sets no token or spend budget. We cap build
  iterations and, once R5 lands, wall-clock time and premium requests.
- **No selection advice recorded.** Neither [VISION](../../VISION.md) nor any other page under `docs/` says when to adopt a
  Symphony-style orchestrator (a search on 14 December 2026 found no such advice), so none is claimed here. The post's
  own trigger was human attention: engineers could comfortably manage about three to five interactive sessions at once,
  and more than that made context-switching the bottleneck. Whether this harness has that problem is unknown, since it
  has not run against real work (E1 is blocked). The external process orchestrator in D-17 is a different job: it holds
  long human waits and delivery lanes, and coordinates agents without authoring them.

## Not taken from Symphony

- **Dispatching every open issue, polling the tracker, and restarting a crashed agent unattended.** A person is told
  instead (see the first three differences).
- **Codex App Server, the Codex agent and an Elixir runtime.** ADK is the only agent framework here (AGENTS.md), and the
  builder is Copilot behind a port.
- **Agent-filed follow-up issues.** Open question Q32.
- **Rebase, conflict resolution and flaky retry by an agent.** No rule exists for deciding that a failure is flaky.
- **A permissive approval posture.** The spec's example auto-approves actions. We have no equivalent and no plan for one.
- **A video proof-of-work packet.** The harness builds agent repositories, not applications with a user interface.

Three of the spec's ideas are recorded as "Consider" notes, not as work: recovery from tracker state without a
database (compared with the Cloud SQL sessions in D-05) and reconciliation on [R3](../../ROADMAP.md#r3--port-to-an-adk-20-workflow-with-persistent-sessions),
blocked-by dependencies on [R4](../../ROADMAP.md#r4--webhook-ingress-via-a-queue), and stall detection on
[R5](../../ROADMAP.md#r5--operational-controls-kill-switch-allowlist-concurrency-time-and-budget-caps).

## Related

[Harness engineering](HARNESS_ENGINEERING.md) · [Open Factory Spec](OPEN_FACTORY_SPEC.md) · [Automations](../AUTOMATIONS.md) · [Roadmap R3](../../ROADMAP.md#r3--port-to-an-adk-20-workflow-with-persistent-sessions) · [R4](../../ROADMAP.md#r4--webhook-ingress-via-a-queue) · [R5](../../ROADMAP.md#r5--operational-controls-kill-switch-allowlist-concurrency-time-and-budget-caps)

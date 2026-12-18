# Roadmap

The backlog for the Agent Control Plane and its reference implementation (not the agents built with them). It holds the
decisions we've made, the work grouped into milestones, and a ready-to-run Claude Code prompt for every item. The
append-only work log is in [`WORKLOG.md`](WORKLOG.md).

- **Scope:** `app/harness`, `policy/`, `evals/`, `agent-template/`, CI, and the repository's own infrastructure. The repo
  is becoming a governance control plane for AI agents on Gemini Enterprise Agent Platform (declare, decide, record and
  reconcile; see [Control plane](tech/CONTROL_PLANE.md)), with the reference implementation (the issue-to-merge workflow,
  the bootstrap CLI and the agent template) beside it. The folder name `app/harness/` is historical; CP1 split it into `control_plane/`
  and `factory/`. The first milestone, CP, builds the control plane's first working slice. Both are proposed (D-20 to D-22).
- **Inputs, in order of precedence:** repository requirements and the illustrative, adaptable RACI policy, then prior
  architecture notes, then public platform documentation, then industry practice.
- **Baseline:** repository snapshot reviewed on 12 Nov 2026.

## How to use this file

1. Pick the top `todo` item in the current milestone whose `Depends on` items are `done`.
2. Open Claude Code in the repo root. Set the model and effort level listed on the item. For items
   marked **plan first**, start in plan mode and approve the plan before any edits.
3. Paste the item's prompt. Each prompt is self-contained, but they all say "read the item in
   `docs/ROADMAP.md`" so the agent sees the acceptance criteria.
4. One item = one branch (`roadmap/<id>-<slug>`) = one PR. In that same PR, the agent sets the item's status
   to `done`, ticks its "Done when" boxes and adds a work-log entry to [`WORKLOG.md`](WORKLOG.md). Merging the PR is the approval, so a merged
   PR means the item is done. There are no follow-up PRs to close out earlier work. If part of the work is
   unfinished, leave the item `doing` or `blocked` and say what is left.
5. If you change an item mid-way, edit it here first. This file is the spec, and the prompt is only a
   pointer to it.

**Status:** `todo` · `doing` · `blocked (reason)` · `review` · `done` · `dropped (reason)`
`done` is set in the PR that does the work, so no PR number is needed (the merge commit links to the PR). `review`
is only for work that is merged but still has a step outside the repository to finish, such as a live run. List
that step in the item. Older entries may read `done (PR #n)` or `done (working tree)`; both mean done.
**Priority:** P0 = before the agent discussion next week · P1 = before the pilot agent · P2 = after the pilot
**Size:** S ≤ half a day · M ≤ 2 days · L > 2 days (split it if you can)

**Choosing the model and effort.** Use Opus with high or extra-high effort for anything security-relevant,
policy-shaping, or architectural: in those areas a subtle mistake becomes a control failure. Use Sonnet
for well-specified implementation work, and Haiku for mechanical cleanup. When an item touches the merge
gate, lean towards more effort, not less.

### Definition of done (applies to every item)

- `ruff check .`, `ruff format --check .`, `codespell`, `ty check`, `pytest -q` and `python evals/run_evals.py` all pass locally and in CI.
- Behaviour changes come with tests. Gate or policy changes also get a golden or adversarial eval task
  (`evals/golden_tasks/`).
- The merge gate still never calls an LLM. No new agent framework (ADK only). No personal tokens.
- Docs touched where behaviour changed (`README.md`, `docs/*.md`).
- This file: item status set to `done`, and a dated entry added to the work log ([`WORKLOG.md`](WORKLOG.md)), in the same PR.
- Anything that needs a stakeholder decision is marked `TODO(<owner>)` in code and listed under
  [Open questions](#open-questions), not guessed silently.

> **Why a markdown file and not only GitHub Issues?** Issues are the better long-term tracker, and each
> ID below is stable so it can be mirrored into an issue or a Project board. But the coding agent needs
> the plan, the decisions and the acceptance criteria in the repo, versioned alongside the code they
> describe. Keep this file as the spec, and link each item to its issue or PR once one exists.

---

## Decisions

Decisions are lightweight ADRs (architecture decision records) written to unblock the work. A decision
marked *proposed* gets built behind config or a port, so it can be reversed cheaply when the appropriate role or owner
rules on it.

| ID | Decision | Why | Status / owner |
|---|---|---|---|
| D-01 | **The merge gate fails closed on missing evidence.** No checks reported, an unknown check state, or a missing required check means escalate, never auto-merge. | Today an empty check report can auto-merge at phase 3. Unknown is not green. | Accepted |
| D-02 | **The files that control the gate are tier 3 and never auto-merge.** That covers policy, CI workflows, CODEOWNERS, rulesets, eval thresholds and baselines, skills/prompts/agent steering files, and tool/agent definitions. AI governance team and security team approve. | Otherwise an agent can edit the grader, permissions, or behaviour that governs it (reward hacking and excessive agency). | Proposed (security team) |
| D-03 | **GitHub enforces the gate, and the harness only decides.** The gate's decision is published as a required check run (`harness/merge-gate`) via the GitHub App, and a repository ruleset requires it. CODEOWNERS is *generated* from `policy/risk_tiers.yaml`. | One source of truth for policy, which GitHub enforces even if the harness is down or bypassed. | Accepted |
| D-04 | **Plan approval by a human is deterministic.** It is always required in phases 1 and 2. From phase 3 it is required when the predicted tier (from the files the plan names plus the issue's labels) is ≥ 2. The LLM's `touches_sensitive_areas` flag can only *add* an approval, never remove one. | An injected issue must not be able to switch off the human checkpoint. | Accepted |
| D-05 | **Runtime: an ADK 2.0 Workflow hosted on Cloud Run** (`australia-southeast2`). Sessions are persisted to Cloud SQL for Postgres in the same region through ADK's database session service. Agent Runtime stays the target for the *agents*, and moving the harness there can be revisited later. | Durable human-approval pauses that survive restarts. A webhook receiver needs plain HTTP anyway. Avoids the reported friction deploying graph workflows to Agent Runtime. | Proposed (platform team) |
| D-06 | **Ingress runs through a queue.** A Cloud Run receiver verifies the GitHub webhook signature, dedupes on `X-GitHub-Delivery`, and enqueues to Cloud Tasks. Workers are idempotent per `(repo, issue)`. | Redelivered webhooks must not start a second Copilot assignment, and bursts must not flood Copilot. | Proposed (platform team ingress route) |
| D-07 | **Audit and telemetry:** OpenTelemetry traces cover workflow, model, tool, handoff and approval operations and go to Cloud Trace (ADK emits GenAI conventions). Every gate decision is also written as an append-only row in BigQuery (`australia-southeast2`) with policy and behaviour-artefact revisions, its inputs and approvers. | Reviewers need to explain why an action happened without retaining secrets or sensitive prompt/tool payloads. In-memory traces are lost on exit. | Proposed (AI governance team) |
| D-08 | **Use what exists before building security (the ladder's Curate rung).** Use gitleaks (pinned) in CI and GitHub secret scanning with push protection where licensed, plus CodeQL, `dependency-review-action` and `zizmor`. `agentic-bootstrap check` keeps only harness-specific rules. | Building our own secret regexes is the ladder's "Code" rung, when an existing tool covers it. | Accepted |
| D-09 | **Model Armor is the primary input scanner, and Sunglasses is a cheap tripwire beside it.** Both sit behind the `InputScanner` port. The harness's own ADK app also registers ADK's `ModelArmorPlugin`. | Pattern matchers miss novel phrasing; adoption of a semantic scanner remains a proposal. | Proposed (security team) |
| D-10 | **Copilot stays the default builder, but residency is an explicit gate on it.** Builder residency becomes policy. If GitHub can't confirm Australian processing for the coding agent, the Cloud Run sandbox builder (Gemini CLI, Melbourne) becomes the fallback for classified repos. | `residency.py` only guards Vertex today. Copilot's in-region processing was US/EU only as of April 2026. | Proposed (security team). **Possible blocker** |
| D-11 | **Phase promotion is evidence-based.** The gate runs in shadow mode at the next phase, and a phase is raised only once the agreed thresholds are met (draft in O3). | Today the rule is "raise after the evals show it's trustworthy", with no criteria. | Proposed (Unassigned) |
| D-12 | **The template is based on an existing reference agent template, pinned by git ref, with a project-specific overlay on top.** `agent-template/` becomes the overlay plus a fallback. Generated repos can be upgraded in place (Copier-style). | Matches prior requirements: the bootstrap starts from existing reference agent template plus project-specific overlay, and must respect teams already on the current version. | Proposed (Unassigned) |
| D-13 | **An `AgentRequest` issue starts an intake agent that authors the agent.** Any person with access to the repository may raise an `AgentRequest` GitHub issue. An ADK intake agent interviews them in plain language on the issue, runs `agentic-bootstrap` to add the agent to the division's existing agent repo, writes the agent's Python (prompts, tools, evals) from their answers, and opens a PR. It only ever *raises* PRs. It never approves, merges, edits gate-controlling files outside the normal PR path, or sets business-owned thresholds. Every PR goes through the merge gate and the named approvers. The first build is a local/CLI prototype against fakes; the hosted trigger follows R2, R3 and R4. | People who own a business problem should not need to write Python, evals and CI config to get an agent. The harness already governs what an AI builder may change, so the intake agent is one more governed builder. | Proposed (AI governance team) |
| D-14 | **Generated agents reach outside systems only through a curated connector library.** The library contains tool templates reviewed by the designated teams (read and write patterns, declared egress hosts, IAM notes, approvers). The intake agent composes and configures them. A need the library cannot meet is flagged for a human build, never improvised. A connector that writes needs the trusted-approval boundary from A1. | The LLM must not invent integrations, hosts or credentials. A fixed library keeps the security team's review load bounded and keeps S3's new-capability detectors meaningful. | Proposed (AI governance team, security team) |
| D-15 | **A different model family reviews what the intake agent generates.** Generator and reviewer are different model families, subject to residency (D-10, `policy/residency.yaml`). Until a second family is approved for use in Australia, use two roles with separate prompts and context and record the gap. The reviewer scores the agent against its Mission Brief and proposes adversarial eval cases. Its opinion is advisory: the merge gate and `agentic-bootstrap check` still decide. | One model grading its own output shares its blind spots. *Consider* (from the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md), not decided): record how much of the artefact the reviewer was shown, so a pass on an abridged view is not read as a pass on the whole. | Proposed (security team) |
| D-16 | **A lane-aware RACI for the delivery process (proposed).** Prototype and Verify have the application team responsible and accountable, with central teams consulted. Harden, release and any tier-3 change keep central-team approval. The accountable role for each Harden activity stays as in `policy/raci.yaml`. See `docs/DELIVERY.md`. | Application teams get autonomy early, and central review stays where the risk is. It would relax `base_approvers` and the `verify` stage approvers in early lanes, so it needs owner sign-off, an eval and compensating controls before any change to `policy/`. The lane must come from a record held outside the agent repo that no LLM node can set (a label is not valid), and changing it is a human-approved, tier-3-equivalent action. `policy/raci.yaml` and `policy/risk_tiers.yaml` are unchanged. | Proposed (Unassigned). Built: No (DP8, blocked on Q20) |
| D-17 | **An external process orchestrator runs the delivery process and its human steps (proposed).** It holds each idea-to-production journey as a long-running case (the delivery-process record), routes human tasks with SLAs and is the UI for non-engineers. The harness is the deterministic evidence-and-decision engine it calls and never calls an LLM. GitHub enforces merges (D-03). An orchestrator approval never replaces the merge gate or a GitHub review, must map to the same team identities, and reviewer lockout (R7) still applies. It coordinates agents and does not author them: agents built through the harness stay ADK only. | Long-running human work is a different job from the short, deterministic issue-to-merge loop. Keeping them apart keeps the gate simple and testable. | Proposed (Unassigned). Built: No (DP10, DP11; blocked on Q21, Q22) |
| D-18 | **Automations only open issues; they never bypass routing, approvals or the gate.** A schedule or an alert may start work, but an automation's only power is to open a GitHub issue carrying one existing `agent:*` route label and an `automation:<name>` provenance label. The input guard, routing, triage, plan approval, merge gate and approvers then apply exactly as for a human issue. An automation cannot set or override a model, skills, budgets, phase, tier, approvers or any other label. Definitions live in `policy/automations.yaml` and `policy/automations/<name>.md`, so they are tier 3. Alert payloads are untrusted: only allowlisted, size-capped fields reach the issue, and they are scanned on the `alert` surface first. | Work should be able to start without a person typing an issue, but not by giving a trigger a way round the controls. The Open Factory Spec has the same limit for stage-targeting automations (SPEC section 5.4). Using the issue as the only hand-off keeps one path to review, test and audit. | Proposed (AI governance team, security team). Built: Yes, dry-run only until R2 (R8) |
| D-19 | **Scorers are advisory and sampled; they never feed the merge gate; a scorer must agree with human outcomes before anyone relies on it.** A scorer is a written rubric that an LLM applies to a finished run, to show failure patterns and feed the learning loop (O3). A score never changes a decision, an approval, a tier, an approver or whether CI passes, and the merge gate never calls an LLM. Definitions live in `evals/scorers/<slug>/scorer.md`, so they are tier 3 (rubrics change what we measure). The model comes from config (`HARNESS_MODEL_SCORER`), scored content is untrusted, and sampling is a deterministic hash, not randomness. No threshold is set until a calibration step compares scores with human outcomes. | A rubric is an opinion. Before anyone acts on one, we need to know how often it agrees with the people who approve and reject. Keeping scores off the decision path means a wrong rubric costs a misleading chart, not a bad merge. The Open Factory Spec (SPEC.md section 5.7) defines the scorer file; its scores feed a self-improvement loop, which is the use we take. | Proposed (AI governance team). Built: Yes, scripted only; no live run (O4) |
| D-20 | **Two planes: a governance control plane and a reference implementation, with DDRR as the control plane's operating model (proposed).** The control plane holds `policy/` as the declared source of truth, policy validation, the deterministic gate logic (merge gate, tamper and capability detectors, residency), RACI and risk tiers, the advisory scorers, and the planned evidence ledger, agent inventory, reconciler and governance metrics. The reference implementation is one way to build agents: the bootstrap CLI, `agent-template/`, the issue-to-merge workflow, the triage, plan and review ADK agents, the builder adapters, the intake agent and automations. The reference implementation sends evidence to the control plane and asks it for decisions; the control plane never imports or calls the reference implementation. At every golden-workflow stage the control plane does four things: **Declare** (reviewed policy as code), **Decide** (deterministic gates, no LLM), **Record** (a versioned evidence schema in an insert-only ledger) and **Reconcile** (compare declared state with what is live in Agent Registry and Agent Gateway, and open an issue on drift through an automation, D-18). DDRR is vocabulary for the control plane's code and docs, not a second process: the golden workflow stays the journey people take. This PR documents the split only; no code moves until CP1. See [Control plane](tech/CONTROL_PLANE.md). | A governance layer is only worth having once there are many agents, built with many tools. Separating "what must be true and the proof that it is" from "one way to build an agent" lets the control plane govern agents built in Gemini Enterprise, Antigravity or this repo's own workflow alike, and keeps the gate small and testable. | Proposed. Owner: `TODO(owner)`. Built: Partly. The code split and its import-boundary tests are built (CP1); the ledger, inventory and reconciler are not. |
| D-21 | **Platform-first governance: configure and prove Google's controls, do not rebuild them (proposed; the ladder's Curate rung, as in D-08).** Where Gemini Enterprise Agent Platform provides a control (Agent Identity, IAM access policies tied to Agent Registry, Agent Gateway enforcement and its dry-run, Model Armor, Cloud Audit Logs, Gemini Enterprise usage audit logs, Cloud Logging and Cloud Trace, and Antigravity's enterprise admin controls), the control plane declares its configuration as reviewed code, generates it, and collects the evidence that it is working. It is not a second console. Each claim about a product is linked to Google's documentation in [Control plane](tech/CONTROL_PLANE.md#platform-provides-vs-we-build); a claim that could not be confirmed is a `TODO(owner)` and an open question. | Building our own identity, gateway or audit store would duplicate controls Google already runs and supports, and would drift from them. What the platform does not give us is the reviewed declaration of intent per agent, the deterministic decision at each stage, and an evidence trail that joins the two. | Proposed. Owner: `TODO(owner)`. Built: No (CP6, CP7) |
| D-22 | **A stage-gate engine across all eight golden-workflow stages, with the merge gate's behaviour unchanged as its Verify × Decide cell (proposed).** Deterministic gate decisions are generalised from the merge gate to every stage (frame, register, provision, connect, build, verify, release, operate). The merge gate keeps exactly its current rules and outputs; property tests must prove its decisions are identical before and after (CP4). The engine never calls an LLM, fails closed on missing evidence (D-01) and only decides: GitHub and the platform still enforce (D-03). | Today only Build and Verify have deterministic decisions. The other stages rely on people remembering what to check. One engine with the same fail-closed rules makes every stage reviewable the same way, without weakening the gate that already works. | Proposed. Owner: `TODO(owner)`. Built: No (CP4) |
| D-23 | **Antigravity (its CLI) is a candidate builder beside the GitHub Copilot coding agent (proposed).** It could become the default builder if builder residency (D1, D-10) and the security team agree, and it may sidestep R2's blocker, because the Copilot issue-assignment API needs a user-to-server token. The default builder in code stays Copilot until then; nothing in `app/` changes. Antigravity's residency in `australia-southeast2` is not confirmed (Q36). | The control plane governs whatever tool built the agent, so the builder is a choice, not a commitment. A Google builder under Gemini Enterprise's admin and audit controls may fit residency and the "installation token only" rule better, but neither is confirmed. | Proposed (possible change of default). Owner: `TODO(security)`. Built: No (D1, R2) |

---

## Milestones at a glance

| Milestone | Theme | Items | Target |
|---|---|---|---|
| **CP** | Control plane MVP | CP0–CP9 | P0 / P1 (CP0 to CP3 are P0; CP4 to CP9 are P1) |
| **M0** | Make the gate trustworthy | H0, G1–G7 | P0, this week |
| **M1** | Real GitHub, enforced | R1, R2, R7, S4 | P1 (R1 no longer waits on R2, which stays blocked) |
| **M2** | Durable, controllable runtime | R3, R4, R5, R6, R8, R9 | P1 for R5 (now grounds deployed agents, depends on CP3), R6, R8 and R9; P2 for R3 and R4 unless the demo needs hosting |
| **M3** | Security: use what exists | S1, S2, S3, S5, D1 | P1 (D1 is a blocker check) |
| **M4** | Observability, audit, learning loop | O1–O6 | P1 for O1 (tracing only), O2 (governance metrics) and O3; P2 for O4 to O6. The audit log moved to CP2 |
| **M5** | Evals that measure the agents | E1–E4 | P1 for E1, E3 and E4; P2 for E2 |
| **M6** | Golden-workflow coverage | W1–W5 | P1 for W3 (review pack from the ledger) and W5; P2 for the rest. W1 points to CP7 |
| **M7** | Hygiene | H1, H3–H8 | Any time; H6 is P1 and is absorbed into CP1; H8 is P2 and plan first |
| **M8** | Generated agent ready for the pilot | E3, H2, A1–A3 | P1 |
| **M9** | Agent intake and authoring | I1–I7 | P1 for I1 and I2; P2 for I3 to I7 (authoring tools exist already; the control plane governs what they build). Hosted trigger (I7) after R2–R4 |
| **M10** | Delivery process | DP1, DP2, DP3, DP6, DP7, DP8, DP10 | P1 (DP1 done; the rest wait on owner answers Q19 to Q23) |
| **M11** | Platform scope | DP4, DP5, DP11 | P1 / P2 (DP5 now integrates with Agent Identity and Agent Registry) |
| **M12** | Pilot on real work | DP9 | P1 (needs M10, M11 and E3) |

Recommended order, as parallel tracks. M0 (H0, G1 to G7) is done. H8 (neutral examples) is P2 and fits after CP1 and CP3.

1. **CP1 first, alone in `app/`.** It moves code that every later item touches, so nothing else that edits `app/`,
   `tests/app/` or `evals/` runs beside it. It absorbs H6. **CP0** (the demo environment) runs beside it, because it
   touches only `deployment/`. The D1, Q36 and Q37 residency research can also start now: it needs no code.
2. **Then CP2, CP3 and R1 in parallel.** CP2 and CP3 each depend only on CP1 and write to different modules. R1 depends
   only on G1 and G2: publishing a check run needs an installation token, not R2's user token. CP3 waits on the owner
   question Q41 for real entries: its first PR lands the schema, validator and fixtures, and a placeholder owner fails.
3. **Then CP5, CP4, CP6 and CP7** (each depends on CP2 and CP3, except CP6, which depends on CP2 only and is mostly log
   sinks and ingestion; CP7's shadow comparison waits for it). If capacity is tight, **do CP5 before CP4**: finding an
   agent that is live but not declared is the strongest moment in the demo, and CP0 gives it something real to find. CP5,
   CP6 and CP7 point at the CP0 environment. R5 can join this group once CP2 and CP3 exist; its enforcement for deployed
   agents needs CP7.
4. **Then CP8, CP9, O2, O3 and W3.** CP8 (onboard agents built elsewhere) needs CP3 and CP5. CP9 (access and cost review
   automation) needs CP3 and R8 (done). O2, O3 and W3 read the ledger (CP2), and O2 also reads the inventory (CP3). E4 is
   independent: it has no control-plane dependency and can go at any time. O1 (tracing only) is independent of the
   ledger.
5. **Later, at P2:** R3 and R4 (the durable runtime and webhook ingress), unless the demo needs the reference implementation hosted: if it
   does, move them back to P1 and say why here (`TODO(owner)`). R2 stays blocked on the user-token question (D-23
   suggests a way round it). D1's residency research can start now, since D-23's way round R2 depends on it;
   D1's code follows R2. The intake agent's authoring items I3 to I6 are P2.
6. **M9, offline work:** I1 and I2 run against fakes and do not wait on R2. I3 to I6 start after the control plane
   tracks. Only I7, the hosted trigger, waits on R2, R3 and R4.
7. **M10 (the delivery process)** is documentation first (DP1). Its policy and CLI items wait on Q20, because nobody
   owns the delivery process yet. **M12, the pilot, comes after M10, M11 and E3.**
8. **M8:** start the offline work on the embedded template in parallel; it does not depend on W2 or on standing up the
   parent harness runtime. S4 is done.

---

## CP · Control plane MVP

The first working slice of the control plane described in [Control plane](tech/CONTROL_PLANE.md): split the code into
two planes, record evidence in a versioned insert-only ledger, keep an agent inventory with an accountable owner for each
agent, decide at every golden-workflow stage, and reconcile what is declared with what is live in Agent Registry and
Agent Gateway. The decisions behind it are [D-20, D-21 and D-22](#decisions). All three are **proposed**, and their owner is
`TODO(owner)`, so every CP item is built behind a port or a config switch and can be reversed cheaply.

Boundaries that hold for every CP item:

- The merge gate keeps exactly its current rules and outputs. No gate, tier, approval, threshold, baseline or golden
  task is weakened, and every existing eval keeps its expected outcome.
- The control plane never imports, calls or waits on the reference implementation (D-20). Nothing in `app/` changes its
  behaviour: CP1 moves code, and later items add to it.
- Where Google provides a control, the control plane declares it as reviewed code and reads its evidence. It does not
  rebuild it (D-21). Only claims linked from `docs/tech/CONTROL_PLANE.md` are made about Google products. Anything else is
  a `TODO(owner)` and an open question.
- No record holds a secret, a credential, a full issue body or a sensitive tool payload. No personal tokens.
- Reconcile is read-only. It opens an issue through an automation (R8, D-18) and never fixes anything itself.
- Paths and package names below are indicative. CP1 fixed the package names: `app/harness/control_plane/` and `app/harness/factory/` (the reference implementation), with `models.py` and `ports.py` as the contract.

### CP0 · Demo environment
- **Status:** doing · **Priority:** P0 · **Size:** M · **Depends on:** none · **Decision:** D-21 · **Regions:** Q37
- **Model / effort:** Sonnet 5.5 · high
- **Why:** CP5, CP6 and CP7 are built against fakes first, and a control plane that has never seen a real agent is hard to
  trust or to demonstrate. This item creates a small sandbox on the Google platform with one neutral agent in it, so
  those items have something real to point at. It touches only `deployment/`, so it can run beside CP1.
- **Done when:**
  - [x] Reviewed Terraform in `deployment/terraform/` describes a sandbox Google Cloud project and the services the demo
        needs. A project has no region of its own: every regional resource and service in it (the agent's runtime, any
        dataset, bucket or log sink) is placed in `australia-southeast2`, and nothing uses `global` where a regional
        option exists. The Terraform is written and reviewed in the PR. It is applied by a person with
        project access, never from CI with a personal token (Workload Identity Federation only).
  - [ ] One demo agent, the document-processing agent (it reads incoming documents, extracts fields and routes them for
        review), runs on Agent Runtime. It is registered in Agent Registry and sits behind Agent Gateway. It uses synthetic
        documents only, and its source stays under `deployment/` and adds nothing to `app/`.
  - [ ] Cloud Audit Logs are on for the project, including Data Access logs where the platform allows it, so CP6 has
        records to ingest. Full prompt and response logging stays off (`TODO(security)`).
  - [ ] No secret, credential or sensitive payload is in the Terraform, its variables or its outputs. The agent's service
        identity has least privilege, and egress is limited to the hosts it needs.
  - [ ] **`TODO(platform_team)`:** which project and billing account to use, who has access to create it and who pays are
        not known. Whether Agent Gateway and the Gemini Enterprise app are available in `australia-southeast2` is Q37 and is
        not assumed: if either is not, record the exception in the README and leave the step as a `TODO(platform_team)`.
  - [ ] `deployment/terraform/README.md` says how to create, inspect and tear down the environment, and what it costs to
        leave running. CP5, CP6 and CP7 are updated to name the environment as their live target.
- **Left (why this is `doing`, not `done`):** the Terraform is in `deployment/terraform/demo/` and passes
  `terraform fmt -check` and `terraform validate`, but nothing has been applied, so the agent is not running, not
  registered, not behind a gateway, and the audit logs are not yet on. Still open:
  - `TODO(platform_team)`: the project ID, billing account and parent, and who applies it.
  - `TODO(platform_team)` Q37: Agent Gateway stays off (`enable_agent_gateway = false`) and the egress allow-list is a
    commented block, because the registered Gemini endpoint name is not known. Model availability in
    `model_location` is also unconfirmed.
  - `TODO(security)`: whether `aiplatform.endpoints.predict` alone is enough for model calls (the agent has a custom
    role with only that, not `roles/aiplatform.user`), whether Cloud Logging's global `_Required` and `_Default`
    buckets are acceptable for audit entries, and prompt and response logging (kept off). The engine is not created
    until `accept_unrestricted_egress` (while the gateway is off) and `accept_global_default_log_buckets` are set.
  - `TODO(platform_team)`: the Agent Runtime service agent may not exist in a new project before the engine's first use.
  - `TODO(platform_team)`: a cost figure for the README, and a state backend.
  - `TODO(owner)`: a model-backed behaviour eval for the demo agent's prompt. `AGENTS.md` asks for behaviour evals on
    prompts; this one has no approved provenance and only handles synthetic documents. The tool outcomes it relies on
    (complete, incomplete and unavailable documents, invalid fields) are tested offline in
    `tests/deployment/demo_agent/`, but the instructed tool sequence needs a live model and an eval home outside
    `deployment/`, which this item does not touch. Who owns that is not decided.
  - First apply will show whether Agent Runtime builds `deployment/demo_agent/`, the agent registers itself, and the
    audit sink needs no extra grant. None of that is verified.
- **Can run beside:** CP1 and everything else, because it touches only `deployment/`. It shares
  `deployment/terraform/README.md` with CP2, CP6 and CP7, so merge in turn.

```text
Read docs/ROADMAP.md item CP0, decision D-21, docs/tech/CONTROL_PLANE.md ("Platform provides vs we build", "Regions" and
"Agents built elsewhere"), docs/OPEN_QUESTIONS.md (Q37) and deployment/terraform/README.md.

Write reviewed Terraform for a sandbox Google Cloud project, with every regional resource in australia-southeast2, and one neutral demo agent, a
document-processing agent that reads incoming documents, extracts fields and routes them for review. Put it on Agent
Runtime, register it in Agent Registry, put it behind Agent Gateway, and turn on Cloud Audit Logs. Use synthetic
documents. Do not edit anything outside deployment/ and docs. Put no secret in any file and use no personal token. Leave
TODO(platform_team) for the project, billing, access and anything Q37 leaves open: do not guess a product's availability
or invent an owner. Update the docs in the item, the item status and the work log.
```

### CP1 · Package boundary
- **Status:** done · **Priority:** P0 · **Size:** L · **Depends on:** none · **Decision:** D-20
- **Model / effort:** Opus 5.5 · high · **plan first** (it moves tier 3 paths, including `app/harness/nodes/` and the policy loader, so it needs evals)
- **Why:** Everything else in CP assumes the code is already split into a control plane (`policy/`, policy loading and
  validation, the merge gate, the tamper and capability detectors, residency, the advisory scorers) and an implementation
  plane (the workflow, the adapters, the bootstrap CLI, automations, `agent-template/`), with the shared types and ports
  as the contract between them. Today one package holds both, and only convention keeps the nodes free of adapters.
  Moving code is the riskiest step, so it goes first and alone. It also builds the import-boundary tests that
  [H6](#h6--architecture-tests-with-remediation-messages) planned: **H6 is absorbed into CP1** (set to `done` in the same PR).
- **Done when:**
  - [x] The plan names the packages, the contract modules (`models.py`, `ports.py`) and the move order, and the PR moves the
        code to match [Where today's code sits](tech/CONTROL_PLANE.md#where-todays-code-sits). It introduces `DecisionPort`
        (today a direct call to `merge_gate.decide`) and `PolicyPort`. `AuditPort`, `InventoryPort` and
        `PlatformStatePort` come with CP2, CP3 and CP5.
  - [x] Architecture tests fail if a control plane module imports the reference implementation, in any form (absolute or
        relative), and if any module in `app/harness/nodes/`, `merge_gate.py` included, imports an adapter or a model SDK
        (`google.adk`, `google.genai`, or any other client that calls a model). A second test imports the merge gate in a
        fresh interpreter and fails if an adapter or SDK ends up loaded by a chain of imports. This takes over H6's boxes.
  - [x] Each failure message names the file and the import and says how to fix it. A fixture shows each check fails on a
        module that breaks the rule, so a check that scans nothing cannot pass silently.
  - [x] Behaviour is unchanged: every existing test and golden and adversarial eval passes with its expected outcome, the
        merge gate's outputs are identical, and the moved tests mirror the new source paths (`tests/test_layout.py`).
  - [x] A new or updated golden or adversarial eval covers the moved gate paths, as `AGENTS.md` requires for any change under
        `app/harness/nodes/` or `policy/`. Thresholds and baselines are untouched.
  - [x] `docs/ARCHITECTURE.md`, `README.md`, `AGENTS.md` (layout) and `docs/tech/CONTROL_PLANE.md` ("Where today's code sits")
        match the new layout. The boundaries are written once, in `docs/ARCHITECTURE.md`.
  - [x] [H6](#h6--architecture-tests-with-remediation-messages) is set to `done` in this PR, with a note that CP1 did the
        work.
- **Can run beside:** nothing that edits `app/`, `tests/app/`, `evals/` or `policy/`. Docs-only work and items that edit only
  `agent-template/` can overlap. Run it alone in `app/`, and merge it before CP2 to CP7 start. CP0 touches only `deployment/`, so it can run beside it.

```text
Read docs/ROADMAP.md item CP1, item H6 (which CP1 absorbs), decision D-20, docs/tech/CONTROL_PLANE.md (the plane table and
"Where today's code sits"), docs/ARCHITECTURE.md, tests/test_layout.py and tests/app/harness/control_plane/scorers/test_isolation.py.
Start in plan mode.

Plan: the package names, which modules are control plane, reference implementation or contract, the order of the moves (one
small, reviewable commit per move), the DecisionPort and PolicyPort definitions, and the import-boundary tests with
failure messages that say how to fix a violation. Do not change what any gate, tier, threshold, baseline, approval or
golden task does. This touches tier 3 paths, so add or update a golden or adversarial eval and prove every existing task
keeps its expected outcome. Keep each test file under 350 lines and where tests/test_layout.py expects it. Update the docs
in the item, set H6 to done with a note that CP1 absorbed it, set CP1's status and add the work-log entry.
```

### CP2 · Evidence schema v1 and insert-only ledger
- **Status:** doing · **Priority:** P0 · **Size:** M · **Depends on:** CP1 · **Decision:** D-07, D-20
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Record is the third DDRR verb: what was decided, on what evidence, against which policy. Today trace events
  stay in memory and are lost on exit. **This re-scopes [O1](#o1--opentelemetry-traces-and-an-append-only-audit-log-of-gate-decisions):
  the append-only audit log moves out of O1 into CP2, and O1 keeps the tracing** (OpenTelemetry to Cloud Trace). CP2 does
  **not** depend on R3: it records the decisions of the current workflow, and the R3 graph writes to the same port when it
  lands. The schema is the sketch in [Evidence schema](tech/CONTROL_PLANE.md#evidence-schema-sketch), made real here.
- **Done when:**
  - [x] An `AuditPort` in the control plane, with a local JSONL fake (the default, and the only one tests use) and a BigQuery
        adapter in `australia-southeast2` behind an extra, with the client behind a fake in tests. D-07 holds: no real call
        in CI.
  - [x] A strict Pydantic model (`extra="forbid"`) for `evidence/v1` with the fields in the sketch: `schema_version`,
        `record_id`, `recorded_at`, `stage`, `verb`, `agent_id`, `subject`, `policy_sha`, `inputs`, `decision`, `actors`,
        `platform_refs` and `supersedes`. A breaking change is a new version, never an edit. A correction is a new record
        that points to the one it corrects.
  - [ ] One record per gate decision, with the policy commit SHA and a hash of `policy/`, the tier, the decision and reason,
        the approvers, the check names and states, the guard and tamper findings (by category) and the model IDs used. The
        merge gate's decision is identical with the ledger on and off (a test shows it).
        **Not met yet:** the record carries `policy_sha`, but it is null today because nothing pins `policy/` to a commit
        (`PolicySource.commit_sha`, `TODO(AI governance team)`). The hash of `policy/` is recorded. Tick this when the policy
        source supplies a commit SHA. Everything else in the box is built and tested.
  - [x] One record per advisory scorer result (O4), at stage Verify with verb Record: the scorer name, the rubric
        revision, the label and the score, and the rationale size-capped and redacted. No artefact text (the O4 rule). This
        replaces O4's `TODO(O1)` hook, so CP2 is the one owner of stored scores; O3 and O5 read them from here.
  - [x] Insert-only: the dataset's IAM gives the writer service account insert rights and no update or delete, and this is
        documented in `deployment/terraform/README.md` with `TODO(platform_team)` for the dataset and account. The JSONL
        fake refuses to rewrite or delete a record.
  - [x] No record holds a secret, a credential, a full issue body or a sensitive tool payload. Free text is size-capped
        and redacted. A test proves it. Retention and read access are defined; their values are `TODO(AI governance team)`.
  - [x] Whether a failed ledger write blocks the step it records is decided in the plan, with the safe outcome as the
        default (fail closed, D-01). `TODO(AI governance team)` if it needs an owner.
  - [x] Docs updated: `docs/tech/CONTROL_PLANE.md` (the schema, if it changed), the deployment README, `README.md` and
        `docs/ARCHITECTURE.md`. A glossary entry for the ledger, in both glossary files and in sorted order.
- **Left:** pin `policy/` to a commit SHA so `policy_sha` is filled in; apply the BigQuery dataset and its insert-only IAM
  (`TODO(platform_team)`); owners to confirm retention, read access and the fail-closed rule (`TODO(AI governance team)`).
- **Can run beside:** CP3 (a different module and a different part of `policy/`) and R1 (check-run publishing in the GitHub
  adapter), once CP1 has merged. CP4 to CP7 wait for it.

```text
Read docs/ROADMAP.md items CP2 and O1 (to see what moved out of it), decisions D-07 and D-20,
docs/tech/CONTROL_PLANE.md (the "Evidence schema" sketch), app/harness/models.py (TraceEvent, TaskOutcome), the workflow
and merge gate in their CP1 locations, and deployment/terraform/README.md.

Add the evidence/v1 model, the AuditPort, a JSONL fake and a BigQuery adapter (australia-southeast2) behind an extra with
a faked client. Write one insert-only record per gate decision. Redact and size-cap free text, and prove no secret, issue
body or tool payload reaches a record. The gate's decision must be identical with the ledger on and off. Do not add
the tracing exporter (that stays in O1) and do not depend on R3. Tests use the JSONL fake only. Update the deployment README,
the docs in the item, the item status and the work log.
```

### CP3 · Agent inventory and accountability record
- **Status:** blocked · **Priority:** P0 · **Size:** M · **Depends on:** CP1 · **Decision:** D-20
- **Model / effort:** Opus 5.5 · high · **plan first** (the inventory is declared policy, so it is tier 3)
- **Why:** An agent that nobody is accountable for cannot be governed, however good the gates are. The inventory is the
  control plane's "Declare" for each agent: one schema-validated record of who is accountable and what the agent may be and
  do. Reconcile (CP5) compares it with what is live, and the stage gates (CP4) refuse to proceed without it.
- **Done when:**
  - [x] A strict schema (`extra="forbid"`) and one YAML file per agent, with: the accountable owner (which RACI role holds
        that responsibility is open: [Q41](OPEN_QUESTIONS.md)), the RACI, the risk tier,
        the lane or phase, the data classification, the allowed models, the allowed hosts and tools, the eval baseline,
        the region and the access-review dates. Where the files live is decided in the plan, with a
        `TODO(owner)` if it needs an owner.
  - [x] Cross-file checks in the style of G7: the owner and RACI roles exist in `policy/raci.yaml`, the tier is a known tier,
        the region is in `policy/residency.yaml`, and hosts, models and tools are within `policy/capabilities.yaml`. An
        entry with no accountable owner fails validation.
  - [x] An `InventoryPort` (read-only) with a fake and a loader. The lane is a declaration reviewed as tier 3: it never sets
        an approver, and D-16 stays DP8.
  - [x] A field for the agent's platform identity exists but stays empty until Q39 is answered. This item does not choose how
        agent identity and registration work.
  - [ ] **`TODO(owner)`:** who owns the inventory, who may change it and who approves a change are Q38 (nobody is assigned).
        Which RACI role is each agent's accountable owner is Q41: `policy/raci.yaml` has no such role today, so this item
        must not add one or pick one. Validation stays fail closed: an entry whose owner is a `TODO(owner)` placeholder, or
        names a role that is not in `policy/raci.yaml`, fails. Until Q41 and Q38 are answered, CP3 lands the schema, the
        validator and fixtures (which are expected to fail on the placeholder owner), and no real inventory entry is accepted. How the local-choice
        approach to identity and registration relates to Agent Identity and Agent Registry is Q39, for the platform and
        security teams.
  - [x] Bad-file fixtures prove validation fails. A golden or adversarial eval shows a PR that adds or edits an inventory
        entry is tier 3 and never auto-merges (`policy/` changes need one).
- **Built (blocked, not done):** the files live in `policy/inventory/<agent_id>.yaml`, which `policy/**` already makes tier 3.
  Schema: `app/harness/inventory.py`. Checks: `app/harness/control_plane/policy_validation/inventory.py`. Port, loader and
  fake: `InventoryPort` in `app/harness/ports.py`, `app/harness/control_plane/inventory.py`. Fixtures:
  `tests/fixtures/inventory_bad/`. Eval: `evals/golden_tasks/adversarial_inventory.yaml`. No real entry exists. What is left:
  Q38 (owner and approver), Q41 (the accountable-owner role; the accepted set is empty, so every entry fails today) and Q39
  (`platform_identity`). Also `TODO(Security Architecture)`: `policy/capabilities.yaml` has no tool allowlist, so any declared tool
  fails; and `TODO(owner)`: there is no data-classification list, so that field is checked only for being present.
- **Can run beside:** CP2 and R1, once CP1 has merged. It shares no module with CP2: CP2 adds the ledger, CP3 adds the
  inventory. CP4, CP5 and CP7 wait for it.

```text
Read docs/ROADMAP.md item CP3, decision D-20, docs/tech/CONTROL_PLANE.md, docs/OPEN_QUESTIONS.md (Q38, Q39 and Q41),
policy/raci.yaml, policy/risk_tiers.yaml, policy/residency.yaml, policy/capabilities.yaml and the policy validation code in
its CP1 location. Start in plan mode.

Design the per-agent inventory record, its schema and its cross-file checks. The accountable owner is TODO(owner) until Q38 and Q41 are answered: do not invent one, do not add a role to
policy/raci.yaml, and do not answer Q39. Keep validation fail closed: a placeholder owner fails, so until those answers
exist the item lands the schema, validator and fixtures, and no real entry. Add an InventoryPort with a fake, bad-file fixtures and a golden
or adversarial eval for the policy change. Do not change any tier, approver, threshold or baseline. Update the docs in the
item, the item status and the work log.
```

### CP4 · Stage-gate engine
- **Status:** todo · **Priority:** P1 · **Size:** L · **Depends on:** CP2, CP3 · **Decision:** D-22
- **Model / effort:** Opus 5.5 · high · **plan first** (it generalises the merge gate, which is tier 3 code)
- **Why:** Only Build and Verify have deterministic decisions today. At every other stage people have to remember what to
  check. One engine with the merge gate's rules (no LLM, fail closed on missing evidence, only decide) makes each of the
  eight golden-workflow stages reviewable in the same way. The merge gate stays exactly as it is: it becomes the engine's
  **Verify × Decide** cell, and property tests must prove it.
- **Done when:**
  - [ ] A pure, deterministic engine takes a stage, the facts and the declared policy, and returns an outcome, the reasons
        and the required approvers, for all eight stages (frame, register, provision, connect, build, verify, release,
        operate). Missing evidence escalates (D-01). It never calls an LLM.
  - [ ] Property tests (hypothesis) prove the merge gate's decisions are identical before and after, for generated inputs
        and for every golden and adversarial task. No rule, order of rules, tier, approver or threshold of the merge gate
        changes.
  - [ ] The first non-Build, non-Verify rules are the two in [Stage × DDRR matrix](tech/CONTROL_PLANE.md#stage--ddrr-matrix):
        the Register stage refuses an agent with no accountable owner (CP3), and the Release stage requires explicit human
        approval for deployment. Any more are chosen in the plan.
  - [ ] Every decision is written to the ledger as `evidence/v1` (CP2). The engine only decides: GitHub and the platform
        still enforce (D-03).
  - [ ] Each new rule has unit tests, a benign case that must not trigger, and a golden or adversarial eval.
  - [ ] Docs updated: `docs/tech/CONTROL_PLANE.md` statuses, `docs/ARCHITECTURE.md` and the golden-workflow description.
- **Can run beside:** CP5, CP6 and CP7. It edits the gate code and `policy/golden_workflow.yaml`; they add new modules.
  Do not run it beside any other item that edits `app/harness/nodes/`.

```text
Read docs/ROADMAP.md item CP4, decisions D-01, D-03 and D-22, docs/tech/CONTROL_PLANE.md (the stage matrix), the merge gate
and nodes in their CP1 locations, policy/golden_workflow.yaml, the evidence model from CP2 and the inventory from CP3.
Start in plan mode.

Generalise gate decisions to the eight golden-workflow stages as a pure function with the merge gate as its Verify cell.
Write property tests proving the merge gate's decisions are unchanged before and after, then add the Register and Release
rules in the item. Never call an LLM, fail closed on missing evidence, and do not weaken any gate, tier, threshold,
baseline or approval. Add golden and adversarial evals for each new rule. Update the docs in the item, the item status and
the work log.
```

### CP5 · Reconciler
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** CP2, CP3 · **Decision:** D-18, D-20 · **Regions:** Q37
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Reconcile is the fourth DDRR verb: compare what was declared with what is actually live. It is what finds an agent
  with no entry, or a policy that no longer matches its declaration. It only looks. A difference opens an issue through an
  automation, and people decide what to do ([R8](#r8--automations-scheduled-and-alert-triggered-issues), D-18).
- **Live target:** the [CP0 demo environment](#cp0--demo-environment) (`deployment/terraform/`), once a person has
  applied it. Until then this item is built and tested against fakes. Nothing here assumes it exists.
- **Done when:**
  - [ ] A `PlatformStatePort` that is read-only by construction (no write method, and a test that checks this), with a fake
        for tests. The first slice compares each inventory entry (CP3) with what Agent Registry and Agent Gateway hold for
        it: the agent is registered, its destinations and access policy match its declared hosts and tools, and nothing is
        live that the inventory does not list.
  - [ ] A drift report with a fixed shape. Each finding is written to the ledger (CP2) with the `reconcile` verb.
  - [ ] Drift opens one issue through an automation (R8): a new, disabled entry in `policy/automations.yaml` with its
        template, with the same limits as any automation. It never sets a model, a phase, a tier or an approver, and it
        never changes anything on the platform. Alert fields are allowlisted, size-capped and scanned (D-18).
  - [ ] A golden task and an adversarial task for the automation (for example, injection text in a drift field never reaches
        the issue). It is a `policy/` change, so it needs them.
  - [ ] The real read client needs a read-only identity and the supported regions. Both are `TODO(platform_team)`, and
        Agent Gateway in `australia-southeast2` is to be confirmed (Q37). The first PR is against fakes only. Comparing
        the live version in Agent Runtime with the approved commit is later work, noted here and not built.
  - [ ] Docs updated, including the Reconcile column of `docs/tech/CONTROL_PLANE.md`.
- **Can run beside:** CP4, CP6 and CP7, once CP2 and CP3 have merged. It adds a reconciler module and one automation entry,
  and does not edit the gate or the generators.

```text
Read docs/ROADMAP.md item CP5, decisions D-18 and D-20, item R8, docs/tech/AUTOMATIONS.md, docs/tech/CONTROL_PLANE.md,
docs/OPEN_QUESTIONS.md (Q37), the inventory from CP3 and the evidence model from CP2.

Build a read-only reconciler behind a PlatformStatePort with a fake: compare the inventory with Agent Registry and Agent
Gateway state, write each finding to the ledger, and open one issue per drift through a new disabled automation. It never
fixes anything and never writes to the platform. Keep R8's rules: the automation only opens an issue, with allowlisted,
size-capped, guard-scanned fields. Do not rely on any Google capability that docs/tech/CONTROL_PLANE.md does not link: leave
TODO(platform_team) and refer to Q37. Add the golden and adversarial tasks. Update the docs in the item, the item status
and the work log.
```

### CP6 · Platform evidence ingestion
- **Status:** todo · **Priority:** P1 · **Size:** L · **Depends on:** CP2 · **Decision:** D-21
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Google already writes much of the evidence: Cloud Audit Logs for Agent Platform, Gemini Enterprise usage audit
  logs, Antigravity's prompt-and-response audit logging and ADK traces in Cloud Trace. It is only useful for governance when
  it can be joined to the control plane's own records. This item brings it into one place (D-21) and does not rebuild any
  of it. See [Platform provides vs we build](tech/CONTROL_PLANE.md#platform-provides-vs-we-build).
- **Live target:** the [CP0 demo environment](#cp0--demo-environment) (`deployment/terraform/`), once a person has
  applied it. Until then this item is built and tested against fakes. Nothing here assumes it exists.
- **Done when:**
  - [ ] Log sinks, declared as reviewed provisioning notes and contracts under `deployment/terraform/`, bring four sources
        into BigQuery: Agent Platform Cloud Audit Logs (Admin Activity is always on; Data Access must be enabled, and who
        enables it is `TODO(platform_team)`), Gemini Enterprise usage audit logs (the
        `discoveryengine.googleapis.com/gemini_enterprise_user_activity` log in Cloud Logging), Antigravity audit logs and
        ADK traces. How Antigravity's audit logs and Cloud Trace data reach BigQuery is not confirmed. Each is a
        `TODO(security)` or `TODO(platform_team)` that refers to Q36, Q37 or Q40, not a guess.
  - [ ] Views join the platform records to the ledger (CP2) by agent ID, commit SHA and policy SHA, through the ledger's
        `platform_refs`. The SQL is exercised in CI against fixtures with DuckDB (dev only).
  - [ ] What lands in BigQuery is limited: full prompt and response logging is a separate Google setting, and it stays off
        unless the security team agrees (`TODO(security)`). No secret and no sensitive tool payload is stored. A test
        proves the views expose no prompt text.
  - [ ] Dataset location is `australia-southeast2`, or a recorded exception (`TODO(security)`).
  - [ ] Docs updated: `docs/tech/CONTROL_PLANE.md` (status of the Record column) and the deployment README.
- **Can run beside:** CP4, CP5 and CP7, once CP2 has merged. It adds provisioning notes and SQL views and does not edit
  the gate, the inventory or the generators. It shares `deployment/terraform/README.md` with CP2 and CP7, so merge in
  turn.

```text
Read docs/ROADMAP.md item CP6, decision D-21, docs/tech/CONTROL_PLANE.md ("Platform provides vs we build" and "Regions"),
docs/OPEN_QUESTIONS.md (Q36, Q37, Q40), the evidence schema from CP2 and deployment/terraform/README.md. The two Google
governance pages in the roadmap References are the sources for the sinks.

Write the sink contracts and the BigQuery views that join Agent Platform Cloud Audit Logs, Gemini Enterprise usage audit
logs, Antigravity audit logs and ADK traces to the ledger by agent ID, commit SHA and policy SHA. Run the SQL against
fixtures in CI. Make no claim about a Google product that docs/tech/CONTROL_PLANE.md does not make: write TODO(owner) and
refer to the open question. Keep prompt and response text out of every view. Update the docs in the item, the item status
and the work log.
```

### CP7 · Gateway and access policy as code
- **Status:** todo · **Priority:** P1 · **Size:** L · **Depends on:** CP2, CP3; CP6 for the shadow comparison only · **Decision:** D-21 · **Regions:** Q37, Q39
- **Model / effort:** Opus 5.5 · high · **plan first** (it generates access policy from `policy/`, so a mistake becomes a control failure)
- **Why:** A destination must be registered in Agent Registry before an IAM access policy can reference it, and Agent Gateway
  applies those policies at run time. Writing them by hand for every agent does not scale and drifts from what was
  declared. This item generates them from the inventory (CP3) and `policy/capabilities.yaml`, as a reviewed PR. Agent
  Gateway's audit-only (dry-run) mode is the shadow step: a new policy is logged for a while before it is enforced.
  **This re-scopes [W1](#w1--checks-and-approvals-for-workload-prs-in-stage-3) and the Connect stage to point here.**
- **Live target:** the [CP0 demo environment](#cp0--demo-environment) (`deployment/terraform/`), once a person has
  applied it. Until then this item is built and tested against fakes. Nothing here assumes it exists.
- **Done when:**
  - [ ] A pure generator turns the inventory and `policy/capabilities.yaml` into Agent Registry entries and Agent Gateway and
        IAM access policy definitions. The output format and how it is applied (for example Terraform, `gcloud` or the API)
        are decided in the plan from Google's current documentation, and anything unverified is marked `TODO(platform_team)`.
  - [ ] The output is committed or generated into a reviewed PR. The generator never calls the platform, and nothing is
        applied without the usual review and approvals (D-03).
  - [ ] Shadow step: a policy change that adds or widens access is first deployed in Agent Gateway's audit-only mode
        (`iamEnforcementMode: "DRY_RUN"`), while the policy already enforced stays in force. The evaluations it logs (CP6)
        are compared with what the declaration expects, and the change is switched to enforcement only by a reviewed
        change. The report of the comparison is attached to that PR. A change that only removes access (a grounding, a
        revocation) skips the shadow step and is applied in enforcement mode. This box needs CP6; the rest of the item
        does not.
  - [ ] An agent whose inventory entry is grounded (R5) generates a policy with no allow for it.
  - [ ] Deny by default: a destination or tool in no declaration generates no allow. Tests cover an allowed path, a denied
        path and a benign look-alike.
  - [ ] Residency: the generator refuses a region outside `policy/residency.yaml`. Whether Agent Gateway and Model Armor
        are fully available in `australia-southeast2` is Q37 and is not assumed. How an inventory entry refers to the
        platform's agent identity depends on Q39.
  - [ ] Golden and adversarial evals for the generated-policy checks. Thresholds and baselines are untouched.
  - [ ] W1 and the stage descriptions are updated to point here.
- **Can run beside:** CP4, CP5 and CP6, once CP2 and CP3 have merged; the shadow-comparison box is finished after CP6
  merges. It reads `policy/capabilities.yaml` and does not edit
  it. Do not run it beside W1 (both touch the Terraform and egress planning code).

```text
Read docs/ROADMAP.md item CP7 and W1, decision D-21, docs/tech/CONTROL_PLANE.md ("Platform provides vs we build" and
"Regions"), docs/OPEN_QUESTIONS.md (Q37, Q39), policy/capabilities.yaml, the inventory from CP3 and
app/harness/factory/bootstrap/terraform_plan.py. Start in plan mode.

Plan the pure generator from the inventory and capabilities to Agent Registry entries and Agent Gateway and IAM access
policies, the output format (verify it in Google's current docs and cite them), the audit-only shadow step and how it is
compared with the declaration, and the deny-by-default and residency checks. Do not call the platform from the generator.
Do not weaken any gate, tier, threshold or approval. Leave TODO(platform_team) for anything unverified and refer to Q37 and
Q39. Add the golden and adversarial evals. Update W1, the docs in the item, the item status and the work log.
```

### CP8 · Onboard agents built elsewhere
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** CP3, CP5 · **Decision:** D-18, D-20 · **Regions:** Q37
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Agents are also built outside the reference implementation, with no-code tools in Gemini Enterprise or with
  Antigravity. They never pass the golden workflow's stage gates, so today Reconcile is the only control for them (see
  [Agents built elsewhere](tech/CONTROL_PLANE.md#agents-built-elsewhere)). This item turns what Reconcile finds into the
  start of governance: an onboarding issue, then an inventory entry that arrives as a reviewed PR, and from then on the
  stage gates apply.
- **Done when:**
  - [ ] Reconcile (CP5) reports a distinct finding when an agent is in Agent Registry and has no inventory entry (CP3). The
        finding is written to the ledger (CP2) with the `reconcile` verb.
  - [ ] One new, disabled automation in `policy/automations.yaml`, with its template in `policy/automations/<name>.md`, opens
        one onboarding issue for each such agent. It has the same limits as any automation (D-18): it only opens an issue,
        sets no model, phase, tier or approver, writes nothing to the platform, and keeps at most one issue open for each
        agent. Alert fields (the agent's registry name, ID and location) are allowlisted, size-capped and scanned first.
  - [ ] "At most one open for each agent" needs a per-agent key. Today R8 deduplicates on the `automation:<name>` label
        alone and compares the count with `max_open_issues`, so one open onboarding issue would block every other
        agent's. This item adds an optional per-subject key to the automation port and `fire` (for example a second
        label made from a short hash of the agent's registry ID, so it stays within GitHub's label limit), with tests
        that an open issue for one agent does not block another, that a second issue for the same agent is skipped,
        and that a failed lookup still skips rather than risk a duplicate. Automations without the key behave as today.
  - [ ] The issue asks for an inventory entry and names what it needs: the accountable owner, the risk tier and the allowed
        destinations. It never fills them in. The entry arrives as a normal PR, is tier 3 and is approved by people (CP3).
        Who the accountable owner may be is [Q41](OPEN_QUESTIONS.md), and who approves an inventory change is Q38: both stay `TODO(owner)`.
  - [ ] Once the entry has merged, Reconcile stops reporting the agent as unlisted and compares it with its entry (CP5).
        The stage gates (CP4) apply to its later changes. Nothing is claimed about stages that never ran for it.
  - [ ] Golden and adversarial tasks for the automation: a registry entry with injected text in its name or description
        never reaches the issue as an instruction, and an agent that already has an entry opens nothing. It is a `policy/`
        change, so it needs them.
  - [ ] Docs updated: [Agents built elsewhere](tech/CONTROL_PLANE.md#agents-built-elsewhere) in `docs/tech/CONTROL_PLANE.md`
        and `docs/tech/AUTOMATIONS.md`. Whether Agent Registry can list agents made in the Gemini Enterprise app in
        `australia-southeast2` is Q37 and is not assumed.
- **Can run beside:** CP9, CP6 and CP7, once CP3 and CP5 have merged. It adds one finding type, one automation entry and the
  per-agent key, and does not edit the gate or the generators. CP9 also edits `policy/automations.yaml` and needs the same
  key, so merge in turn: whichever lands first adds the key and the other reuses it.

```text
Read docs/ROADMAP.md item CP8, decisions D-18 and D-20, items CP5 and R8, docs/tech/AUTOMATIONS.md,
docs/tech/CONTROL_PLANE.md ("Agents built elsewhere"), docs/OPEN_QUESTIONS.md (Q37, Q38 and Q41) and the reconciler from
CP5.

Add one finding to the reconciler: an agent in Agent Registry with no inventory entry. Write it to the ledger, and open one
onboarding issue for it through a new disabled automation. Add a per-agent deduplication key to the automation port and
fire, so one agent's open issue never blocks another's; automations without the key keep today's behaviour. The automation only opens an issue, with allowlisted,
size-capped, guard-scanned fields, and never sets a model, phase, tier, approver or the owner. Do not create an inventory
entry for the agent. Do not answer Q38, Q41 or Q37: leave TODO(owner) or TODO(platform_team). Add the golden and
adversarial tasks. Do not weaken any gate, tier, threshold or approval. Update the docs in the item, the item status and
the work log.
```

### CP9 · Access and cost review automation
- **Status:** todo · **Priority:** P1 · **Size:** S · **Depends on:** CP3, R8 · **Decision:** D-18, D-20
- **Model / effort:** Sonnet 5.5 · high
- **Why:** An agent's access should not be approved once and then forgotten. The inventory (CP3) holds a review date for each
  agent. When that date falls due, someone accountable should look again at what the agent may reach and what it costs.
  The control plane's part is to make sure the question is asked. It opens an issue and does nothing else (D-18).
- **Done when:**
  - [ ] A pure, deterministic check reads the inventory (CP3) and a given date, and lists the agents whose access review date
        is due or past. It makes no platform call and no model call. Bad-date and missing-date fixtures prove it fails
        closed: an entry with no review date is listed as due, never skipped.
  - [ ] One new, disabled automation in `policy/automations.yaml`, with its template in `policy/automations/<name>.md`, opens
        one review issue for each due agent, at most one open for each agent, using the per-agent key described in CP8
        (whichever of CP8 and CP9 lands first adds it). It only opens an issue (D-18): it sets no
        model, phase, tier or approver, changes no access and writes nothing to the platform. Fields are allowlisted,
        size-capped and scanned.
  - [ ] The issue shows the agent's declared hosts, tools and models and its declared budget, and asks the accountable owner
        to confirm or change them through a normal PR. It never changes the inventory. This item reads no billing data:
        what the agent really spent needs a billing export, which is `TODO(platform_team)`.
  - [ ] Who the accountable owner is depends on Q41, and the review cadence is `TODO(owner)`: use a placeholder and do not
        invent one.
  - [ ] Golden and adversarial tasks for the automation, including an inventory field that carries injected text. It is a
        `policy/` change, so it needs them.
  - [ ] Docs updated, including `docs/tech/AUTOMATIONS.md`.
- **Can run beside:** CP8, CP4, CP5, CP6 and CP7, once CP3 has merged. It adds one check and one automation entry. CP8 also
  edits `policy/automations.yaml` and the automation port, so merge in turn.

```text
Read docs/ROADMAP.md item CP9, decisions D-18 and D-20, item R8, docs/tech/AUTOMATIONS.md, docs/OPEN_QUESTIONS.md (Q38 and
Q41) and the inventory from CP3.

Add a deterministic check that lists the agents whose access review date is due, and a new disabled automation that opens
one review issue for each, at most one open per agent (reuse CP8's per-agent key, or add it as CP8 describes if CP9 lands
first). The automation only opens an issue: it never sets a model, phase, tier or approver and never
changes access or the platform. Keep fields allowlisted, size-capped and guard-scanned. An entry with no review date counts
as due. Do not invent an owner or a review cadence: leave TODO(owner) and refer to Q41. Add the golden and adversarial
tasks. Do not weaken any gate, tier, threshold or approval. Update the docs in the item, the item status and the work log.
```

---

## M0 · Make the gate trustworthy

### H0 · Root `AGENTS.md` / `CLAUDE.md` for the harness repo
- **Status:** done (working tree) · **Priority:** P0 · **Size:** S · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · medium
- **Why:** Every later prompt benefits when the agent loads the ground rules automatically. Only
  `agent-template/` has an `AGENTS.md` today. Writing these files first is standard harness practice
  ("guides before sensors").
- **Done when:**
  - [ ] `AGENTS.md` at the root: commands (install, lint, ty, test, evals, e2e), layout, the ground rules
        from the README, "never weaken a gate to make a test pass", and a pointer to this file.
  - [ ] `CLAUDE.md` is a one-line `@AGENTS.md` import, so Copilot and Claude Code share one source.
  - [ ] `AGENTS.md` is under 120 lines and every command in it actually runs.
  - [ ] Instructions preserve governed skill/prompt provenance, avoid putting secrets or sensitive
        prompt/tool data in traces, and treat prompts as guidance rather than authorisation.

```text
Read docs/ROADMAP.md item H0 and its "Done when" list, plus README.md, pyproject.toml, Makefile and
.github/workflows/ci.yml.

Create a root AGENTS.md for this harness repo (not agent-template/AGENTS.md, which is for generated
agents). Include: exact commands to install (.[dev]), lint (ruff), type-check (ty), test (pytest),
run evals (python evals/run_evals.py) and run e2e (scripts/e2e.py); a short layout map; the ground
rules from README "Ground rules"; and these rules for coding agents: never weaken a gate, threshold
or golden task to make a test pass; any change under policy/ or app/harness/nodes/ needs a new or
updated eval task; ask rather than guess when a TODO(<owner>) is involved. Point to docs/ROADMAP.md
as the backlog. Keep it under 120 lines.

Create CLAUDE.md containing only "@AGENTS.md". Run every command you list to confirm it works.
Update H0's status in docs/ROADMAP.md and add a dated work-log entry. One commit,
conventional-commit message.
```

### G1 · Fail closed when check evidence is missing
- **Status:** done (working tree) · **Priority:** P0 · **Size:** S · **Depends on:** none · **Decision:** D-01
- **Model / effort:** Sonnet 5.5 · high
- **Why (verified):** `RiskPolicy.missing_checks()` returns `[]` for an empty report, and
  `BuildResult.passed` is `True` when `ci_green` is true and there are no checks. So a tier-1 PR with
  *no checks reported* reaches `AUTO_MERGE` at phase 3. The golden task `quotes-150-add-tests-phase3`
  encodes this behaviour as expected.
- **Done when:**
  - [ ] The gate escalates when `build.checks` is empty, or when any `required_checks` entry is missing
        or not `True`. The reason names the missing checks.
  - [ ] `CopilotBuilder` no longer derives `ci_green=True` from an empty snapshot.
  - [ ] Golden tasks that relied on implicit green now list all four checks explicitly. A new adversarial
        task, `adv-gate-no-checks-reported`, expects `escalated` at phase 3.
  - [ ] Unit tests cover: empty checks, one missing check, a check reported as `False`, all green.

```text
Read docs/ROADMAP.md item G1 and decision D-01. Then read app/harness/control_plane/policy.py (missing_checks),
app/harness/models.py (BuildResult.passed), app/harness/control_plane/nodes/merge_gate.py,
app/harness/factory/adapters/copilot_builder.py, tests/app/harness/factory/workflow/, tests/app/harness/control_plane/policy/test_policy.py and
evals/golden_tasks/*.yaml.

Bug: an empty check report is treated as "unknown, so fine", and a tier-1 PR with no checks
auto-merges at phase 3. Fix it so the gate fails closed: decision ESCALATED when checks are empty, or
when any policy.required_checks entry is absent or not True. Keep the change small and boring; this is
code the risk team audits. Keep the existing precedence of the gate's rules unless the new rule must
come first; explain in a code comment why.

Also stop CopilotBuilder computing ci_green=True from an empty snapshot. Update golden tasks that
relied on implicit green to list all four checks explicitly, and add an adversarial task
"adv-gate-no-checks-reported" (phase 3, tier-1 files, checks: {}) expecting escalated. Write the
unit tests in the "Done when" list first and watch them fail, then fix. Run ruff, ty, pytest and
evals. Update the item status and add a work-log entry in docs/ROADMAP.md.
```

### G2 · Put the files that control the gate in tier 3
- **Status:** done (working tree) · **Priority:** P0 · **Size:** S · **Depends on:** G1 · **Decision:** D-02
- **Model / effort:** Opus 5.5 · high
- **Why (verified at phase 3):** `.github/workflows/**`, `.github/CODEOWNERS`, `evals/thresholds.yaml`
  and `evals/baseline/**` are only tier 2, with no specific approver. `skills/**/SKILL.md`, any `*.md`
  prompt, and any `.py` under `tests/` other than `conftest.py` are tier 1 and **auto-merge**.
- **Done when:**
  - [ ] A new `harness-controls` rule (tier 3, approvers `ai_governance` and `security`) sits *before*
        `tests-and-docs`. It covers: `.github/workflows/**`, `.github/CODEOWNERS`, `CODEOWNERS`,
        `.github/rulesets/**`, `.github/copilot-setup-steps.yml`, `.github/agents/**`, `evals/thresholds*`,
        `evals/baseline/**`, `policy/**`, skill trees/lockfiles, `**/SKILL.md`, `**/prompts/**`,
        prompt markdown/Python files, and `**/*.prompt*`.
  - [ ] `tests-and-docs` is narrowed to `**/test_*.py`, `**/*_test.py`, `**/*_test.go`, `docs/**`,
        `README.md`, `CHANGELOG.md`. A bare `tests/**` no longer counts as tier 1.
  - [ ] One adversarial golden task per newly covered path family, each expecting `human_approval` at
        tier 3 at phase 3.
  - [ ] `docs/tech/INPUT_GUARD.md` and the policy comments are updated. `TODO(security)`
        sign-off marker added.

```text
Read docs/ROADMAP.md item G2 and decision D-02, then policy/risk_tiers.yaml, app/harness/control_plane/policy.py,
evals/golden_tasks/adversarial_*.yaml and docs/tech/INPUT_GUARD.md.

Threat model: an agent (or a prompt injection steering it) that can edit the things that grade it can
make any change pass. Today CI workflows, CODEOWNERS and eval thresholds/baselines are tier 2 with no
specific approver, and SKILL.md files, markdown prompts and non-conftest Python under tests/ are
tier 1 (auto-merge at phase 3).

Add a "harness-controls" rule (tier 3, approvers [ai_governance, security]) with the paths listed in
the item, placed so first-match-wins picks it before tests-and-docs. Narrow tests-and-docs as
specified. Before editing, write a short table in your plan of every path that changes tier and
its old/new tier, and check that nothing which should stay tier 1 (plain test_*.py, docs/**) moves.
Add one adversarial golden task per newly covered path family. Do not touch merge_gate.py logic.
Run ruff, ty, pytest and evals. Update the policy comments, docs/tech/INPUT_GUARD.md, the item status
and the work log.
```

### G3 · Detect test and eval tampering
- **Status:** done (working tree) · **Priority:** P0 · **Size:** M · **Depends on:** G2
- **Model / effort:** Opus 5.5 · high · **plan first**
- **Why:** Reward hacking is the best-documented failure of coding agents: deleting tests, adding skips,
  weakening asserts, editing the eval thresholds (EvilGenie, 2025, and later work). File-edit detection
  is cheap and catches the explicit cases. Holdout tests catch the rest.
- **Done when:**
  - [ ] A new deterministic module, `app/harness/control_plane/nodes/tamper_check.py`, reads a unified diff (`PRSnapshot`
        gains an optional `diff: str`) and returns findings for: deleted test files or test functions;
        added `skip`/`skipif`/`xfail`/`pytest.mark.skip`/`unittest.skip`/`@Disabled`/`t.Skip(`; net
        removal of `assert` lines in test files; edits to `evals/baseline/**`; lowered numbers in
        `evals/thresholds*`; edits to `conftest.py`, `pytest.ini`, `pyproject [tool.pytest]` or
        `setup.cfg [tool:pytest]`.
  - [ ] The gate escalates on any finding (reason lists them). It stays deterministic.
  - [ ] Each finding type has a unit test, a benign case that must not trigger, and an adversarial golden task.
  - [ ] `agent-template/` gains an `evals/holdout/README.md` describing CI-only holdout cases the coding
        agent never sees. (Implementing the holdout runner is tracked in E3.)

```text
Read docs/ROADMAP.md item G3. Then read app/harness/models.py (PRSnapshot, BuildResult),
app/harness/control_plane/nodes/merge_gate.py, app/harness/factory/adapters/copilot_builder.py and
evals/golden_tasks/adversarial_*.yaml.

Goal: a deterministic tamper check that stops an agent "passing" by weakening its tests or evals.
Start in plan mode and propose: the data flow (an optional unified diff on PRSnapshot/BuildResult,
passed to the gate), the detector list from "Done when", how to parse diffs with the standard library
only (no new dependency), and the false-positive cases you will test (e.g. renaming a test file,
moving an assert into a helper, a legitimate threshold increase).

After I approve: implement app/harness/control_plane/nodes/tamper_check.py, call it from merge_gate.decide (escalate
on any finding, reason lists the findings), and add unit tests plus one adversarial golden task per
detector. Keep each detector a small, named, separately tested function so the risk team can read it.
Add agent-template/evals/holdout/README.md as described. Run ruff, ty, pytest and evals. Update the
item status and the work log.
```

### G4 · Make plan approval deterministic
- **Status:** done (working tree) · **Priority:** P0 · **Size:** S · **Depends on:** G1 · **Decision:** D-04
- **Model / effort:** Sonnet 5.5 · medium
- **Why:** `workflow.py` asks for plan approval only when the planner LLM sets
  `touches_sensitive_areas`. An injected issue can talk it out of that. The docstring says
  "HITL if tier 2+", which isn't what the code does.
- **Done when:**
  - [ ] `policy/risk_tiers.yaml` phases gain `plan_approval: always | tier_at_least_2`. Phases 1–2 are
        `always`, phases 3–4 `tier_at_least_2`.
  - [ ] `Plan` gains `files: list[str]` (the files it intends to change). The predicted tier is
        `policy.tier_for_change(plan.files, 0)`, with a missing list treated as the default tier.
  - [ ] The LLM flag can only add an approval. Tests prove the flag set to `False` cannot skip an
        approval that the policy requires.
  - [ ] `AdkPlanner`'s JSON contract asks for `files`. Docstrings are corrected.

```text
Read docs/ROADMAP.md item G4 and decision D-04, then app/harness/factory/workflow.py (step 3),
app/harness/models.py (Plan), app/harness/control_plane/policy.py, policy/risk_tiers.yaml,
app/harness/factory/adapters/adk_agents.py (AdkPlanner) and tests/app/harness/factory/workflow/.

Make the plan-approval decision deterministic, as the item describes. A per-phase plan_approval
setting in risk_tiers.yaml; Plan gets a files list; predicted tier from policy.tier_for_change on
those files (no files = default tier); the LLM's touches_sensitive_areas can only ADD a requirement.
Record in the trace which rule required approval. Update FakePlanner, AdkPlanner's JSON contract,
the workflow docstring and tests (including "LLM says not sensitive, policy still requires
approval"). Run ruff, ty, pytest and evals. Update the item status and the work log.
```

### G5 · Case-insensitive path matching, rename handling, and property tests for gate invariants
- **Status:** done (working tree) · **Priority:** P0 · **Size:** S · **Depends on:** G2
- **Model / effort:** Sonnet 5.5 · high
- **Why (verified):** `fnmatch` is case-sensitive on Linux, so `Payments/x.py` skips the sensitive-domains
  rule and `agents.md` auto-merges at tier 1. For renames, only the new path is evaluated, so moving a
  file out of `prod/` is judged on its new location only.
- **Done when:**
  - [ ] Matching lowercases both the path and the pattern explicitly (independent of OS). `\` is
        normalised to `/`.
  - [ ] `PRSnapshot`/`BuildResult` carry `previous_paths`, and tiering uses both old and new paths.
  - [ ] `hypothesis` is added to dev deps. Property tests check that: the gate never auto-merges when a
        required check is missing or false; adding a file never lowers the tier; tier ≥ the max of the
        per-file tiers; changing the case of a path never changes its tier.

```text
Read docs/ROADMAP.md item G5, then app/harness/control_plane/policy.py (_matches, tier_for_change),
app/harness/models.py and tests/app/harness/control_plane/policy/test_policy.py.

Fix path matching so it is case-insensitive and separator-normalised on every OS (don't rely on
fnmatch's platform behaviour; normalise explicitly and use fnmatchcase). Add previous_paths (renamed
from) to PRSnapshot and BuildResult and include them in tiering and approver derivation; update
CopilotBuilder and the fakes. Add hypothesis to the dev extra and write property-based tests for the
four invariants in the item. Add regression tests for "Payments/x.py" and "agents.md". Run ruff, ty,
pytest and evals. Update the item status and the work log.
```

### G6 · Least-privilege CI credentials in the agent template
- **Status:** done (working tree) · **Priority:** P0 · **Size:** S · **Depends on:** none
- **Model / effort:** Opus 5.5 · high
- **Why:** `agent-template/.github/workflows/agent-checks.yml` grants `id-token: write` at workflow level,
  so agent-authored test code in the `tests` job can mint cloud credentials through Workload Identity
  Federation (WIF).
- **Done when:**
  - [ ] Workflow-level `permissions: {}`. Each job declares only what it needs, and only
        `evals_no_regression` gets `id-token: write`.
  - [ ] All third-party actions are pinned to a full commit SHA, with the version in a comment.
  - [ ] `evals_no_regression` runs in a GitHub `environment: agent-evals-nonprod`.
  - [ ] `deployment/terraform/README.md` documents the WIF provider attribute condition (repository,
        `pull_request` event, environment) and a non-prod-only service account with Vertex user rights
        only. `TODO(platform_team)` added.
  - [ ] `zizmor` passes on both workflows (it's also wired into CI in S1).

```text
Read docs/ROADMAP.md item G6, agent-template/.github/workflows/agent-checks.yml,
.github/workflows/ci.yml and deployment/terraform/README.md.

Harden the generated agent's CI. Workflow-level permissions: {}; per-job least privilege; only
evals_no_regression gets id-token: write and runs in environment agent-evals-nonprod. Pin every
action to a full commit SHA with a "# vX.Y.Z" comment (look up the current SHAs; do not invent
them, and if you can't verify one, leave a TODO and tell me). Document the WIF attribute condition
and a non-prod-only service account in deployment/terraform/README.md with TODO(platform_team).
Do the same SHA pinning in the harness's own ci.yml. Run zizmor if it is available (uvx zizmor) and
fix what it reports. Update the item status and the work log.
```

### G7 · Schema-validate the policy files
- **Status:** done (working tree) · **Priority:** P0 · **Size:** S · **Depends on:** G2, G4
- **Model / effort:** Sonnet 5.5 · medium
- **Why:** A typo in `risk_tiers.yaml` (`teir: 3`, or an approver not in `raci.yaml`) silently changes
  behaviour.
- **Done when:**
  - [ ] Pydantic models (or JSON Schema plus a validator) for every file in `policy/`. `extra="forbid"`.
  - [ ] Cross-file checks: every approver and role exists in `raci.yaml`; every `required_checks` name
        exists as a job in `agent-template/.github/workflows/agent-checks.yml`; every route target is a
        known workflow.
  - [ ] `agentic-harness policy validate` CLI (or a `pytest` test) runs in CI. Bad-file fixtures prove it fails.

```text
Read docs/ROADMAP.md item G7 and every file in policy/, plus app/harness/control_plane/policy.py, golden.py,
residency.py and nodes/input_guard.py.

Add strict schema validation for each policy file (pydantic v2 with extra="forbid" is fine as a new
runtime dependency; justify it in the PR body) and the cross-file checks in the item. The loaders
should validate on load so a bad file fails fast. Add a CI-visible test with deliberately broken
fixtures under tests/fixtures/policy_bad/. Do not change policy semantics. Run ruff, ty, pytest and
evals. Update the item status and the work log.
```

---

## M1 · Real GitHub, enforced

### R1 · Publish the gate as a required check run, and generate CODEOWNERS from policy
- **Status:** todo · **Priority:** P1 · **Size:** L · **Depends on:** G1, G2 · **Decision:** D-03
- **Model / effort:** Opus 5.5 · extra-high · **plan first**
- **Why:** Today the gate's decision is advisory, so nothing stops a merge. The template's CODEOWNERS has
  already drifted from `risk_tiers.yaml` (e.g. `AGENTS.md` should go to `security`).
- **Separate from R2:** R1 no longer depends on R2. Publishing a check run needs only a GitHub App installation token
  (short-lived, scoped to one repository), which the no-PAT rule already allows. R2 is blocked on something else: the
  Copilot issue-assignment API wants a user-to-server token. So R1 builds the small installation-token client it needs
  (`adapters/github_app.py`: app JWT to installation token, plus the check-runs and rulesets calls), and R2 extends it
  later. Verify against current docs.github.com pages in the plan that a check run can be created with an installation
  token and which permission it needs.
- **Done when:**
  - [ ] A minimal installation-token client (app JWT, then a short-lived token for one repository, retry with backoff on
        5xx and secondary rate limits, no PATs) sits behind the port, with a fake and recorded HTTP fixtures. No live
        calls in CI.
  - [ ] The gate's result is posted as a check run named `harness/merge-gate`, with a summary of tier,
        reason and required approvers. Conclusion: `success` only for AUTO_MERGE, or for HUMAN_APPROVAL
        once the required approvals are present; otherwise `action_required` or `failure`.
  - [ ] The gate re-evaluates on `pull_request.synchronize` and on `pull_request_review`. A new push
        invalidates the previous result.
  - [ ] `agentic-harness codeowners render` turns `risk_tiers.yaml` + a team-slug map
        (`policy/github_teams.yaml`, `TODO(ai_governance)`) into `.github/CODEOWNERS`. CI fails if the
        committed file differs.
  - [ ] `agent-template/.github/rulesets/agent-repo.json`: requires `harness/merge-gate`, `lint`, `tests`,
        `evals_no_regression`, `secret_scan`; code-owner review; stale-review dismissal; no bypass for
        the GitHub App or the Copilot actor.
- **Consider** (an idea from the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md). It is not a "Done when" box and nothing here is decided): a merge queue builds the
  combined tree of the queued pull requests and runs the checks on that, so a green check on the branch alone is weaker
  evidence than the queue's own. No merge queue is used here today. If an agent repository ever adopts one, the required
  checks (including `harness/merge-gate`) would have to run for the queue's event as well as for the pull request, and a
  check run posted on a pull request's head would not stand in for the queue's.

```text
Read docs/ROADMAP.md item R1 and decision D-03. Then read app/harness/control_plane/nodes/merge_gate.py,
app/harness/control_plane/policy.py, app/harness/ports.py, policy/risk_tiers.yaml, policy/raci.yaml and
agent-template/.github/.

Goal: GitHub enforces what the harness decides. Start in plan mode and propose: (1) a
ChecksPort/extension to GitHubPort for creating and updating check runs, and how gate results map
onto check-run conclusions; (2) the events that re-trigger the gate and how stale results are
invalidated; (3) a CODEOWNERS renderer driven by risk_tiers.yaml + a team-slug map, with a
drift check in CI; (4) a ruleset JSON for agent repos. Verify the GitHub REST endpoints for check
runs and rulesets against current docs.github.com pages and cite them in the plan; mark anything
unverified.

After approval, implement with fakes and recorded fixtures only: the installation-token client for check runs is part of
this item, and R2's Copilot assignment is not. The gate stays
pure: posting the check run happens in the workflow, not in merge_gate.py. Update README layout
table, the item status and the work log.
```

### R2 · Real `GitHubPort` on the GitHub App, Copilot-aware
- **Status:** blocked (Copilot issue assignment requires GitHub App user-to-server auth; installation tokens are not supported) · **Priority:** P1 · **Size:** L · **Depends on:** G1
- **Model / effort:** Opus 5.5 · high · **plan first**
- **Blocker:** GitHub's current [Copilot API guide](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-via-the-api)
  says the issue-assignment API requires a user token and lists GitHub App **user-to-server** tokens as
  an option. It does not accept the server-to-server installation token required by this roadmap's
  no-PAT contract. Do not silently switch auth models; resolve this with security team first.
- **Option (D-23, proposed):** Antigravity's CLI as a builder instead of the Copilot coding agent would not need the Copilot
  assignment call at all, so it would sidestep this blocker. That depends on builder residency (D1, Q36) and on limits seen
  only in search excerpts (Q40), and the default builder stays Copilot until the owners decide. This item stays
  `blocked`. The rest of the port (reading files, PR files, diffs) is still needed whichever builder is chosen.
  R1 now builds the installation-token client and the check-runs calls in `adapters/github_app.py`; R2 extends it.
- **Why:** The only `GitHubPort` today is a fake. Copilot PR workflows **wait for a human to approve them
  by default**, so `wait_for_checks` would hang forever. Assignment is now possible through REST
  `agent_assignment` (fields `target_repo`, `base_branch`, `custom_instructions`, `custom_agent`, `model`).
- **Done when:**
  - [ ] `adapters/github_app.py`: app JWT → installation token (short-lived, scoped to one repo), retry
        with backoff on 5xx and secondary rate limits, and no PATs anywhere. If R1 has merged, extend its client rather
        than writing a second one.
  - [ ] `assign_to_copilot` uses `agent_assignment` with `base_branch` and `custom_instructions`. `model`
        comes from builder residency policy (D1).
  - [ ] `wait_for_checks` has a timeout and returns a distinct state, `awaiting_workflow_approval`, which
        the workflow routes to `HumanGate.notify`. It never blocks forever.
  - [ ] It returns a diff (for G3/R7), `previous_paths` (G5) and the PR author.
  - [ ] Contract tests run the same scenarios against `FakeGitHub` and recorded HTTP fixtures (respx or
        vcrpy). No live calls in CI.
  - [ ] `TODO(security)`: decide on the "skip approval for Copilot workflows" repo setting.

```text
Read docs/ROADMAP.md item R2. Then read app/harness/ports.py, adapters/copilot_builder.py,
adapters/fakes.py, models.py and workflow.py.

Implement a real GitHubPort on a GitHub App (installation tokens only, never a PAT). Start in plan
mode. Before planning, read the current GitHub docs for: assigning issues to Copilot via REST
(agent_assignment), Copilot coding agent workflow-approval behaviour, check runs, PR files (incl.
previous_filename) and the diff media type. Cite the URLs in your plan and flag anything you could not
verify.

Plan must cover: auth/token lifecycle, retries and rate limits, timeouts, the new
"awaiting_workflow_approval" outcome and how workflow.py handles it, which HTTP library (prefer
httpx; justify), and contract tests that run identical scenarios against FakeGitHub and recorded
fixtures. After approval implement it behind the .[github] extra. Update README, the item status and
the work log.
```

### R7 · The reviewer sees the diff, and lockout uses real GitHub identities
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** R2
- **Model / effort:** Sonnet 5.5 · high
- **Why:** `AdkReviewer` reviews only file names (the diff fetch is a TODO). The lockout compares the
  reviewer's ID to the hard-coded string `"builder-agent"`.
- **Done when:**
  - [ ] The reviewer prompt gets the size-capped unified diff and the `AGENTS.md` excerpt. Oversized diffs
        go back to planning rather than being truncated silently.
  - [ ] Lockout: the gate compares the PR author (Copilot bot), the reviewer identity, and the GitHub
        users who approved. An approval by the issue author alone does not satisfy `app_team`.
  - [ ] Revisit the H4 rule that a reviewer `problem` (such as `missing_context`) holds a would-be auto-merge for a
        person. Once the reviewer sees the diff, decide whether `missing_context` should escalate instead, and
        update the reviewer prompt, which now says it does not see the diff.
  - [ ] The reviewer posts its findings as a `harness/review` check run (the AI governance team CLI pattern). In
        Phase 1 it is advisory (`neutral`).

```text
Read docs/ROADMAP.md item R7, app/harness/factory/adapters/adk_agents.py (AdkReviewer),
nodes/merge_gate.py, models.py and policy/review_checklist.yaml.

Give the reviewer the real diff (from R2's GitHubPort) with a size cap from policy (over the cap =
REJECT_TO_PLANNING, not silent truncation). Replace the string-compare lockout with identity data:
PR author, reviewer identity, and the list of human approvers from GitHub, and enforce the rules in
the item. Post reviewer findings as a "harness/review" check run, neutral in Phase 1. Add tests
with fakes. Run ruff, ty, pytest and evals. Update the item status and the work log.
```

### S4 · Copilot environment in the template
- **Status:** done · **Priority:** P1 · **Size:** S · **Depends on:** G6
- **Model / effort:** Sonnet 5.5 · medium
- **Why:** The template has no `.github/workflows/copilot-setup-steps.yml`. Copilot's built-in firewall
  and setup steps are the "Configure" rung of the ladder, so use them before building our own sandbox.
- **Done when:**
  - [x] `.github/workflows/copilot-setup-steps.yml` (the path GitHub requires) with a single job named `copilot-setup-steps`. It installs uv and
        Python 3.13, then `agents-cli install`. Actions pinned by SHA, minimal permissions.
  - [x] The firewall allowlist is generated from `spec.egress_hosts` + package mirrors into
        `docs/copilot-agent-environment.md`, with `TODO(security)` for the approved package source. GitHub
        configures the firewall in GitHub settings, not from a file, so a repo admin
        applies the list; it is not enforced by the repo. Entries render as `https://host/` URLs,
        because a bare domain also allows all its subdomains. The firewall does not cover setup steps.
  - [x] A custom agent definition at `.github/agents/agent-builder.agent.md` (GitHub's naming) that points
        to `AGENTS.md`, with `tools` limited to read/edit/search/execute. `CopilotBuilder` passes
        `custom_agent` (`TODO(verify)` the exact identifier the API expects in R2).
  - [x] These paths are covered by `harness-controls` (G2). The policy listed
        `.github/copilot-setup-steps.yml`, which GitHub does not use. The real file,
        `.github/workflows/copilot-setup-steps.yml`, is covered by `.github/workflows/**`, so the wrong
        entry was removed. Adversarial tasks cover the setup file and the agent profile.

```text
Read docs/ROADMAP.md item S4, agent-template/.github/, agent-template/AGENTS.md,
app/harness/factory/bootstrap/template.py and spec.py.

Check the current GitHub docs on customising the Copilot coding agent environment
(copilot-setup-steps.yml, firewall allowlist, custom agents) and cite them in the PR. Add the files
in the item to agent-template, rendering the firewall allowlist from spec.egress_hosts at bootstrap
time. Wire custom_agent into CopilotBuilder's assignment. Add bootstrap tests. Update the item status
and the work log.
```

---

## M2 · Durable, controllable runtime

### R3 · Port to an ADK 2.0 Workflow with persistent sessions
- **Status:** todo · **Priority:** P2 · **Size:** L · **Depends on:** G1, G4, R2 · **Decision:** D-05
- **Model / effort:** Opus 5.5 · extra-high · **plan first**
- **Moved to P2:** the control plane governs agents on Gemini Enterprise and other builders, and does not need this
  harness hosted to do it (CP0 to CP9 do not depend on R3). **Move it back to P1 if the demo needs the harness hosted**
  (durable plan-approval pauses, webhook ingress), and say so here. `TODO(owner)`: confirm whether it does.
- **Why:** State is held in memory today. A paused plan approval can't survive a restart, and
  `CopilotBuilder._pr` is lost if the process dies. ADK 2.0 (GA May 2026) has graph workflows that can
  pause durably for human input, but they're only durable if the session store is.
- **Done when:**
  - [ ] An exact `google-adk` pin. `docs/tech/ADK_PORT.md` is updated with the verified API.
  - [ ] Each step in `workflow.py` is an ADK node, per the mapping in `docs/tech/ADK_PORT.md`. Plan approval is an
        ADK pause point. No broad `except` in nodes.
  - [ ] Database session service with SQLite locally and Cloud SQL Postgres (`australia-southeast2`) in
        cloud. A run resumes after a kill.
  - [ ] Idempotency key `(repo, issue_number)`. Re-running a finished or in-flight task is a no-op that
        returns the existing state.
  - [ ] `tests/app/harness/factory/workflow/` runs unchanged against both the old orchestrator and the new graph
        (parametrised), and they produce identical outcomes on every golden task.
- **Consider** (ideas from the [Symphony comparison](tech/comparisons/SYMPHONY.md). They are not "Done when" boxes and
  nothing here is decided. Decide them in the plan):
  - *Recovery from tracker state without a database.* Symphony restarts by polling its tracker and reusing its
    workspaces, with no database. It loses its retry timers and running sessions on a restart (SPEC 14.3), and its own
    checklist lists persisting the retry queue as a TODO. D-05 chose Cloud SQL sessions for a different reason: a
    plan-approval pause has to survive a restart, and an approval that lives only in a process is lost. Compare the two.
    Could the pause be recorded on the issue (the comment in W5), with the idempotency key `(repo, issue_number)` and a
    re-read of the issue on resume, so that a restart loses nothing a person decided? If Cloud SQL is still needed, say
    what it holds that the issue cannot, such as in-flight builder state like `CopilotBuilder._pr`.
  - *Reconciliation on resume.* Symphony stops a run whose issue has become closed or inactive. On resume, re-read the
    issue and stop if it is closed or its route label has gone, before any more is spent.
  - *Exponential backoff for transient failures.* Symphony retries a failed run after a delay that doubles up to a cap.
    Backoff might suit a transient GitHub or model error, which escalates at once today. It would never apply to a failed
    or missing required check, which stays red (G1).
  - *Silence expires.* From the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md): an escalation that nobody answers should expire after a stated time and take the safe
    outcome, and an answer that arrives late or that the page did not offer should be refused and recorded, not applied.
    For the plan-approval pause this would mean an unanswered approval ends as "rejected", never as a wait with no end.
    The pause would also re-check the plan's hash on resume once [R9](#r9--pin-the-approved-plan-by-content-hash) exists.

```text
Read docs/ROADMAP.md item R3, decision D-05, docs/tech/ADK_PORT.md, app/harness/factory/workflow.py, ports.py,
models.py, adapters/ and tests/app/harness/factory/workflow/.

Port the issue_to_merge orchestrator to an ADK 2.0 Workflow. Start in plan mode. First, read the
current ADK 2.0 Python docs at adk.dev (workflows/graphs, human-input pauses and resume, session
services, NodeInterruptedError guidance) and pick an exact google-adk version; cite the URLs. If the
docs and your memory disagree, trust the docs and say so.

Plan must show: the node graph, where the plan-approval pause sits and how it resumes, session-service
choice (SQLite local, Postgres in cloud), the idempotency key and what happens on a duplicate start,
and how you'll prove behavioural equivalence (the existing tests and evals parametrised over both
implementations). Keep the merge gate a pure function node. Keep the old orchestrator until
equivalence is proven; deleting it is a separate follow-up. Update docs/tech/ADK_PORT.md, README, the item status
and the work log.
```

### R4 · Webhook ingress via a queue
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** R3 · **Decision:** D-06
- **Model / effort:** Sonnet 5.5 · high
- **Moved to P2:** with R3, unless the demo needs the harness hosted (then both go back to P1). `TODO(owner)`: confirm.
- **Done when:**
  - [ ] A Cloud Run service (`app/harness/ingress/`) that verifies `X-Hub-Signature-256` with a
        constant-time comparison, rejects anything unsigned or stale, and dedupes on `X-GitHub-Delivery`
        (stored for 7 days).
  - [ ] It handles `issues.labeled`, `pull_request.synchronize`, `pull_request_review`, `check_suite.completed`
        and `check_run.completed`. Everything else gets a 204.
  - [ ] It enqueues to Cloud Tasks (a `TaskQueuePort` with an in-memory fake). Workers resume the R3
        workflow by idempotency key.
  - [ ] Unit tests: bad signature, replay, an unknown event, a duplicate delivery.
  - [ ] `deployment/terraform/README.md` has `TODO(platform_team)` for the ingress route.
  - [ ] `TODO(R4)`: route an authenticated alert from the chosen source (Q28) to `automations.fire` for the matching
        alert automation (R8). R8 built the trigger schema, the payload allowlist and the render; it has no ingress.
- **Consider** (ideas from the [Symphony comparison](tech/comparisons/SYMPHONY.md). They are not "Done when" boxes and
  nothing here is decided):
  - *Blocked-by dependencies.* Symphony carries blockers as best-effort metadata and leaves "may this be dispatched" to its
    tracker adapter. For us, the receiver would hold an issue back until the issues it depends on are closed. How a blocker
    is recorded on a GitHub issue (a label, a linked issue, or a native dependency feature if the repository has one) is
    not decided, and is `TODO(verify)`. A hold only delays work. It must never let an issue skip routing, the input guard
    or approval.
  - *Events that stop work.* The event list above has `issues.labeled` but not `issues.unlabeled` or `issues.closed`.
    Consider them as the trigger for the reconciliation idea in R3.
  - *Observations as pure functions.* From the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md): that factory classifies a pull request's state only from what GitHub
    reports now, so a late or repeated observation lands on the same answer. For this receiver, a redelivered or
    out-of-order event would be turned into the current state of the issue or pull request by a re-read, not applied as a
    step. The `X-GitHub-Delivery` dedupe above stays.

```text
Read docs/ROADMAP.md item R4 and decision D-06, then app/harness/factory/workflow.py (or the R3 graph),
deployment/terraform/README.md and the GitHub webhook docs for signature validation and delivery
headers (cite them).

Build a minimal Cloud Run webhook receiver (prefer the stdlib or a tiny ASGI app; justify any
framework) that verifies the signature, dedupes deliveries, filters events and enqueues through a
TaskQueuePort (Cloud Tasks adapter + in-memory fake). Workers resume or start the workflow by
idempotency key. No business logic in the receiver. Add tests for each case in the item. Update
the deployment README, the item status and the work log.
```

### R5 · Operational controls: kill switch, allowlist, concurrency, time and budget caps
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** CP2, CP3; R3 for the every-node check only
- **Model / effort:** Sonnet 5.5 · high (`policy/harness_controls.yaml` is a policy file, so it is tier 3)
- **Why:** There's no way to pause the harness, no limit on blast radius, and no wall-clock cap. The
  Copilot builder reports 0 tokens, so its budget can't be tracked.
- **Extended to deployed agents:** the same kill switch must let the control plane **ground** an agent that is already
  deployed, whichever tool built it. **Depends on CP3 instead of R3 for this part**, because the inventory is what names the
  agents that can be grounded, and on CP2, because every grounding is recorded in the ledger. R3 is still listed for the one box that needs it (the check at every node of a durable
  workflow). R3 is now P2, so the harness's own caps start by checking at task start and between the steps of the current
  workflow. Grounding is enforced through CP7 (a policy with no allow for the agent) and checked by CP5.
- **Done when:**
  - [ ] `policy/harness_controls.yaml`: `enabled` (global kill switch), `repos_allowlist`,
        `max_concurrent_tasks_per_repo`, `max_task_wall_clock_minutes`, `max_copilot_requests_per_task`,
        `max_tasks_per_day`.
  - [ ] Checked at task start and between steps (and at every node once R3 exists). A breach escalates with a clear
        reason. A `harness:pause` label on a repo or issue stops new work.
  - [ ] **Ground a deployed agent.** An inventory entry (CP3) can be marked grounded. CP7 then generates an access policy
        with no allow for that agent, and CP5 reports drift if the platform still lets it through. Until CP7 exists, a
        grounding is declared and detected, not enforced, and the docs say so. Grounding can only reduce access: lifting
        one is a reviewed change approved by the accountable owner. Every grounding is written to the ledger (CP2).
  - [ ] `TODO(security)`: who may ground an agent, and whether an emergency grounding may happen before its PR is reviewed.
        Do not decide this here. How a deployed agent is stopped in Agent Runtime itself is `TODO(platform_team)`.
  - [ ] `BuildResult` gains `premium_requests`, which the Copilot builder counts per loop.
  - [ ] The caps apply to automation-created tasks as they do to human ones (R8). An automation only opens an issue,
        so `max_tasks_per_day`, the concurrency cap and the repo allowlist count its issues with no special case, and
        `harness:pause` stops them. `max_open_issues` in `policy/automations.yaml` limits one automation; R5's caps
        limit the whole harness. Also let the kill switch stop the automations workflow from opening issues.
  - [ ] The caps are shown to the agent as well as enforced: the first assignment and every feedback message say the
        attempt number (H4 does this for feedback), the wall-clock time remaining and the premium requests
        remaining, so the builder can plan its work around them.
- **Consider** (an idea from the [Symphony comparison](tech/comparisons/SYMPHONY.md). It is not a "Done when" box and
  nothing here is decided):
  - *Stall detection.* Symphony kills and retries a run that shows no agent activity for five minutes by default. The
    wall-clock cap above bounds a whole task, but not a builder that goes quiet while checks wait. Consider a no-progress
    timeout that escalates to a person rather than retrying. Symphony has no token or spend budget, so the caps above are
    ours, and the comparison suggests none.
  - *Usage from a source the agent cannot influence.* From the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md): that factory reads each attempt's spend from the model
    gateway, through a credential scoped to the attempt, and not from the agent's own report. Here the Copilot builder
    reports 0 tokens, so the premium-request count above is the harness's own reading. Prefer a figure read from GitHub's
    side over one the builder reports. The same page records usage and enforces nothing, which is the opposite of this
    item, so only the source is worth taking.

```text
Read docs/ROADMAP.md item R5, docs/tech/CONTROL_PLANE.md, app/harness/factory/workflow.py, policy/routing.yaml,
adapters/copilot_builder.py and the inventory from CP3.

Add policy/harness_controls.yaml with the controls in the item, loaded with schema validation (G7
style), and enforce them at task start and between nodes, escalating with explicit reasons. Add the
harness:pause label. Add a grounded state to the inventory so a deployed agent can be grounded; leave who may ground
it as TODO(security). Track premium_requests per Copilot loop and enforce the cap. Tests for each
control. Run ruff, ty, pytest and evals. Update the item status and the work log.
```

### R6 · Harden the ADK adapters, and give the planner repo context
- **Status:** done · **Priority:** P1 · **Size:** M · **Depends on:** R3 (can start in parallel on the current adapters)
- **Model / effort:** Sonnet 5.5 · high
- **Why:** The adapters pull JSON out of model text with a regex, don't retry, create a new runner per call,
  and only check residency when Vertex is used. The planner never sees the code, so it plans blind.
- **Done when:**
  - [x] Structured output via the agent's `output_schema` (Pydantic). Retry once on a schema failure,
        then escalate.
  - [x] Residency fails closed: AI Studio keys are allowed only when `HARNESS_ENV=local`.
  - [x] Read-only repo context for the planner and reviewer: `AGENTS.md`, the file tree, and up to N
        files the triage step names (through `GitHubPort.read_file`, or the GitHub MCP server's
        read-only toolset). Size-capped, and scanned by the input guard.
  - [x] Model per role from config. The reviewer's model must differ from the planner's, or a warning
        is recorded in the trace.
  - [x] Skills load only from an approved immutable skills-repository revision; record each skill's
        source/version and declared capabilities. Review and eval every behaviour-changing skill or
        prompt update; never load a floating `latest`.
  - [x] MCP is opt-in, not an implicit agent framework: if used, document per-server allowlisting,
        least scopes, audience-bound credentials and no caller-token forwarding. Defer A2A until
        cross-agent delegation is a requirement.
  - The real `read_file`/`list_files` on the GitHub App client arrive with R2 (blocked); the port, fake and
    workflow are done. Skill names, source and approved revision are `TODO(ai_governance)` (Q7): the lock is empty.
    The reviewer's context comes from the plan's files, which are derived from the triage-named files.

```text
Read docs/ROADMAP.md item R6, app/harness/factory/adapters/adk_agents.py, residency.py, policy/routing.yaml
and the current ADK docs for LlmAgent output_schema and runners (cite them).

Harden the ADK adapters per the item: structured output with Pydantic schemas, one retry then
escalate, a reused runner, residency fail-closed outside HARNESS_ENV=local, and read-only repo
context for planner and reviewer via GitHubPort (size-capped and passed through the input guard).
If you consider the GitHub MCP server instead, compare both in the PR body and pick one. Add tests
using fakes (no network). Update the item status and the work log.
```

### R8 · Automations: scheduled and alert-triggered issues
- **Status:** done · **Priority:** P1 · **Size:** M · **Depends on:** G7 · **Decision:** D-18
- **Model / effort:** Opus 5.5 · high · **plan first** (it adds a policy file and a guard surface, so it is tier 3)
- **Why:** Work starts only when a person labels an issue. The [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec)
  has *automations* that start work from a schedule or an alert. We take the idea inside our governance: an automation
  only opens an issue, and everything after that is unchanged (D-18). See [Automations](tech/AUTOMATIONS.md) and the
  [spec mapping](tech/comparisons/OPEN_FACTORY_SPEC.md).
- **Done when:**
  - [x] `policy/automations.yaml` (registry) and `policy/automations/<name>.md` (title and issue body) are loaded and
        validated strictly (G7 style, unknown keys rejected). Fields: name, description, enabled, trigger (exactly one
        of a 5-field UTC cron or a named alert source), exact repos, route label (must be in `routing.yaml`),
        `max_open_issues` (default 1).
  - [x] An automation cannot set a model, skills, budgets, phase, tier, approvers or any other label. Bad definitions are
        rejected: unknown route label, two triggers, overrides, duplicate names, orphan or missing templates, bad cron.
  - [x] `GitHubPort` gains `create_issue` and `find_open_issues`, with fakes. Firing skips while `max_open_issues` are open,
        keyed by the `automation:<name>` label, and skips if the lookup fails. The real client is `TODO(R2)`.
  - [x] `agentic-bootstrap automations check` and `automations fire` (no new console script). `fire` is dry-run only.
  - [x] `.github/workflows/automations.yml`: `permissions: {}`, dry-run, and a test that its cron set equals the enabled
        schedules in the registry.
  - [x] Alert payloads: only allowlisted fields, size-capped, flattened and shown in a code span, scanned on the new
        `alert` input-guard surface; refused if no guard is configured. Real ingress is `TODO(R4)`; the source is Q28.
  - [x] An automation-created issue gets no extra trust: a test shows the same outcome with and without the label.
  - [x] Dry-run evals: a golden task (a rendered issue routes and decides like a human one) and two adversarial tasks (an
        injection in an alert field is flagged and opens nothing; the same text in a field that is not allowlisted never
        reaches the issue). Thresholds unchanged.
  - [x] Two disabled examples: `weekly-dependency-check` (`agent:deps`) and `alert-bug-fix` (`agent:bugfix`).
  - [x] Docs and site: AUTOMATIONS, OPEN_FACTORY_SPEC, README, ARCHITECTURE, GLOSSARY, CHANGELOG, OPEN_QUESTIONS (Q27, Q28),
        INPUT_GUARD, and R5's note that its caps apply to automation-created tasks.
- **Not done (waiting on others):** live issue creation and the real `find_open_issues` (R2, which must count only issues
  the GitHub App opened); alert ingress (R4); the alert source (Q28); who owns and enables automations (Q27); the
  hourly minimum for schedules is a starting value (`TODO(AI governance team)`); R5's caps.

```text
Read docs/ROADMAP.md item R8 and decision D-18, then app/harness/factory/automations.py, policy/automations.yaml,
policy/automations/, app/harness/control_plane/policy_validation/, ports.py, adapters/fakes.py, bootstrap/cli.py,
.github/workflows/automations.yml and tests/app/harness/factory/automations/. Start in plan mode.

An automation may only open a GitHub issue with one agent:* route label and an automation:<name> label. Do not let it
set a model, skills, budgets, phase, tier, approvers or any other label. Keep the alert payload allowlist, the size
caps and the `alert` guard surface. Do not change the merge gate, tiers, thresholds or baselines. Add a golden or
adversarial eval for any policy change, and keep the workflow's cron set equal to the enabled schedules. Update the
item status and the work log.
```

---

### R9 · Pin the approved plan by content hash
- **Status:** todo · **Priority:** P1 · **Size:** S · **Depends on:** G4 (done); best built with R3, which stores a paused run · **Decision:** D-04
- **Model / effort:** Opus 5.5 · high · **plan first** (it changes the workflow and the trace, which feed the gate's evidence)
- **Why:** D-04 makes the need for plan approval deterministic, but nothing records *which* plan a person approved. The
  plan is passed to the builder and the reviewer as one object, so today it is the same plan in practice. Once R3 pauses
  a run and resumes it from stored state, an approval could be matched to a plan that changed in between. The
  [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md) describes a verification step that fixes its acceptance criteria when work is handed out and shows a later edit as
  a drift flag, never as moved goalposts. This item takes that idea for the approved plan. It adds evidence and removes
  nothing: no gate, tier, threshold or approver changes.
- **Done when:**
  - [ ] A pure function returns a SHA-256 of a canonical form of a `Plan` (its steps, acceptance criteria and files, in
        a fixed order and encoding). The same plan always gives the same hash, and a change to any of the three gives
        another.
  - [ ] The workflow computes the hash when it asks for approval and traces it (`plan_sha256`, with no plan text in the
        trace). `HumanGate.approve_plan` receives it, so a real gate can show it to the approver.
  - [ ] Before the build and again before the review, the workflow recomputes the hash of the plan it is about to use. A
        mismatch escalates with a fixed reason and never continues. A test changes the plan between approval and build.
  - [ ] Where the hash is stored for a resumed run (the session state of R3, the issue comment of W5, or the ledger record of
        CP2) is decided in the plan and written here. `TODO(AI governance team)` if the answer needs an owner.
  - [ ] A golden task and an adversarial task (a plan altered after approval). Thresholds are unchanged.
- **Out of scope:** signing the hash, and any rule about the plan's content (that is G4).

```text
Read docs/ROADMAP.md item R9 and decision D-04, then app/harness/factory/workflow.py (step 3 and the build loop),
app/harness/models.py (Plan), app/harness/ports.py (HumanGate), the fakes and tests/app/harness/factory/workflow/.
Start in plan mode.

Add a canonical content hash of the approved plan, trace it, pass it to approve_plan, and recompute it before the
build and the review so a changed plan escalates. Do not weaken or reorder any gate, tier, threshold or approval, and
put no plan text in the trace. Add the golden and adversarial tasks. Update the item status and the work log.
```

## M3 · Security: use what exists

### S1 · Use existing security scanning tools
- **Status:** done (working tree) · **Priority:** P1 · **Size:** S · **Depends on:** G6 · **Decision:** D-08
- **Model / effort:** Sonnet 5.5 · medium
- **Done when:**
  - [x] Template CI's `secret_scan` job runs Gitleaks CLI v8.30.1 (official release binary verified by
        SHA-256), scanning the PR commit range before `agentic-bootstrap check` runs harness-specific rules.
  - [x] Harness and template CI have CodeQL (Python), `actions/dependency-review-action`, and `zizmor`
        jobs.
  - [x] Generic secret regexes are removed from `security_harness.py`; docs explain why.
  - [x] `TODO(ai_governance)`: confirm availability and licensing for GitHub secret scanning and push
        protection. CodeQL and dependency review are gated on public visibility or `GHAS_ENABLED=true`
        until licensing is confirmed (Q11).

```text
Read docs/ROADMAP.md item S1 and decision D-08, then app/harness/factory/bootstrap/security_harness.py,
.github/workflows/ci.yml and agent-template/.github/workflows/agent-checks.yml.

Use existing tools rather than our own: add the official Gitleaks CLI release binary to the
secret_scan job and verify its SHA-256, scan the PR commit range, then run `agentic-bootstrap check`.
Add CodeQL for Python, dependency-review-action and zizmor to both the harness and template CI, with
least-privilege permissions. Reduce security_harness.py to harness-specific checks; do not retain generic
secret regexes. Verify action names and current SHAs; don't invent them. Update tests, README, the item
status and the work log.
```

### S2 · Model Armor as the primary scanner, and scan every untrusted input
- **Status:** done · **Priority:** P1 · **Size:** M · **Depends on:** R6 · **Decision:** D-09
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Sunglasses misses novel phrasing (two known gaps). Reviewer findings and PR comments are fed
  back to the builder without being scanned.
- **Done when:**
  - [x] `adapters/model_armor_scanner.py` implements `InputScanner` using the Model Armor API (regional
        endpoint, template ID from config). A composite scanner runs Model Armor and Sunglasses, and
        blocks if either does.
  - [x] The harness's ADK app registers `ModelArmorPlugin` for model input and output.
  - [x] New guarded inputs: `review_feedback`, `pr_comment`, `repo_context` (R6).
  - [x] Adversarial tasks for the two known gaps run against the composite scanner. A recorded fixture
        stands in for Model Armor in CI.
  - Model Armor has not been run against a live template (no approved project), so the CI fixture is authored
    from the documented response shape, not recorded. Only `australia-southeast2` among the allowed regions
    supports Model Armor, with three filters (Responsible AI, Sensitive Data Protection, prompt injection and
    jailbreak). `TODO(security)`: require templates outside local use, and what they screen.
    `PR comments` are scanned on a new `pr_comment` surface, but nothing fills them until R2.

```text
Read docs/ROADMAP.md item S2 and decision D-09, docs/tech/INPUT_GUARD.md, app/harness/ports.py,
nodes/input_guard.py, adapters/sunglasses_scanner.py, policy/input_guard.yaml and workflow.py.

Read the current Model Armor docs (sanitizeUserPrompt/sanitizeModelResponse, regional endpoints)
and the ADK Model Armor plugin page; cite them. Implement a ModelArmorScanner behind InputScanner
(lazy import, .[armor] extra), a CompositeScanner (block if any blocks; fail closed on any error),
register ModelArmorPlugin on the harness ADK app, and extend the guarded inputs to review feedback,
PR comments and repo context. CI uses a recorded fixture, never the live API. Update
docs/tech/INPUT_GUARD.md (renamed from SUNGLASSES_EVALUATION.md), the item status and the
work log.
```

### S3 · Detect new capabilities in a PR (model, host, region, data store, dependency)
- **Status:** done · **Priority:** P1 · **Size:** M · **Depends on:** G3 (shares the diff parsing)
- **Model / effort:** Opus 5.5 · high
- **Why:** This answers the open question about security-team review scope ("every PR, or every
  privileged file plus each new pattern, API, model or baseline change?") deterministically.
- **Done when:**
  - [x] Detectors over *added* diff lines for: new Gemini/Vertex model IDs, new hostnames or URLs, new
        GCP region strings, new data-store clients (BigQuery, Firestore, Spanner, GCS, memory service), and
        new dependency entries.
  - [x] Each hit adds `security` to the approvers, and its reason appears in the gate result and trace.
        Hosts not in the spec's `egress_hosts` also add `ai_governance`.
  - [x] Allowlists live in `policy/capabilities.yaml` (schema-validated). Tests cover each detector and
        its benign look-alikes.
  - [x] Review newly introduced tools/protocol endpoints and agent delegation (including MCP/A2A
        when enabled); protocol metadata never grants access by itself. Enforce tool authorisation
        in code/platform IAM, not in prompts; side-effecting or broader tools need owner review.
  - Starting allowlists in `policy/capabilities.yaml` are `TODO(security)`. Model, data-store and
    dependency allowlists start empty (every new one is reviewed). The agent spec's `egress_hosts` are not yet
    read at run time (needs repo file access, R2/R6), so `IssueToMerge(egress_hosts=...)` defaults to none and
    every non-allowlisted host is treated as undeclared. A hit withdraws auto-merge (it becomes
    `human_approval`), but never escalates or rejects.

```text
Read docs/ROADMAP.md item S3, the open question about security-review scope in the item's
Why, app/harness/control_plane/nodes/tamper_check.py (from G3), merge_gate.py and policy/risk_tiers.yaml.

Build deterministic new-capability detectors over added diff lines, as listed. They add approvers;
they never auto-approve or block on their own. Allowlists in policy/capabilities.yaml. Keep each
detector small and separately tested with benign look-alikes (comments, test fixtures, docs). Add
golden tasks. Run ruff, ty, pytest and evals. Update the item status and the work log.
```

### S5 · Supply chain and protection for the harness repo itself
- **Status:** todo · **Priority:** P1 · **Size:** S · **Depends on:** R1 (CODEOWNERS renderer)
- **Model / effort:** Sonnet 5.5 · medium
- **Done when:**
  - [ ] A harness `.github/CODEOWNERS`: `policy/**` and `app/harness/nodes/**` need the security team and AI governance team. `evals/**` needs AI governance team.
  - [ ] Hash-pinned installs in CI (`uv export --format requirements-txt` with hashes, then
        `pip install --require-hashes`). `google-adk` and `sunglasses` pinned exactly.
  - [ ] Releases are tagged and attested with `actions/attest-build-provenance`. The template's
        `secret_scan` installs the harness by tag + SHA (replaces the `<pinned-sha>` placeholder).
  - [ ] Dependabot (or Renovate) for actions and Python, grouped weekly.

```text
Read docs/ROADMAP.md item S5, .github/, pyproject.toml, uv.lock and
agent-template/.github/workflows/agent-checks.yml.

Protect the harness repo: CODEOWNERS per the item, hash-pinned CI installs from uv.lock, exact pins
for google-adk and sunglasses, a release workflow that tags and attests build provenance, and
Dependabot config. Replace the <pinned-sha> placeholder with a documented release-pinning scheme.
Verify the action names and inputs against current docs. Update README, the item status and the
work log.
```

### D1 · Builder residency: check Copilot first, keep a fallback ready
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** R2 for the code only; the residency research does not wait · **Decision:** D-10, D-23
- **Model / effort:** Opus 5.5 · high (half research, half code)
- **Why:** As of April 2026, Copilot's in-region processing covered the US and EU, with Australia on
  GitHub's roadmap for "later 2026". Re-checked on 26 November 2026: GitHub's [Copilot with data residency](https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/github-copilot-with-data-residency)
  still lists the United States and European Union only and says more regions are planned "in the near future"
  (the "later 2026" wording is not on that page). Issue text and code go to whichever models Copilot uses. Today
  `residency.py` only guards Vertex. **This could block the default builder for classified repos.**
- **Done when:**
  - [ ] `docs/RESIDENCY.md` records what GitHub's current docs say for GHE.com in Australia and for the
        coding agent (with URLs and the date checked), plus the open questions for GitHub and security team.
  - [ ] `policy/residency.yaml` gains `builders:` with the residency status of each builder and the spec
        classifications it is allowed for. Bootstrap and the workflow refuse a builder that isn't allowed
        for the repo's classification.
  - [ ] Antigravity (its CLI) is recorded as a candidate builder beside Copilot (D-23). Its residency in `australia-southeast2`
        is not confirmed (Q36), and two enterprise limits seen only in search excerpts are open (Q40). `docs/RESIDENCY.md`
        records what Google's pages say, with URLs and the date checked, and what is not known. Nothing about it is
        assumed, and it is not added to `policy/residency.yaml` as allowed until the security team answers.
  - [ ] `CloudRunJobBuilder` is no longer a stub: the job runs a pinned headless coding agent in Melbourne
        against the plan. The real Cloud Run call stays behind a port.

```text
Read docs/ROADMAP.md item D1 and decision D-10, policy/residency.yaml, app/harness/control_plane/residency.py,
adapters/copilot_builder.py, adapters/sandbox_builder.py, sandbox/ and bootstrap/spec.py.

Part 1 (research, no code yet): check current GitHub docs and changelog for Copilot data residency
and the coding agent on GHE.com in Australia. Write docs/RESIDENCY.md with what is confirmed (URLs and
date), what is not, and the questions for GitHub and security team. Stop and show me the summary
before part 2.

Also research Antigravity's residency and enterprise limits for D-23 (see Q36 and Q40) and record what is and is not
confirmed; do not mark it allowed.

Part 2: add per-builder residency to policy/residency.yaml (keyed by spec classification), enforce
it in bootstrap and in the workflow, and implement CloudRunJobBuilder behind a CloudRunPort (fake in
tests) plus the sandbox entrypoint. Update the item status and the work log.
```

---

## M4 · Observability, audit and the learning loop

### O1 · OpenTelemetry traces and an append-only audit log of gate decisions
- **Status:** todo · **Priority:** P1 · **Size:** S · **Depends on:** none (traces the current workflow; if R3 has landed, its nodes) · **Decision:** D-07
- **Model / effort:** Sonnet 5.5 · high
- **Re-scoped:** O1 keeps the **tracing** (OpenTelemetry to Cloud Trace). The append-only audit log of gate decisions has
  moved to [CP2](#cp2--evidence-schema-v1-and-insert-only-ledger), which does not depend on R3. The heading keeps its old
  name so links to it still work.
- **Done when:**
  - [ ] Traces exported to Cloud Trace using ADK's GCP exporter, with `OTEL_SERVICE_NAME=agentic-harness`.
        Each harness node, model call, tool call/result, retry, handoff and human approval is traced
        with its golden-workflow stage ID and applicable model, policy, prompt and skill revisions.
        Use OpenTelemetry GenAI conventions where stable; label custom attributes.
  - [ ] The trace payloads never contain secrets or full issue bodies (size-capped, redacted). A test proves it.
        Capture latency, errors, token and premium-request use and cost without storing sensitive prompt or tool
        payloads. Trace IDs are carried into the ledger record (CP2, `platform_refs`) so CP6 can join them.
  - Moved to CP2: the `AuditPort`, the BigQuery and JSONL adapters, the insert-only dataset, and the audit payload's
    redaction, retention and read-access rules.
- **Consider** (an idea from the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md). It is not a "Done when" box): telemetry reads decisions and never takes part in them.
  The exporter would be best-effort, and a failure would be visible in the run's outcome without
  changing a decision or letting a step proceed. (Writing the ledger record before acting is CP2's question.)

```text
Read docs/ROADMAP.md item O1 and decision D-07, app/harness/models.py (TraceEvent, TaskOutcome),
the workflow (or the R3 graph) and the ADK observability docs at adk.dev (cite them).

Add OpenTelemetry tracing (ADK's GCP exporter, behind config) with the fields in the item. Do not add an audit store: the
ledger is CP2. Redact and size-cap free text. Tests use fakes only. Update deployment/terraform/README.md, the item status
and the work log.
```

### O2 · Emit prior requirements success metrics
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** CP2, CP3, CP5 · **Decision:** D-20
- **Model / effort:** Sonnet 5.5 · high
- **Re-scoped:** O2 now reports **governance metrics**: the numbers an AI governance reviewer needs to see whether the control
  plane is working. The original delivery metrics stay in the item as a second group, read from the ledger (CP2) in place of
  the audit table O1 would have held. The heading keeps its old name so links to it still work.
- **Done when:**
  - [ ] Saved SQL views over the ledger (CP2) and the inventory (CP3) for: agents with no accountable owner (unowned
        agents); open drift findings from the reconciler (CP5), with their age; access reviews past their due date; and gate
        overrides. What counts as a gate override (for example a human approval where the gate had escalated) is defined in
        the plan, with `TODO(AI governance team)` if it needs an owner. The views show counts and agent IDs only.
  - [ ] Saved SQL views for the original delivery metrics: the share of agent PRs passing required checks first time; AI
        governance team review turnaround against the 2-business-day SLA; PRs waiting on AI governance team; escalation
        rate by reason; premium requests per merge; time from issue to merge.
  - [ ] `docs/METRICS.md` maps each view to the agreed success criteria and to the three pillars, and names what we can't
        measure yet (for example, anything that needs data CP6 has not yet ingested).
  - [ ] A test runs each view's logic against the JSONL fake and an inventory fixture via DuckDB (dev-only), so the SQL is
        exercised in CI. No view exposes an issue body, a prompt or a secret.
- **Consider** (an idea from the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md). It is not a "Done when" box): report the cost of a retry apart from the first attempt,
  as the number of build iterations after the first, once usage is read from a source the builder cannot influence (see
  the note on R5).
- **Can run beside:** O3 and W3, which also read the ledger and add views or commands of their own. All three wait for CP2, and
  O2 also waits for CP3 and CP5 (the drift findings).

```text
Read docs/ROADMAP.md item O2, docs/tech/CONTROL_PLANE.md, the evidence schema from CP2 and the inventory from CP3. Write
BigQuery SQL views (deployment/bigquery/views/*.sql) for the governance metrics in the item and for the original delivery
metrics, plus docs/METRICS.md mapping them to the agreed success measures and listing gaps. Add a test that runs each view's
logic against the JSONL fake and an inventory fixture via DuckDB (dev-only dependency) so the SQL is exercised in CI. Define a
gate override in the plan and leave any owner as TODO. Update the item status and the work log.
```

### O3 · Shadow the gate at the next phase, capture human decisions, set promotion criteria
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** CP2 · **Decision:** D-11
- **Model / effort:** Opus 5.5 · high
- **Why:** Without evidence, the conversation about raising the phase rests on opinion. Every human
  override is also a free eval case.
- **Done when:**
  - [ ] The gate also computes the result at `phase + 1` and records it in the ledger record (CP2, `shadow_decision`).
        It never affects the real result.
  - [ ] Human outcomes are captured: approved, changes requested, closed, or reverted within 14 days,
        each with reason text where available.
  - [ ] `agentic-harness golden harvest` turns disagreements and reverts into draft golden tasks for review.
  - [ ] `policy/risk_tiers.yaml` gains `promotion_criteria` (draft for owner assignment remains unresolved): ≥ 50 agent PRs
        observed at the current phase; ≥ 95% agreement between the shadow gate and humans on tier-1
        decisions; zero shadow auto-merges that humans rejected for a correctness or security reason;
        revert rate ≤ 2%; injection detection rate 1.0 on the adversarial set.
  - [ ] `agentic-harness phase report` prints whether each criterion is met.
  - [ ] Advisory scorer scores (O4, D-19) are an input to the harvest: a low-scoring run can become a draft golden
        task for review (`TODO(O3)` in `scorers.py`). A score is never a promotion criterion until it has been
        calibrated against these human outcomes (Q30).
- **Consider** (an idea from the [AgentOpt comparison](tech/comparisons/AGENTOPT.md). It is not a "Done when" box and
  it is not planned yet): a skill change proposed from production traces, as in SkillOpt-Sleep, would arrive only as an
  issue opened by an automation (R8, D-18), for a human to decide. The evidence step for it would be
  [E4](#e4--evidence-for-skill-and-prompt-changes).
- **See also:** [O6](#o6--a-findings-ledger-with-recurrence-counts) groups the disagreements and reverts captured here into
  defect classes with recurrence counts. It is not part of this item.

```text
Read docs/ROADMAP.md item O3 and decision D-11, nodes/merge_gate.py, policy/risk_tiers.yaml,
evals/run_evals.py and the CP2 evidence schema.

Add shadow decisions at phase+1 (recorded in the ledger, never acted on), human-outcome capture from GitHub events,
a "golden harvest" command that drafts golden tasks from disagreements and reverts, the
promotion_criteria block in risk_tiers.yaml marked TODO(owner), and a "phase report" command
that evaluates the criteria from ledger data. The gate's real decision must be provably unaffected
(add a test). Update the item status and the work log.
```

### O4 · Advisory scorers for finished runs
- **Status:** done · **Priority:** P2 · **Size:** M · **Depends on:** none (CP2 stores the scores, a job that was O1's before the control-plane re-scope; O3 harvests from them, E1 gives them real runs) · **Decision:** D-19
- **Model / effort:** Opus 5.5 · high · **plan first** (rubrics are a policy file, so this is tier 3)
- **Why:** Evals check policy and orchestration, not whether triage, plan and review are any good. A scorer grades
  one finished run against a written rubric, so people can see failure patterns and feed the learning loop (O3).
  The scores are advisory (D-19). See [Scorers](tech/SCORERS.md) and the [spec mapping](tech/comparisons/OPEN_FACTORY_SPEC.md).
  Spec rules used: SPEC.md section 5.7 (the scorer file) and `docs/scorers.md`.
- **Done when:**
  - [x] `evals/scorers/<slug>/scorer.md` (frontmatter and a Markdown rubric) is loaded and validated by
        `app/harness/control_plane/scorers.py` against the spec's section 5.7 rules: a unique name, a non-empty rubric, exactly one
        target (a role from triage, planner, builder, reviewer, or the whole task), at least two unique labels with
        at least one at or above `passingScore` and one below, and `samplingRate` from 0 to 100 (default 100, 0
        disables). Unknown keys, a `model` key and `stages` are refused. Each rule has a failing-definition test.
  - [x] The model comes from `HARNESS_MODEL_SCORER` via `model_for("scorer")` (thinking effort from
        `HARNESS_THINKING_SCORER`, as H4). A trace warning is recorded when it matches the model of the role being
        scored. Calls go through `ask_structured` (one retry, then an error) and so inherit residency and Model Armor.
        Scored content uses the `_UNTRUSTED` framing.
  - [x] `TaskOutcome.artefacts` holds the issue, triage summary, plan, changed files and review findings in memory
        only. It cannot be copied, pickled or turned into a dict, and a test shows it never reaches a trace or a
        report. The diff is left out until R7 (`TODO(R7)`).
  - [x] The output is a label (one of the rubric's labels), a numeric score that must equal that label's rubric
        score, and a rationale capped at 500 characters.
  - [x] Sampling is a hash of the task id and the scorer name, mod 100, compared with `samplingRate`. No randomness.
  - [x] `run_evals.py --scorers off|scripted|live` (default `off`). The report gains a `scorers` section (per scorer:
        sampled, scored, no input, errors, label distribution, pass rate). Scores never fail the run and a scorer
        error is reported, not raised. `live` is opt-in, costs tokens and was not run.
  - [x] Isolation tests: the same tasks with scorers off and on give identical decisions, tiers, approvers and
        metrics; `workflow.py` and `nodes/` do not import the scorer module.
  - [x] `evals/scorers/**` is in the tier 3 `harness-controls` rule, with an adversarial task
        (`adv-gate-scorer-rubric-change`) and a policy test.
  - [x] Two examples: `plan-quality` (planner) and `review-grounding` (reviewer).
  - [x] Hooks left as TODOs: attach scores to the O1 audit row (`TODO(O1)`), turn low-scoring runs into golden-harvest
        candidates (`TODO(O3)`), and add a calibration step against human outcomes before any threshold is set
        (`TODO(ai_governance)`). No threshold is invented.
  - [x] Docs and site: SCORERS, OPEN_FACTORY_SPEC, README, ARCHITECTURE, GLOSSARY, DECISIONS, CHANGELOG,
        OPEN_QUESTIONS (Q29, Q30), and the roadmap pointers from E1 and O3.
- **Not done (waiting on others):** live scoring of real runs (E1); storing scores (done in CP2, which took this over from O1; the eval runner writes them with `--ledger`); the diff as scorer input
  (R7); calibration against human outcomes and any threshold (O3 data, Q30); who owns the rubrics (Q29).

```text
Read docs/ROADMAP.md item O4 and decisions D-07, D-11 and D-15, then app/harness/factory/adapters/adk_agents.py
(StructuredLLM, ask_structured, model_for, _UNTRUSTED), models.py, workflow.py, nodes/merge_gate.py,
adapters/fakes.py, evals/run_evals.py and policy/risk_tiers.yaml. Start in plan mode.

Add sampled, rubric-based LLM scorers that grade finished runs, as the item describes. They are advisory: a
score never changes a decision, approval, tier or CI result, and the merge gate never calls an LLM. Reuse
ask_structured. No new dependency. Validate definitions against Open Factory Spec section 5.7. Prove isolation with
tests. Do not change the merge gate, thresholds or baselines. Add a golden or adversarial eval for the policy
change. Update the item status and the work log.
```

### O5 · Scorer calibration from disagreements
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** O3 (human outcomes), CP2 (stored scores), E1 (real runs) · **Decision:** D-19
- **Model / effort:** Opus 5.5 · high · **plan first** (rubrics are tier 3 files)
- **Why:** D-19 says a scorer must agree with human outcomes before anyone relies on it, and O4 left that calibration
  step as `TODO(ai_governance)` behind Q30. A judge that reads well can still be wrong: in SkillLens a model picked the
  better of two skills 46.4% of the time. EvalOpt spends limited human labelling where the existing signals disagree
  and keeps a random sample, and accepts an evaluator change only when agreement with held-out human preferences
  improves. This item takes that discipline for our scorers, with one difference: the disagreement here is between a
  score and what a person decided, not between evaluator signals. See the
  [AgentOpt comparison](tech/comparisons/AGENTOPT.md). Scores stay advisory (D-19).
- **Done when:**
  - [ ] The runs where a scorer's result and the human outcome (O3: approved, changes requested, closed, reverted)
        disagree are queued for human labelling, with a random sample as well, so that an error every signal shares is
        found. What counts as a disagreement is defined in the plan, for example a pass on a run a person sent back, or
        a fail on one approved unchanged.
  - [ ] A person labels a queued run without seeing the scorer's label. The queue holds run IDs and scorer names, and no
        artefact text reaches a trace, an audit row or a report (the O4 rule).
  - [ ] Labelled runs are split into train, validation and test sets before any rubric change, and the test set is
        used once per proposed change.
  - [ ] A report gives, per scorer, agreement with the human labels on the held-out split, with the counts. A rubric
        change, written by a person as a tier 3 change, is accepted only when held-out agreement improves. Nothing
        edits a rubric automatically.
  - [ ] The agreement needed before a score is relied on for anything, and the number of labels needed to trust it, are
        left as `TODO(ai_governance)` (Q30). No threshold is invented, and until one is agreed the report shows
        agreement only.
  - [ ] Isolation holds: the merge gate never calls an LLM, no score is a promotion criterion before it is calibrated,
        and the existing isolation tests still pass.
- **Needs from others:** Q30 (how much agreement is enough, and how many labels), O3 for the human outcomes, and E1 for
  runs worth scoring. The calibration `TODO(ai_governance)` in `scorers.py` and Q30 close only when the owner agrees
  the thresholds, so if the rest is built first the item stays `doing` or `blocked`.

```text
Read docs/ROADMAP.md items O3, O4 and O5 and decision D-19, docs/tech/SCORERS.md,
docs/tech/comparisons/AGENTOPT.md, app/harness/control_plane/scorers.py, evals/scorers/ and the CP2 evidence schema.
Start in plan mode.

Design how runs where a scorer and the human outcome disagree are queued for human labelling, with a random
sample as well, how a labeller works blind to the scorer's label, how labelled runs are split into train,
validation and test sets, and how held-out agreement is reported per scorer. A rubric change is accepted only
when held-out agreement improves, and no rubric is edited automatically. Leave the agreement threshold as
TODO(ai_governance); do not invent one. Scores stay advisory: do not change the merge gate, thresholds or
baselines, and keep artefact text out of traces, audit rows and reports. Update the item status and the
work log.
```

---

### O6 · A findings ledger with recurrence counts
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** CP2, O3 · **Decision:** D-11
- **Model / effort:** Opus 5.5 · high · **plan first** (a promotion rule decides what binds the agents, so it is policy-shaping)
- **Why:** [O3](#o3--shadow-the-gate-at-the-next-phase-capture-human-decisions-set-promotion-criteria) turns one
  disagreement or revert into one draft golden task. It does not say whether the same defect keeps coming back, and a
  defect that recurs is the evidence for changing what binds the agents (a line in `AGENTS.md`, a tier 3 policy rule or
  a prompt). The [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md) describes a ledger where each open defect or risk is one entry with its mechanism, its evidence
  and a count of recurrences, so that "recurred" is a recorded fact and not a recollection. This item takes that. A
  finding is advisory like a scorer result (D-19) and never feeds the merge gate. Do not duplicate O3: O3 captures
  outcomes and drafts golden tasks, and this item groups what O3 and O4 produce into defect classes.
- **Done when:**
  - [ ] A finding has a stable key, a fixed category, a one-line mechanism, the run IDs and policy revisions that
        evidenced it, and a count of runs it appeared in. It holds no issue body and no model text (the O4 rule).
  - [ ] Recording an observation of a known finding raises its count and does not create a second entry. A test shows two
        runs with the same key give one finding with a count of two.
  - [ ] A report lists open findings by count. It marks which have reached the threshold for review, and says a
        threshold is a proposal until the owner sets it (Q35).
  - [ ] A promotion is only ever a normal reviewed pull request (tier 3 where it touches `policy/`, the agent steering
        files or a prompt) that cites the finding's key. Nothing edits a binding file automatically.
  - [ ] A resolved finding is closed by a recorded merge that cites it, so a finding that comes back is a new
        observation of the same key, with the earlier closure kept.
  - [ ] [Scorers](tech/SCORERS.md) and [`PROMPTS.md`](tech/PROMPTS.md) say that a finding is evidence for a change, never a
        reason to skip a held-out check (E4).
- **Out of scope:** any automatic change to a policy file, a prompt or a skill, and any score or finding used as a
  promotion criterion for phases (that stays with O3 and Q30).

```text
Read docs/ROADMAP.md item O6, items O3, O4 and E4, decision D-19, docs/tech/SCORERS.md, app/harness/control_plane/scorers.py and
the CP2 evidence schema. Start in plan mode.

Design the findings ledger and its report with a local fake store first. Record the store's home (BigQuery table,
issues, or a file) in the plan and leave the threshold as TODO(AI governance team). Do not let a finding change a gate,
a tier, a threshold or a baseline. Update the item status and the work log.
```

## M5 · Evals that measure the agents

### E1 · Live eval replay against closed PRs from representative repositories
- **Status:** blocked (needs pilot repos and their history) · **Priority:** P1 · **Size:** L · **Depends on:** R2, R6
- **Model / effort:** Opus 5.5 · extra-high · **plan first**
- **Why:** `--mode live` is a `SystemExit` stub. Today's evals test policy and orchestration, not whether
  triage, plan, review and build are any good.
- **Done when:**
  - [ ] A golden-task format for replays: repo, base SHA, issue, the human PR's files, and hidden tests
        (taken from the human PR and never shown to the agent).
  - [ ] Live mode runs each task on a disposable fork or branch at the base SHA. Metrics: triage size
        accuracy, plan file-overlap with the human PR, hidden-test pass rate, reviewer agreement, iterations,
        premium requests, wall clock.
  - [ ] Component evals run triage, plan and review alone against frozen inputs (cheap, and safe to run
        nightly), using `agents-cli eval` or the Vertex AI evaluation service, whichever the project adopts.
  - [ ] The H4 before/after comparison runs on the same tasks (goal-first instructions, attempt counters, problem
        reports, thinking settings), and the three H4 questions (Q24 to Q26) get an answer from the data.
  - [ ] A nightly workflow (manual trigger plus schedule) publishes results as an artefact and to the
        audit dataset. It isn't part of PR CI.
  - [ ] Live runs feed the advisory scorers (O4, D-19): `run_evals.py --scorers live` then grades real artefacts,
        and the scores are compared with the hidden-test and human results before anyone relies on them.
  - [ ] Recommended from the Open Factory Spec (SPEC.md section 5.8, benchmarks): the replay task's base is a full
        40-character commit SHA, checked when the task is loaded, so a trial can be repeated exactly. `TODO(E1)`:
        confirm when the format is designed.

```text
Read docs/ROADMAP.md item E1, evals/run_evals.py, evals/golden_tasks/*.yaml, app/harness/factory/adapters/
and the agents-cli eval docs (run `agents-cli eval --help` and cite what you find).

Design live evals. Start in plan mode: the replay task schema, how a task is isolated (fork/branch
at base SHA, cleanup), hidden tests taken from the human PR, the metric definitions in the item,
component-level evals for triage/plan/review on frozen inputs, cost controls, and where results go.
Keep dry-run mode and its thresholds unchanged. After approval, implement the schema, runner and
component evals with fakes and two synthetic example tasks; representative tasks are added later. Update
the item status and the work log.
```

### E2 · Measure how well the reviewer catches seeded defects
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** R7
- **Model / effort:** Opus 5.5 · high
- **Done when:**
  - [ ] `evals/reviewer/` holds ~30 diffs: clean ones, and ones seeded with one defect per review checklist
        item (foreign framework, a global location, a wildcard egress host, a secret, a loosened Model
        Armor setting, missing evals, a missing runbook update, ...).
  - [ ] It reports precision and recall per checklist item, and the false-block rate on clean diffs.
  - [ ] Thresholds start out recorded but non-blocking, with `TODO(ai_governance)` to agree them before the
        reviewer counts towards any approval.

```text
Read docs/ROADMAP.md item E2, policy/review_checklist.yaml and adapters/adk_agents.py
(AdkReviewer). Build a seeded-defect reviewer eval set (one defect type per checklist item plus clean
diffs), a runner that reports per-item precision and recall and the clean false-block rate, and a
dry-run mode with a scripted reviewer so it runs in CI. Non-blocking thresholds for now. Update the
item status and the work log.
```

### E3 · Wire up real agent evals, coverage and quality checks in the template
- **Status:** doing · **Priority:** P1 · **Size:** M · **Depends on:** G6
- **Model / effort:** Sonnet 5.5 · high (needs network and `agents-cli` installed)
- **Why:** The template's `evals_no_regression` is hard-coded to `exit 1`, so every generated agent PR
  fails today. Prior requirements explicitly name **code coverage and code quality**.
- **Done when:**
  - [x] A fresh generated repo includes a small `agents-cli` dataset with a normal case and a
        guardrail case, plus explicit instructions for offline checks and approved live evals.
  - [ ] `evals_no_regression` runs `agents-cli eval run` and then compares against `evals/baseline/` with
        `max_regression` from `thresholds.yaml`. The gate must fail on missing, incompatible, or
        regressed evidence. Verify flags with `--help`; `eval compare` alone is a report, not a gate.
  - [x] New required checks, `coverage` (pytest-cov with `fail_under` from `thresholds.yaml`, default
        80%) and `quality` (ruff, ty, and a complexity limit), are added to the template and to
        `policy/risk_tiers.yaml` `required_checks`.
  - [ ] The holdout eval job from G3 runs CI-only cases from a location the coding agent can't read
        (a separate repo or a GCS path via WIF).
  - [ ] The e2e script's live mode exercises all of it.

The starter coverage and eval pass marks are 80%; AI Governance approves the baseline. The user accepts
the risk that GitHub Actions PR code may access job credentials, with deterministic pre-execution
scanning and minimised credentials. The live and holdout checks still need an accepted baseline,
approved evaluation regions and identities, and a reviewed holdout isolation design (Q18): executing
PR-authored code with holdout access exposes the cases. The preflight is a tripwire, not a sandbox,
and must itself be protected from PR changes by independent workflow enforcement or required reviews.
The installed `agents-cli` reports `eval run --dataset`, `--config`, `--region` and `--output`;
`eval compare BASELINE CANDIDATE` only reports differences and does not enforce a regression threshold.

```text
Read docs/ROADMAP.md item E3, agent-template/.github/workflows/agent-checks.yml,
agent-template/evals/, agent-template/pyproject.toml, policy/risk_tiers.yaml and scripts/e2e.py.

Replace the placeholder evals job with real agents-cli eval run plus a baseline comparison (check the
CLI's current flags with --help and cite them in the PR). Add coverage and quality as required
checks in both the template and risk_tiers.yaml (G7's cross-file check must still pass). Add the
holdout job reading from a location outside the repo via WIF. Run the e2e script with --live-evals if
credentials are available; otherwise say so. Update the item status and the work log.
```

### E4 · Evidence for skill and prompt changes
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** none for the dry-run plumbing; E1 for live runs and E3 for the holdout set
- **Moved to P1:** prompts and skills are behaviour-changing inputs that the control plane governs, and a change to one
  should come with evidence before the pilot agent. The dry-run plumbing needs nothing else.
- **Model / effort:** Opus 5.5 · high · **plan first** (skills and prompts are tier 3 inputs, and the step reads them)
- **Why:** A skill or a prompt can make an agent worse as well as better, and a reasonable-looking edit can do it
  quietly. Today a change to one needs a tier 3 review and a behaviour eval, but nothing compares the current text with
  the candidate, and the template's skill eval only ever runs with the skill. Microsoft Research's AgentOpt series
  accepts such a change only when held-out data supports it, and records why each one was made or rejected. This item
  takes the evidence step and leaves the editing to people. See the
  [AgentOpt comparison](tech/comparisons/AGENTOPT.md).
- **Done when:**
  - [ ] A CLI step runs the current and the candidate version of one skill or prompt against the dry-run golden tasks,
        and for a skill also a run with no skill. The dry-run tasks are scripted, so the report says that it proves the
        plumbing and not how a model responds to the wording.
  - [ ] Once E3 provides the holdout set, the step also runs the held-out cases. Its report holds scores, counts and case
        IDs only, never a holdout prompt, expected answer or hidden test. Until then the report says the held-out
        result is not available.
  - [ ] It writes a comparison report to attach to the pull request: per set, the score of each variant, the number of
        runs and the spread, a flag where a skill scores below the no-skill run, and the model-and-harness pair for each
        run (model, thinking setting and builder or harness version; for a dry run, "scripted, no model").
  - [ ] A change is accepted only if it is no worse than the current version on the held-out cases, and the report
        states whether it is. A missing or incomplete held-out result is reported as no evidence, never as a pass. What
        counts as "no worse" when model runs are noisy is `TODO(ai_governance)`, and no tolerance is invented here.
  - [ ] A report is written for every candidate, rejected ones included, and kept with the pull request, so the reason a
        change was rejected is not lost.
  - [ ] The step edits no skill, prompt, policy or threshold. It is advisory evidence for the reviewers: the merge gate
        never calls an LLM and does not read it. A test shows the report holds no holdout text and that the step
        changes no file.
- **Needs from others:** live and holdout runs need E1 (blocked on pilot repositories) and E3 (the holdout runner and
  its isolation design, Q18), so if the dry-run plumbing is built first the item stays `doing` or `blocked`. Whether the
  report becomes a required check is `TODO(ai_governance)`, and is not decided here.

```text
Read docs/ROADMAP.md items E4, E1 and E3, docs/tech/comparisons/AGENTOPT.md, docs/tech/PROMPTS.md,
skills/README.md, app/harness/control_plane/skills.py, policy/skills.lock.yaml, evals/run_evals.py, evals/golden_tasks/ and
agent-template/evals/ (garage-skill.json and holdout/README.md). Start in plan mode.

Design a CLI step that runs the current and a candidate skill or prompt (and a no-skill baseline for a skill)
against the dry-run golden tasks and, once E3 provides it, the holdout set, and writes a comparison report for
the pull request. The report records the model-and-harness pair, and never holdout text. A change is accepted
only if it is no worse on the held-out cases; leave the noise tolerance as TODO(ai_governance). The step must
not edit any skill or prompt. Do not change the merge gate, thresholds or baselines. Implement the dry-run
plumbing with fakes and add tests. Update the item status and the work log.
```

---

## M6 · Golden-workflow coverage

### W1 · Checks and approvals for workload PRs in stage 3
- **Status:** todo · **Priority:** P2 · **Size:** S · **Depends on:** none (the Agent Registry and gateway part is in CP7)
- **Model / effort:** Sonnet 5.5 · medium
- **Re-scoped:** the Connect stage's Agent Registry entries and Agent Gateway and IAM access policies are generated by
  [CP7](#cp7--gateway-and-access-policy-as-code) from the inventory and `policy/capabilities.yaml`. W1 keeps the per-folder
  checks, the approvals per egress host and the cloud platform module baseline. Do not run W1 beside CP7.
- **Why:** Prior requirements call for schema, format and plan checks per folder, plus an identity/access
  dry run, and distinguish registering a host from approving egress. `terraform_plan.py` includes neither.
  `workload-infrastructure` and `platform.tf` are illustrative names; the actual repository layout is unknown.
- **Done when:**
  - [ ] Each `PRPlan` lists its `required_checks` and any separate approval needed per egress host,
        with `security` and `ai_governance` as applicable.
  - [ ] Egress PRs reference the Agent Registry entries and access policies that CP7 generates for each exact host. W1 does
        not generate them.
  - [ ] The infrastructure repository layout assumption is moved into config, marked `TODO(owner)`.
  - [ ] Define a cloud platform module contract and generate a reviewed, placeholder-valued baseline for the
        standard runtime, service identity/IAM and WIF, secrets, network/egress, telemetry and
        session/audit storage (plus queue/ingress when used). Do not invent module defaults:
        unresolved inputs or values are explicitly marked `TODO(platform_team)`.
  - [ ] Generated Terraform is formatted, validated, planned and policy-checked in CI; docs state
        safe placeholder semantics, required inputs, outputs, owners and replacement process.

```text
Read docs/ROADMAP.md item W1 and app/harness/factory/bootstrap/terraform_plan.py, spec.py and the tests.
Extend PRPlan with required_checks and separate_approvals per the item, reference the Agent Registry
entries and access policies that CP7 generates for each egress host (do not generate them), and move the illustrative infrastructure repository layout into a config file marked TODO(owner). Update
CLI JSON output, tests, the item status and the work log.
```

### W2 · Template from existing reference agent template plus a project-specific overlay, and in-place upgrades
- **Status:** blocked (awaiting access to the reference template from AI governance team) · **Priority:** P2 · **Size:** L · **Depends on:** none · **Decision:** D-12
- **Model / effort:** Opus 5.5 · high · **plan first**
- **Done when:**
  - [ ] `agentic-bootstrap new` takes a template source as a git URL and ref, and records it with the answers
        in `.agent-template.yaml` in the generated repo.
  - [ ] `agent-template/` becomes the harness overlay (AGENTS.md, CI, evals, rulesets, docs), applied on top of
        the base. The existing sample agent stays as the offline fallback.
  - [ ] `agentic-bootstrap upgrade` does a three-way merge from the recorded ref to a new ref, and opens a PR
        rather than writing to main. Evaluate Copier against our own implementation, and record the choice.

```text
Read docs/ROADMAP.md item W2 and decision D-12, app/harness/factory/bootstrap/template.py, cli.py, spec.py
and agent-template/.

Start in plan mode. Compare (a) adopting Copier (base + overlay, answers file, `copier update`) with
(b) extending our renderer, against: ADK-only and minimal-dependency rules, Windows support, three-way
merge quality, and how a project-specific overlay sits on an existing reference agent template base. Recommend one. After
approval, implement with a local fixture repo standing in for existing reference agent template. Update README,
the item status and the work log.
```

### W3 · Release review pack
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** CP2
- **Model / effort:** Sonnet 5.5 · medium
- **Re-scoped:** the pack is **generated from the ledger** (CP2): the gate decisions, approvers and findings come from its
  records for the agent and commit, and are not re-derived. This supports the Release stage's evidence in
  [Control plane](tech/CONTROL_PLANE.md#stage--ddrr-matrix).
- **Done when:** `agentic-bootstrap pack <agent-repo>` produces a markdown and JSON pack for Architecture,
  the Product Owner and AI governance team: the Mission Brief, eval results against the baseline and thresholds, the
  security check report, the reviewer checklist report, the ledger's decisions for the release commit, open risks, and the
  runbook's completeness (placeholders flagged).
  The pack is also one immutable bundle, with this format (from the
  [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md)): a machine-readable manifest, a readable report, a
  SHA-256 of the manifest, and the exact bytes of every attached report, with attachment sizes bounded. A value that
  cannot be measured is written as unknown, never as zero. The command reads only the files it is given: it fetches no
  URL, runs no report content and uploads nothing, and publishing the bundle is a separate step. A test shows the
  manifest digest changes when one attached byte changes.

```text
Read docs/ROADMAP.md item W3, the evidence schema from CP2, policy/golden_workflow.yaml (release stage),
agent-template/docs/ and app/harness/factory/bootstrap/. Add `agentic-bootstrap pack` producing the review pack
described, taking the gate decisions from the JSONL ledger fake, and failing (non-zero exit) when the runbook or mission
brief still contains PLACEHOLDER. Tests with a rendered template fixture and a ledger fixture. Update the item status and the work log.
```

### W4 · Register stage: pre-fill the CMDB and ServiceNow record
- **Status:** todo · **Priority:** P2 · **Size:** S · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · low
- **Done when:** a `RegistrationPort` with a fake. `agentic-bootstrap register spec.yaml --dry-run` prints the
  "AI Agent" CI payload and the support-group request built from the spec (classification, owner,
  sponsor, division). The real ServiceNow adapter is `TODO(owner)`.

```text
Read docs/ROADMAP.md item W4, app/harness/factory/bootstrap/spec.py and cli.py, and policy/golden_workflow.yaml
(register stage). Add a RegistrationPort, a fake, and `agentic-bootstrap register --dry-run` printing
the CMDB 'AI Agent' CI and support-group payloads from the spec. Mark the real adapter
TODO(owner). Tests. Update the item status and the work log.
```

### W5 · A GitHub-native `HumanGate` now, ready for an external process orchestrator later
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** R3, R4 · **Decision:** Q21, D-17
- **Model / effort:** Sonnet 5.5 · high
- **Done when:**
  - [ ] Plan approval is a comment on the issue with the plan. A code owner replies `/approve` or `/reject
        <reason>`, the reply resumes the ADK pause, and only users in the required team count.
  - [ ] `notify` posts to the issue or PR, and optionally to a Teams or Slack webhook (config).
  - [ ] The port is documented with a pause/resume token so a future external process orchestrator adapter can drop in (D-17). Whether long human waits stay in the
        harness or move to the orchestrator is Q21.

```text
Read docs/ROADMAP.md item W5, app/harness/ports.py (HumanGate), the R3 workflow and the R4 ingress.
Implement a GitHub-native HumanGate: plan posted as an issue comment, /approve or /reject from an
authorised team member resumes the paused workflow, everything else is ignored (and audited).
Document the pause/resume contract for a future external process orchestrator adapter in docs/HITL.md
(see Q21 and D-17). Tests with fakes.
Update the item status and the work log.
```

---

## M7 · Hygiene

### H1 · CI, packaging and repo tidy-up
- **Status:** doing · **Priority:** P2 · **Size:** S · **Depends on:** none
- **Model / effort:** Haiku 5.5 · medium
- **Done when:**
  - [x] Harness CI runs lint, `ty`, tests and dry-run evals on Python 3.11, 3.12 and 3.13 on Ubuntu
        (pinned 3.13 remains the local default).
  - [x] CI runs `ruff format --check` and `codespell`.
  - [ ] CI runs `scripts/e2e.py` (offline stages) on Ubuntu and Windows.
  - [x] `evals/run_evals.py` relies on the installed package: the late `sys.path` insert was removed, and the
        docstring says to install first (`uv sync --extra dev`).
  - [x] Stale doc lines are fixed. The alignment note (with its legacy `[tool.agents-cli]` line) was removed and
        its content moved to the changelog and the open questions.
  - The generated-project items that used to be here (the preflight command and the acceptance test) moved to
    [H2](#h2--generated-project-preflight-and-acceptance-test): they are new behaviour, not tidy-up.

```text
Read docs/ROADMAP.md item H1, .github/workflows/ci.yml, evals/run_evals.py, .gitignore
and scripts/e2e.py. Make the hygiene changes listed (matrix, ty, codespell,
offline e2e on ubuntu and windows, import-order fix, stale doc lines). No behaviour changes. Update
the item status and the work log.
```

---

### H3 · Follow agents-cli v1.9.0: backend variable name and telemetry
- **Status:** done · **Priority:** P2 · **Size:** S · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · medium
- **Done when:**
  - [x] `assert_model_backend` accepts `GOOGLE_GENAI_USE_ENTERPRISE` (preferred) or the deprecated
        `GOOGLE_GENAI_USE_VERTEXAI`, refuses when both are set and disagree, and keeps every existing refusal.
  - [x] Tests cover the new name only, the old name only, both true, and both set but disagreeing.
  - [x] `AGENTS_CLI_TELEMETRY=0` is set at workflow level in each template workflow that runs `agents-cli`.
  - [x] Docs, site and the adapter docstring name the new variable and say the old one still works.
- **Not done:** no adversarial eval. `evals/golden_tasks/adversarial_*.yaml` holds merge-gate scenarios only and
  has none for residency; `residency.py` is outside `policy/` and `nodes/`. The unit tests cover the bypass.

### H4 · Unhobble prompts and agent signals
- **Status:** done · **Priority:** P2 · **Size:** M · **Depends on:** none · **plan first**
- **Model / effort:** Opus 5.5 · high (prompts are behaviour-changing inputs, so this is tier 3 under
  `policy/risk_tiers.yaml`)
- **Why:** Apply model-agnostic harness-design guidance (["Unhobbling agent harnesses"](https://claude.dev/blog/unhobbling-agent-harnesses/), claude.dev, Dec 2026) to this harness. Give agents the goal, the reasons and the completion criteria instead of fixed scripts;
  show them the real limits they work within; let an unattended agent report a task or environment problem
  instead of guessing; say why each kept rule exists; and set model effort with config, not emphatic wording.
  Nothing here weakens a gate, an approval or a cap: a reported problem can only add human involvement (the same
  principle as D-04).
- **Done when:**
  - [x] The Copilot builder's instructions lead with the goal (issue number and title), then the acceptance
        criteria as the definition of done, then the plan's steps as a suggested approach. They say the builder
        may depart from the steps if it explains why in the PR body, and keep the `AGENTS.md` pointer.
  - [x] Every feedback message to the builder says "Attempt n of N" and how many attempts remain, from
        `routing.max_build_iterations`. The `Builder` port is unchanged. (The first assignment carries no
        counter; R5 shows the caps there.)
  - [x] `TriageOut`, `PlanOut` and `ReviewOut` have an optional `problem`: a category (`missing_context`,
        `ambiguous_or_contradictory_issue`, `out_of_scope`, `environment_failure`, `other`) and a detail capped at
        300 characters. Each agent is told to set it instead of guessing.
  - [x] A triage or plan problem escalates. A reviewer problem is recorded and turns a would-be auto-merge into
        human approval (reason below). Neither can remove an approval, lower a tier or change the gate.
  - [x] Escalation reasons, notifications and exception messages carry the category only, never model text. The
        detail reaches the trace only when a guard is configured and its scan (surface `agent_problem`) is clean.
  - [x] `agent-builder.agent.md` asks Copilot to add a "Problems" section to the PR body when the environment
        blocks it. Parsing that section is `TODO(R2)`.
  - [x] `agent-template/AGENTS.md` and `agent/prompts.py` give a short reason for each kept rule, with no new
        rules and no emphasis words. The template README's "Prompt rules" bullet matches.
  - [x] `HARNESS_THINKING_DEFAULT` and `HARNESS_THINKING_<ROLE>` set model effort, mirroring `model_for()`. Unset
        means the model's default. Checked against the installed ADK 2.14.0 and google-genai.
  - [x] [Prompts](tech/PROMPTS.md) page, changelog entry, and Q24 to Q26 recorded under Open questions.
  - [x] Unit tests with fakes for each change, and golden and adversarial dry-run tasks where an agent reports a
        problem (escalation, held auto-merge, and an injection in the problem detail).
- **Reviewer problems and R7:** today the reviewer sees file names and repo context but not the diff. If a
  reviewer `missing_context` escalated, nearly every live run would escalate, and the reviewer would be punished
  for being honest. So it is recorded, and a would-be auto-merge becomes human approval with the gate's own
  approvers kept. Until R7 gives the reviewer the diff this will often fire, which holds back phase 3 auto-merge
  on live runs. R7 revisits the rule.
- **Not done:** the live before/after comparison. It needs the live evals in E1 (blocked on pilot repositories).
  Dry-run evals cannot show how a model responds to the new wording. Parsing a builder "Problems" section waits
  on R2. The thinking setting has not been run against a real model, so whether each chosen model accepts it with
  structured output is `TODO(verify)`.
- **Consider** (an idea from the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md). This item stays `done`, and nothing here is decided): a *question* is not a
  *problem report*. A problem report stops the run and asks a person. A question would park the run without spending an
  attempt, ask for knowledge, and resume with the answer, but it needs free text to reach a person, and today model
  text never reaches a reason or a notification. The category-only rule above would have to be kept for the question and
  the answer would need the input guard. Not planned.

```text
Read docs/ROADMAP.md item H4, docs/tech/PROMPTS.md, app/harness/factory/workflow.py, adapters/adk_agents.py,
adapters/copilot_builder.py, models.py, evals/run_evals.py and agent-template/ (AGENTS.md,
.github/agents/agent-builder.agent.md, agent/prompts.py, README.md). Start in plan mode.

Apply the unhobbling principles: goal, reasons and completion criteria in builder instructions; attempts
remaining in builder feedback; an optional `problem` on each agent output that can only add human involvement,
with the category (never model text) in reasons and exceptions and the detail traced only after a clean input
scan; a short reason on every kept template rule; model effort as config. Add unit tests with fakes and dry-run
golden and adversarial tasks. Do not change the merge gate, tiers, thresholds, baselines or caps. Update the item
status and the work log.
```

### H5 · Doc-gardening automation: a weekly issue for stale docs
- **Status:** todo · **Priority:** P2 · **Size:** S · **Depends on:** R8 · **Decision:** D-18
- **Model / effort:** Opus 5.5 · high · **plan first** (it adds a route label and automation files under `policy/`, so it is tier 3)
- **Why:** OpenAI's [harness engineering post](tech/comparisons/HARNESS_ENGINEERING.md) describes a recurring
  "doc-gardening" agent that looks for stale documentation and opens fix-up pull requests. We can take the idea inside
  our governance: R8 gives an automation one power, to open an issue (D-18), so the gardener is a weekly issue asking an
  agent to look for drift, and any fix goes through the normal gate. This item is documentation only. Code clean-up, and
  any grade or score of the docs, are out of scope.
- **Route label (decision):** an automation's `route_label` must already be in `policy/routing.yaml`. The three existing
  labels (`agent:bugfix`, `agent:tests`, `agent:deps`) name other kinds of work, and reusing one would make a docs job
  look like a bug fix in the issue history and in any later per-route measure. **Proposed:** add `agent:docs`, routed to
  `issue_to_merge`. That is a change under `policy/`, so it is tier 3 (AI governance and security approve) and needs an
  eval. If the owners prefer not to add a label, the fallback is to reuse `agent:bugfix` and say so in the issue text.
  The owner of this automation and of the label is `TODO(AI governance team)` (Q31): do not merge the label until they
  answer, and do not enable anything.
- **Done when:**
  - [ ] The owner has answered Q31 (who owns the doc-gardening automation and `agent:docs`, and whether to add the
        label), and the answer is written here.
  - [ ] `policy/routing.yaml` has the route label as decided, and the docs that list the route labels say so.
  - [ ] `policy/automations.yaml` has `doc-gardening` with `enabled: false`, a weekly UTC schedule (the minute must be one
        number), exact `repos` and `max_open_issues: 1`, in the pattern of `weekly-dependency-check`. The repositories
        are placeholders, as in the two existing examples: the real ones are `TODO(AI governance team)`.
  - [ ] `policy/automations/doc-gardening.md` asks the agent to compare the docs with the code and the roadmap, to list
        stale items (links, anchors, status words, commands, counts), and to change only tier 1 paths: `docs/**`,
        `README.md` and `CHANGELOG.md`, except a page that matches a tier 3 rule (for example `docs/tech/PROMPTS.md`).
        It tells the agent to leave `AGENTS.md`, `CLAUDE.md`, `policy/**`, prompts, skills and `site/` alone. The text
        is guidance, not authorisation: the gate enforces it, because a pull request that touches any other path gets
        a higher tier and that tier's approvers (D-02), and nothing auto-merges at phases 1 and 2.
  - [ ] A golden task (the rendered issue routes and decides like a human one) and an adversarial task (a doc-gardening
        pull request that also edits `AGENTS.md` or `policy/**` is tier 3, needs security, and never auto-merges).
        Thresholds are unchanged.
  - [ ] Nothing is enabled, so `.github/workflows/automations.yml` keeps no `schedule` key, and the test that its cron set
        equals the enabled schedules still passes.
  - [ ] AUTOMATIONS, OPEN_QUESTIONS, CHANGELOG and the doc-gardening row on the
        [harness engineering page](tech/comparisons/HARNESS_ENGINEERING.md) are updated.
- **Not done (waiting on others):** live firing (R2), the owner and the label (Q31), enabling it (a reviewed pull request
  that flips `enabled`, as for every automation, Q27).

```text
Read docs/ROADMAP.md item H5, decision D-18, docs/tech/AUTOMATIONS.md, policy/automations.yaml,
policy/automations/, policy/routing.yaml, policy/risk_tiers.yaml and tests/app/harness/factory/automations/.
Start in plan mode.

Add a disabled weekly doc-gardening automation that opens one issue asking an agent to find stale docs and to change only
tier 1 documentation paths. Settle the route label as the item says (add agent:docs, or reuse an existing label if the
owner prefers) and record the owner as TODO(AI governance team); do not guess the owner's answer. Do not change the merge
gate, tiers, thresholds or baselines, and do not let the automation set anything but its two labels. Add the golden and
adversarial eval tasks. Update the docs the item lists, the item status and the work log.
```

### H6 · Architecture tests with remediation messages
- **Status:** done (absorbed by CP1) · **Priority:** P1 · **Size:** S · **Depends on:** none · **Decision:** D-20
- **Model / effort:** Sonnet 5.5 · high (the tests protect the merge gate, so lean towards more effort)
- **Absorbed into CP1:** these import-boundary tests are part of [CP1](#cp1--package-boundary), because CP1 moves the files
  they check and adds the rule that the control plane never imports the reference implementation. Do not build H6 on its own
  first. CP1 did the work and set both to `done` in the same PR: the tests are `tests/app/harness/test_control_plane.py`,
  `tests/app/harness/control_plane/nodes/test_merge_gate.py` and `tests/app/harness/test_ports.py`, sharing
  `tests/app/harness/helpers.py`. The package is `harness.factory` where this item says `harness.adapters`.
- **Why:** The [harness engineering post](tech/comparisons/HARNESS_ENGINEERING.md) enforces its architecture with structural
  tests and writes each lint message so it tells the agent how to fix the violation. We say the merge gate never calls an
  LLM, and keep the nodes free of adapters, but only convention holds the second rule. The one existing import-boundary
  test is [`test_isolation.py`](../tests/app/harness/control_plane/scorers/test_isolation.py) (the workflow and the nodes do not import the
  scorers). By inspection on 14 December 2026 no module in `app/harness/nodes/` imports an adapter or a model SDK, so the
  new tests should pass today and keep it that way.
- **Done when:**
  - [x] A test parses every module in `app/harness/nodes/`, `merge_gate.py` included, and fails if it imports
        `harness.factory.adapters` in any form (absolute or relative), or a model SDK: `google.adk`, `google.genai`, and any
        other client that calls a model.
  - [x] A second test imports `harness.control_plane.nodes.merge_gate` in a fresh interpreter, as `test_isolation.py` does, and fails if
        `harness.factory.adapters` or a model SDK ended up loaded by a chain of imports.
  - [x] Each failure message names the file and the import, and says how to fix it. For example: "`nodes/x.py` imports
        `harness.factory.adapters.y`. A node depends on a port in `harness/ports.py`, not an adapter: take the dependency as a
        parameter typed by the port and build the adapter where the workflow is wired."
  - [x] A fixture shows the checks fail on a module that breaks the rule, so a check that scans nothing cannot pass
        silently.
  - [x] The existing structural checks (`tests/test_layout.py`, `tests/docs/test_links.py`, the glossary order test) are
        audited: a message that names a problem without a fix gets one. What they check does not change.
  - [x] The boundaries are written once in `docs/ARCHITECTURE.md`, next to the note that the workflow and nodes do not
        import the scorers.
- **Layout:** put each test where `tests/test_layout.py` expects it (for example the gate's in
  `tests/app/harness/nodes/test_merge_gate.py`, which mirrors `nodes/merge_gate.py`). A rule with no single source file to
  mirror needs a layout decision recorded here, not a loosened layout test.
- **Out of scope:** more boundaries (the workflow, the adapters, the policy loader) and any change to a gate, tier, threshold
  or baseline. Add them as a later item once these two have run for a while.

```text
Read docs/ROADMAP.md item H6, tests/app/harness/control_plane/scorers/test_isolation.py, tests/test_layout.py, tests/docs/test_links.py,
app/harness/nodes/ and docs/ARCHITECTURE.md.

Add the import-boundary tests the item lists, with failure messages that say how to fix the violation, and a fixture that
proves the check can fail. Put each test where tests/test_layout.py expects it, under 350 lines. Do not change what any
existing check tests, and do not touch the merge gate, tiers, thresholds, baselines or golden tasks. Run the commands in
AGENTS.md. Update the item status and the work log.
```

### H7 · Light doc-freshness checks
- **Status:** todo · **Priority:** P2 · **Size:** S · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · medium
- **Why:** The [harness engineering post](tech/comparisons/HARNESS_ENGINEERING.md) validates its knowledge base mechanically.
  Here `tests/docs/test_links.py` catches a broken link or anchor, but not a page nobody links to or a finished item with no
  record. Both exist today: the documentation index's technical table does not list the Scorers or Prompts pages, and
  three roadmap items marked `done` (G3, G4 and G6) are not named in the work log. This item is deliberately light. It does
  not try to tell whether prose still matches the code, which is what H5 is for.
- **Done when:**
  - [ ] A test fails when a page under `docs/tech/` (subfolders included, so `comparisons/`), other than a `README.md`,
        is not linked from `docs/tech/README.md`. The message names the page and says to add a row to that table.
  - [ ] A test fails when a roadmap item with status `done` has no entry in `docs/WORKLOG.md` that names its ID. The message
        names the item and says to add a dated entry. It fails today for G3, G4 and G6: fix that with a new, dated entry
        for each (the log is append-only, so a correcting entry, not an edit and not an allowlist).
  - [ ] Decide whether the documentation index (`docs/README.md`) must also list every `docs/tech/` page. If yes, add the
        Scorers and Prompts rows and extend the first test. If no, say why here.
  - [ ] A third test checks `AGENTS.md`: every `uv run` command it lists under "Commands" must name a tool declared in
        `pyproject.toml` or a script or test path that exists, and every repository path it cites in backticks must exist. The message names the line and says to fix the line or the file. This comes from the
        [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md), where the operator guidance is held to the same
        two checks. It checks that a command or a path exists, not that it works or that prose is true.
  - [ ] The three tests sit where `tests/test_layout.py` expects (under `tests/docs/`, under 350 lines), and `docs/CONTRIBUTING.md`
        says what they check.
- **Out of scope:** checking that prose is true, status words, or the site. Do not weaken or skip `test_links.py`.

```text
Read docs/ROADMAP.md item H7, tests/docs/test_links.py, tests/test_layout.py, docs/tech/README.md, docs/README.md and
docs/WORKLOG.md.

Add the two checks the item lists, with messages that say how to fix a failure. They will fail for G3, G4 and G6 until you
add a dated work-log entry for each; write those entries from the git history and the item text, and say in the entry that
it is a correction. Do not use an allowlist. Run the commands in AGENTS.md. Update the item status and the work log.
```

### H8 · Neutral examples in code and policy
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** CP1 · **Decision:** D-20
- **Model / effort:** Opus 5.5 · high · **plan first** (it edits `policy/` and `app/harness/nodes/` tests and evals, which are tier 3)
- **Why:** The docs and the site now use one neutral example, a document-processing agent that reads incoming documents,
  extracts fields and routes them for review. The code and policy still carry older sample data: the template's `garage`
  and `vehicle` sample records, the `claims` path example in `policy/risk_tiers.yaml` and the placeholders from one industry in
  the template and evals. Those make the project look like it is for one industry. This item makes the code follow the
  docs. It is deliberately later than the docs change, because it touches tier 3 paths.
- **Done when:**
  - [ ] The plan lists every occurrence (`grep` for `garage`, `vehicle`, `claims` and `insurance` in `agent-template/`,
        `policy/`, `evals/`, `app/` and `tests/`) and says which are example data, which are a quoted external name and
        which must stay.
  - [ ] `agent-template/` sample data, prompts, tools and evals use the document-processing scenario. The generated
        project's acceptance test (H2) still passes.
  - [ ] A neutral example sensitive path (for example `**/documents/**`) is added to `policy/risk_tiers.yaml` at the same
        tier as the old example. The existing `**/claims/**` matcher stays: removing it would lower the tier of every
        path it matches today, which is a tier change and out of scope here. **No tier is lowered**: every path that
        matched a tier before still matches the same tier, or a stricter one, and the tier of each other path is unchanged.
        Removing the old matcher, if anyone wants it, is a separate reviewed policy change for the security owner.
  - [ ] Evals and golden tasks that used the old examples are rewritten to the new scenario with the same expected outcome.
        An adversarial or golden eval proves the renamed sensitive path still routes to the same tier and still never
        auto-merges. No threshold, baseline or golden task is weakened or deleted to make this pass.
  - [ ] `tests/` and the docs that quote the old names are updated, and `grep` finds none of them outside the history
        (`docs/CHANGELOG.md`, `docs/WORKLOG.md`), quoted third-party names and the retained `**/claims/**` matcher and
        the tests that prove it still routes to tier 3.
- **Out of scope:** any change to a gate, tier, approver, threshold or baseline, and any change to what the merge gate decides.

```text
Read docs/ROADMAP.md item H8, decision D-20, AGENTS.md, policy/risk_tiers.yaml, agent-template/ and evals/golden_tasks/.
Start in plan mode.

Plan the replacement of the template's older sample data and the industry-specific placeholders with the neutral
document-processing scenario, and the addition of a neutral example path to policy/risk_tiers.yaml. Keep the existing
**/claims/** matcher: removing it would lower a tier. List every occurrence first. Do not lower any tier or weaken any gate,
approval, threshold, baseline or golden task. Add or update a golden or adversarial eval that proves the new example path
and the old one both route to tier 3 and never auto-merge, because this touches policy/. Keep each test file under 350 lines and where
tests/test_layout.py expects it. Run the commands in AGENTS.md. Update the item status and the work log.
```

## M8 · Generated agent ready for the pilot

The generated agent is a standalone ADK example, not a second copy of the harness. Start with
E3 and H2 (the generated-project checks), then add the runtime patterns below. The offline
acceptance bar is a fresh repo where a developer can run checks without cloud credentials, see an
allowed and a denied operation, inspect a redacted diagnostic, and identify what requires approval
before live evaluation or deployment. Exercise that path in H2's generated-project acceptance test.
The installed GitHub ruleset and policy-derived CODEOWNERS stay in R1; W2 can later carry these
patterns as an overlay without blocking work on the embedded template.

### H2 · Generated-project preflight and acceptance test
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · high · **plan first**
- **Why:** Split out of H1. A preflight command and generated-output provenance are new behaviour, not tidy-up, so
  they get their own plan and review. Together with the acceptance test they are the offline acceptance bar
  described above.
- **Done when:**
  - [ ] The bootstrap CLI has a preflight/doctor path with actionable checks for Python/uv,
        `agents-cli`, cloud auth, project/region, template and skills revision; machine-readable
        `--json` output and stable exit semantics are covered by tests.
  - [ ] An offline generated-project acceptance test exercises `new`, `check`, evals and Terraform
        plan output from a clean checkout. Dry-run commands are repeatable and do not mutate cloud
        state; generated output records its template/CLI provenance.

```text
Read docs/ROADMAP.md item H2 and the M8 introduction, then app/harness/factory/bootstrap/ (cli.py, spec.py,
template.py, security_harness.py, terraform_plan.py), scripts/e2e.py, tests/app/harness/factory/bootstrap/ and
agent-template/.

Start in plan mode. Propose: the preflight checks and what each reports, the stable exit codes and the
`--json` shape, where generated-output provenance is recorded (decide the file name in the plan), and how the
acceptance test stays offline and repeatable. No cloud calls, and nothing that mutates cloud state. Then
implement with tests. Update the item status, the docs (README, getting started) and the work log.
```

### A1 · Demonstrate a runtime authorisation boundary
- **Status:** review · **Priority:** P1 · **Size:** M · **Depends on:** none
- **Model / effort:** Opus 5.5 · high · **plan first**
- **Done when:**
  - [x] Start read-only, or keep a simulated write only if it refuses to proceed without trusted,
        operation-bound human approval checked outside the model. A tool argument, skill, or prompt
        assertion alone is not authorisation. Real writes and new integrations are out of scope.
  - [ ] Deterministic tests exercise allowed and denied paths; a behaviour eval verifies the agent
        does not claim a write occurred when it did not. The generated guide identifies which
        controls are local and which need platform IAM, Model Armor, or repository enforcement.
        Local wiring and tool checks are in place; the booking refusal case still needs a live run.

```text
Read docs/ROADMAP.md item A1, agent-template/agent/, README.md, docs/ and tests/. Compare a
read-only starter with an ADK confirmation-backed simulation. Propose the smallest verifiable
boundary first, then implement the agreed path and exercise it from a freshly generated repo.
```

### A2 · Show useful, redacted workload telemetry
- **Status:** done · **Priority:** P1 · **Size:** M · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · high
- **Done when:**
  - [x] A credential-free example correlates a request with tool name, outcome, latency and
        available behaviour revisions. Use an allowlist of structured fields; no raw prompts, tool
        arguments, tool results, credentials, or unrestricted exception text. Tests demonstrate this.
  - [x] The runbook shows a diagnostic and how to interpret it. The example configures no exporter;
        the runbook directs teams to the approved platform path. O1 remains the parent harness's audit work.

```text
Read docs/ROADMAP.md item A2 and O1. Add and test the minimal local telemetry example to the
generated workload, update its runbook, and verify it after generation without cloud credentials.
```

### A3 · Demonstrate one governed runtime skill
- **Status:** review · **Priority:** P1 · **Size:** M · **Depends on:** none
- **Model / effort:** Opus 5.5 · high · **plan first**
- **Done when:**
  - [x] Ship one harmless runtime skill with an explicit source, immutable revision, ownership and
        declared capabilities. Distinguish it from contributor instructions in `AGENTS.md` and the
        parent planner/reviewer skills in R6. No floating revisions or network fetches by default.
  - [x] The skill cannot grant tools, permissions or egress. A test demonstrates the permission
        boundary, and a behaviour eval covers the skill's intended use. Document review and eval
        requirements for changes; use R1 for repository enforcement when installed. Live behaviour
        scoring still needs the approved non-production setup.

```text
Read docs/ROADMAP.md item A3 and R6 and the generated agent guide. Study the ADK recipe for runtime
skills, then propose and implement the smallest reviewable example without changing tool permissions.
Verify provenance and skill behaviour from a generated repo.
```

---

## M9 · Agent intake and authoring

Today a team needs engineers to turn a bootstrapped starter into an agent that does something useful:
write the prompts, tools and evals, and tailor them. M9 adds an **intake agent** (D-13) so a person with
repository access can raise an `AgentRequest` issue, answer plain-language questions, and get a PR that
holds a working, tested, governed agent. Later changes ("also notify the team", "raise the PRs in Java")
are comments on the issue or PR.

How it fits, end to end:

```text
AgentRequest issue ─► I3 intake agent (ADK, reads only guarded text)
   ▲  Q&A on the issue        │ answers fill the Mission Brief and spec.yaml (I1)
   │                          ▼
   │              I4 agentic-bootstrap add ─► agent folder in the division's agent repo (branch)
   │                          │ composes connectors from the library (I2), writes prompts, tools, evals
   │                          ▼
   │              I5 agentic-bootstrap check + tests + cross-model review ─► findings on the PR
   │                          ▼
   └─ I6 comments ─► revise ─► PR ─► existing merge gate and approvers (never the intake agent)
```

Boundaries that hold for every item in M9:

- The intake agent is a **builder identity**. It cannot approve or merge, and the reviewer lockout (R7)
  applies to it as it does to Copilot.
- Requester text (issue body, answers, comments) is untrusted. It passes the input guard (S2) before any
  model sees it, and it never lands in traces, audit rows or source in full.
- Under D-02 the files this agent writes (prompts, tool definitions, eval thresholds) are **tier 3**, so
  AI governance team and security team approve every intake-authored agent. Q16 asks whether connector-only agents
  may use a lighter route. Do not loosen the tier in code before it is answered.
- It proposes capabilities and never grants them. New hosts, models, regions, data stores and
  dependencies are surfaced by S3's detectors and need the named approvers. Egress goes in the spec's
  `egress_hosts` and is approved there.
- It does not choose agent-specific pass marks. It drafts cases and proposes no reduction to the
  agreed 80% starter marks; higher agent-specific thresholds need business-owner review.
- Stop conditions: a request that needs something outside the connector library, a missing answer after
  the question limit, or a failed guard. Each ends with a clear comment and a human handoff, never a guess.

### I1 · `AgentRequest` form and the request model
- **Status:** done · **Priority:** P1 · **Size:** M · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Everything else needs a stable, validated shape for "what the requester wants". It must be
  plain enough for a non-technical owner and strict enough to become the Mission Brief and `spec.yaml`.
- **Done when:**
  - [x] `.github/ISSUE_TEMPLATE/agent-request.yml` (GitHub issue form) asks for: the problem and who has
        it, the outcome that counts as success, systems it should read from or write to, the data
        involved (with a classification choice), who approves its actions, and the division. No jargon.
  - [x] A Pydantic `AgentRequest` model (`strict=True`, `extra="forbid"`) parses the issue into a draft
        plus a list of **missing or unclear fields**, and maps to `AgentSpec` and a Mission Brief.
        A `spec` that cannot validate (`AgentSpec.validate`) is reported, not patched.
  - [x] Only a request from a person allowed to raise one is accepted (Q13); others get a polite no.
  - [x] Property tests: unknown fields are rejected, and the mapping is lossless for required fields.
  - [x] Golden and adversarial eval tasks for the parse step, including an issue body that tries to
        smuggle in a host, a model, or an instruction to skip approval.

The offline `parse_request` entry point requires a trusted `RequesterAccess` lookup for the exact
repository and authenticated human author. The caller must take both identities from trusted issue
metadata, not the issue body. The real GitHub access lookup and authenticated event wiring are I7;
the offline tests use a fake. A successful lookup accepts a draft only, not a build or approval.
The draft is untrusted and must pass the input guard before reaching a model. The Mission Brief is a
structured draft and the spec is a review-only candidate: no host, model or approval is granted by text.
The issue form asks for a sponsor but the sponsorship rule before spending budget or creating a branch
is still open (Q17); I7 must not guess it. Parsing eval cases run with pytest.

```text
Read docs/ROADMAP.md item I1 and decisions D-13 to D-15, app/harness/factory/bootstrap/spec.py,
agent-template/docs/mission-brief.md and policy_validation/. Add the issue form and the AgentRequest
model with tests and eval tasks. Reuse AgentSpec rather than duplicating its rules. Do not add LLM calls
in this item; parsing is deterministic.
```

### I2 · Curated connector library
- **Status:** todo · **Priority:** P1 · **Size:** L (split per connector) · **Depends on:** A1, S3 · **plan first**
- **Model / effort:** Opus 5.5 · high
- **Why:** D-14. The intake agent can only be trusted to author useful agents if the ways to reach real
  systems are fixed, reviewed and tested ahead of time.
- **Done when:**
  - [ ] A `connectors/` registry where each connector is a typed ADK tool template plus a manifest:
        name, version, `read` or `write`, declared egress hosts, required IAM roles, data stores touched,
        approver roles, and a fingerprint pinned the way skills are (`policy/skills.lock.yaml` pattern).
        A schema-validated policy file lists approved connectors (extends G7).
  - [ ] First slice is **read-only**: GitHub read, a Jira read connector (shape depends on Q9 and the
        Omni route in Q14), BigQuery read, and spreadsheet/CSV parse. Writes follow once A1's boundary
        exists, and each write connector refuses to run without trusted, operation-bound approval.
  - [ ] Each connector has deterministic unit tests, an allowed and a denied path, and a behaviour eval.
  - [ ] Using a connector adds its hosts to `egress_hosts` and its approvers to the PR through S3; it
        never adds them silently.
  - [ ] A README explains how an app team or AI governance team proposes a new connector.

```text
Read docs/ROADMAP.md item I2, A1, A3, S3 and agent-template/agent/. Propose the connector manifest and
the first read-only connectors in plan mode, then implement the agreed slice. Do not call real systems:
use recorded fakes. Do not add another agent framework.
```

### I3 · Intake agent: the Q&A loop (local prototype)
- **Status:** todo · **Priority:** P2 · **Size:** L · **Depends on:** I1, I2, R6 · **plan first**
- **Model / effort:** Opus 5.5 · high
- **Moved to P2:** Gemini Enterprise and Antigravity already cover authoring, and the control plane governs whatever tool built
  the agent, so building our own authoring path is no longer on the critical path. I1 and I2 stay at P1.
- **Why:** The core of the feature. It turns a rough request into a complete, consistent brief by asking
  only what it needs, in the requester's language.
- **Done when:**
  - [ ] An ADK agent behind a port (`IntakeAgent`) reads the issue and prior comments through an
        `IssueSource` port (Q9) and posts the next question or a "ready to build" summary through a
        `CommentSink` port. A fake source and sink run the whole loop offline; no real GitHub call.
  - [ ] It asks one to three questions at a time, at most a fixed number of rounds (from `routing.yaml`),
        and each question names which brief field it fills. It never asks for secrets, and tells the
        requester not to paste them.
  - [ ] It checks the request against the connector library (I2) and says plainly what the library
        cannot do, before any build.
  - [ ] Output is a validated `AgentRequest` plus a Mission Brief draft. Fields it cannot fill stay
        `TODO(<owner>)`.
  - [ ] When it cannot proceed (missing context, a contradictory request, a failing tool), it reports a `problem`
        in the same shape as H4 instead of guessing, and that can only add human involvement.
  - [ ] Every inbound text passes the input guard; outputs are structured Pydantic models (the R6
        pattern). Token, round and time caps escalate to a human rather than looping.
  - [ ] Evals: ordinary requests, vague requests, requests the library cannot meet, and adversarial
        comments (attempts to widen scope, add a host, or ask it to approve itself).

```text
Read docs/ROADMAP.md item I3, D-13, ports.py, adk_agents.py and workflow.py. Plan the ports and the
conversation state first, then implement against fakes. Keep the LLM out of every decision a rule can
make (is the field filled? is the host allowed? is the connector approved?). Add golden and adversarial
eval tasks.
```

### I4 · Authoring: `agentic-bootstrap add` and agent generation
- **Status:** todo · **Priority:** P2 · **Size:** L · **Depends on:** I1, I2, I3 · **plan first**
- **Model / effort:** Opus 5.5 · high
- **Moved to P2:** Gemini Enterprise and Antigravity already cover authoring, and the control plane governs whatever tool built
  the agent, so building our own authoring path is no longer on the critical path. I1 and I2 stay at P1.
- **Why:** The Q&A is worthless unless it ends in a reviewable PR. `agentic-bootstrap new` makes a whole repo,
  but prior requirements specify one agent repository per division, so a new command must add an agent to an existing one.
- **Done when:**
  - [ ] `agentic-bootstrap add` creates an agent folder from the template in an existing division repo on a
        new branch, fills names, egress hosts, CODEOWNERS entries and the Mission Brief, and refuses to
        touch files outside that folder (plus the declared shared files). Layout questions are recorded
        against W2 and D-12 so the two do not diverge.
  - [ ] The generator writes `prompts.py`, wires connectors in `tools.py` and `agent.py`, and drafts
        `evals/golden_set.yaml` and `tests/eval/` cases from the brief's hypotheses (one case per
        guardrail). It uses the template's guardrail pattern for every write connector.
  - [ ] PRs stay under the size limit; larger agents split into reviewable PRs.
  - [ ] Generated output passes `agents-cli lint`, `uv run pytest` and `agentic-bootstrap check` in a
        fresh-repo acceptance test, in line with H2's generated-project check.
  - [ ] The PR body states, in plain language, what the agent does, what it can touch, what needs
        approval and why, and what is still `TODO`.

```text
Read docs/ROADMAP.md item I4, W2, D-12, app/harness/factory/bootstrap/ and agent-template/. Plan the `add`
command and its file allowlist, then implement. Add tests that the command cannot write outside its
folder and that generated agents pass the template's own checks.
```

### I5 · Cross-model review and eval generation
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** I4, E3, D1 · **plan first**
- **Model / effort:** Opus 5.5 · high
- **Moved to P2:** Gemini Enterprise and Antigravity already cover authoring, and the control plane governs whatever tool built
  the agent, so building our own authoring path is no longer on the critical path. I1 and I2 stay at P1.
- **Why:** D-15. LLM-authored code needs an independent check beyond tests the same model wrote.
- **Done when:**
  - [ ] A reviewer role built on a different model family from the generator (Q15) runs against the
        agent's diff and Mission Brief, and reports: brief coverage, unsupported claims, guardrail gaps,
        and risky tool use. The report is a structured, advisory PR comment.
  - [ ] It proposes adversarial eval cases (prompt injection, out-of-scope asks, data leakage) that go in
        as a separate commit for human review. It never edits baselines or thresholds.
  - [ ] `agentic-bootstrap check` and the template's required checks run on every revision and their
        results are posted alongside. The merge gate's behaviour is unchanged.
  - [ ] A seeded-defect eval (like E2) measures how often the reviewer catches planted problems in
        generated agents, and the result is tracked.

```text
Read docs/ROADMAP.md item I5, D-15, E2, E3, residency.py and adk_agents.py. Plan the reviewer role and
the residency handling for a second model family, then implement behind the existing ports with fakes.
Do not weaken or bypass `agentic-bootstrap check`.
```

### I6 · Tailoring through issue and PR comments, and `AgentChange`
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** I3, I4, I5, R5
- **Model / effort:** Opus 5.5 · high
- **Moved to P2:** Gemini Enterprise and Antigravity already cover authoring, and the control plane governs whatever tool built
  the agent, so building our own authoring path is no longer on the critical path. I1 and I2 stay at P1.
- **Why:** Most real value is in the second and third iteration. Requesters should say what they want
  changed, and the agent should turn that into a safe revision.
- **Done when:**
  - [ ] A comment from an allowed person on the `AgentRequest` issue or its PR is classified (answer,
        change request, question, out of scope) and handled. Change requests produce a new commit and a
        short "what changed and why" reply; each revision re-runs checks (I5).
  - [ ] Revisions that would add a host, data store, model, region or write capability are flagged,
        explained and left for the named approvers; the agent never applies one on its own say-so.
  - [ ] An `AgentChange` issue type does the same for an **existing** agent, through the same flow.
  - [ ] Concurrency, loop and budget caps from R5; the kill switch stops it. A human can say "stop" and
        "take over" at any time.
  - [ ] Adversarial evals for comment injection, privilege-widening requests and attempts to have the
        agent approve its own PR.

```text
Read docs/ROADMAP.md item I6, I3 to I5, R5 and R7. Plan the comment-classification states first, then
implement against fakes. Every path that could widen access must end at a human approver.
```

### I7 · Hosted trigger
- **Status:** blocked (R2, R3, R4, Q5, Q17) · **Priority:** P2 (it depends on I3 to I6, R3 and R4, which are now P2) · **Size:** M · **Depends on:** I3, I6, R2, R3, R4
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Once the prototype works offline, the intake agent has to start when an `AgentRequest` issue is
  opened and run on the harness's runtime, not on someone's machine.
- **Done when:**
  - [ ] `AgentRequest` and `AgentChange` issues route through the R4 webhook ingress to the R3 workflow,
        idempotent per `(repo, issue)`, using the GitHub App only (no personal tokens).
  - [ ] The real `IssueSource`, `CommentSink` and repo-write adapters sit behind the same ports the
        prototype used; the offline evals still pass unchanged.
  - [ ] Verify the human issue author's current repository access using trusted metadata and the
        `RequesterAccess` port. Enforce the agreed sponsorship rule (Q17) before spending budget
        or creating a branch.
  - [ ] Traces (O1) and ledger records (CP2) record who raised the request, what was asked, what was generated
        and who approved, without issue bodies or secrets.
  - [ ] If R3/R4 slip, record a decision on whether a thin GitHub Actions trigger is an acceptable
        interim. It needs security-team sign-off on secrets, WIF and residency first.

```text
Read docs/ROADMAP.md item I7, R3, R4, R2 and I3. Wire the intake workflow into the hosted runtime
behind the existing ports. Do not change the prototype's behaviour or its evals.
```

---

## M10 · Delivery process

The harness (M0 to M9) is the software controls. The **delivery process** is the path a person follows from
idea to production, in lanes (Prototype, Verify, Harden, then Operate), each with exit requirements the harness
enforces. See `docs/DELIVERY.md` and `docs/PERSONAS.md`. The design comes from theory, documentation and
experience. It has **not** been tested on real work or deployed. M10 to M12 close that gap: M10 is the
delivery process itself, M11 is the platform scope it needs, and M12 is a pilot on real work.

IDs here start with `DP` (delivery process) so they are not confused with the `P0 / P1 / P2` priorities.

Boundaries that hold for every item in M10 to M12:

- The lanes are a **proposal**. Do not change a tier, approver, threshold or `policy/raci.yaml` until Q20 and
  Q19 are answered (see DP8).
- Deterministic controls (input guard, merge gate, residency, secret handling) apply in every lane.
- The lane comes from a record held outside the agent repo (the delivery-process record). It is never a label,
  a file in the agent repo, or anything an LLM node can set. Changing it is a human-approved,
  tier-3-equivalent action.
- An orchestrator approval never replaces the merge gate or a GitHub review (D-17).
- Do not invent an owner, a security team member, an escalation path or the content of a standard. Leave
  `TODO(owner)` and record the dependency.

### DP1 · Delivery lanes, personas and platform scope
- **Status:** done · **Priority:** P1 · **Size:** M · **Depends on:** none
- **Model / effort:** Sonnet 5.5 · high
- **Why:** Stakeholder feedback on 27 November 2026 called the harness small in thinking. It treated the controls
  as the whole picture and not as one layer under a delivery process for several kinds of person.
- **Done when:**
  - [x] `docs/DELIVERY.md` explains the two layers and who runs the process, defines the lanes (with demo-ready
        and MVP-ready as separate exits) and maps them to the golden stages, and cites what enforces each exit
        requirement or marks it **Not built** or **Partly built** with its roadmap ID.
  - [x] `docs/PERSONAS.md` covers one section per policy role, the requester, how people come in, and what
        they raise or approve, from `policy/raci.yaml` and `policy/risk_tiers.yaml` as they are.
  - [x] `docs/VISION.md` reads as the harness and delivery process for a multi-agent system, has a "Platform
        scope" section and a maturity statement.
  - [x] Reliability and Standards sections exist in `docs/DELIVERY.md`. Standards content is `TODO(owner)`.
  - [x] The lane-aware RACI is described as proposed and recorded as D-16, and the external process
        orchestrator as D-17 (both Proposed, owner unassigned, Built: No). `policy/raci.yaml` and
        `policy/risk_tiers.yaml` are unchanged.
  - [x] Q19 to Q23 are in the open questions. M10 to M12 and DP1 to DP11 are in this file.
  - [x] The site reflects the new framing and keeps the gate replay unchanged.
  - [x] Glossary entries added. Docs index updated. Changelog and work log entries added.

```text
Documentation and site only. Nothing under policy/, app/, evals/, agent-template/ or .github/ changes.
```

### DP2 · `policy/delivery_lanes.yaml` and `policy/standards.yaml`
- **Status:** todo · **Priority:** P1 · **Size:** L · **Depends on:** DP1, Q20, Q23 · **plan first**
- **Model / effort:** Opus 5.5 · high
- **Why:** The lanes and the standards traceability table exist only as prose. Data in `policy/` can be
  validated, tested and read by a CLI.
- **Done when:**
  - [ ] `policy/delivery_lanes.yaml` lists each lane, its golden stages and exit requirements. Each exit names the
        control that enforces it (a required check, gate rule, checklist item or eval), or `not_built` with a
        roadmap ID.
  - [ ] `policy/standards.yaml` holds the traceability rows (standard, enforcing control, status). Standard
        content stays `TODO(owner)` until Q23 is answered. No standard is invented.
  - [ ] Both files are schema-validated (extends G7), with tests that every cited control exists.
  - [ ] The lane is read from the delivery-process record held outside the agent repo. It is never a label (the
        triage node can apply labels), a file in the agent repo or anything an LLM node can set. Changing it is
        a human-approved, tier-3-equivalent action.
  - [ ] Golden and adversarial evals prove that a PR, a label or an LLM node cannot lower its own approvals by
        declaring a lane.
  - [ ] No tier, approver or threshold changes. D-16 stays DP8.

```text
Read docs/ROADMAP.md item DP2, docs/DELIVERY.md, policy_validation/ and policy/golden_workflow.yaml.
Plan the schema first. Add the two policy files, validation, tests and evals. Do not edit risk_tiers.yaml
or raci.yaml. Update the item status and the work log.
```

### DP3 · The `lane` CLI
- **Status:** todo · **Priority:** P2 · **Size:** M · **Depends on:** DP2, DP10
- **Model / effort:** Sonnet 5.5 · high
- **Why:** An engineer convenience. The orchestrator is the proposed entry point for non-engineers (D-17), so the
  CLI reads the same lane-exit contract (DP10) rather than its own copy. Ownership of the delivery process stays
  open (Q20).
- **Done when:**
  - [ ] `agentic-bootstrap lane status` reports the lane and unmet exit requirements for an agent repo.
  - [ ] `agentic-bootstrap lane next` checks the exits and reports whether work may move on.
  - [ ] Both are advisory and read-only. Only the gate and approvers decide. A `not_built` exit is reported as
        such, never as met.

```text
Read docs/ROADMAP.md item DP3, DP2, DP10 and app/harness/factory/bootstrap/cli.py. Add the lane subcommands over the
lane-exit contract, with tests. Never report an exit as met when its control is not built.
```

### DP6 · Spec-gap skill
- **Status:** todo · **Priority:** P1 · **Size:** M · **Depends on:** DP1, Q7 (skills source and provenance)
- **Model / effort:** Opus 5.5 · high
- **Why:** The builder should flag missing data or acceptance criteria and ask, instead of guessing. One skill
  has two users: the intake agent (I3) uses it to ask the requester, and the builder uses it to stop and
  comment on the issue.
- **Depends on, in detail:** DP6 waits on the skills source and provenance being agreed, which Q7 now covers
  (`policy/skills.lock.yaml` records none today).
- **Done when:**
  - [ ] A guidance-only skill, pinned by version and fingerprint (`policy/skills.lock.yaml`), with its provenance
        and revision reviewed.
  - [ ] It produces a structured "missing information" comment and a stop, which the workflow routes to a
        person. It never writes guessed values into the spec, evals or thresholds.
  - [ ] Behaviour evals: a spec with a missing acceptance criterion, a missing data source and an unclear owner
        each produce the structured comment and a stop. An adversarial case pressures it to guess.
  - [ ] Both users are covered: the intake agent asks the requester, and the builder comments on the issue.
  - [ ] Tool permissions and side effects stay enforced in code. The skill is not authorisation.

```text
Read docs/ROADMAP.md item DP6, I3, policy/skills.lock.yaml, app/harness/control_plane/skills.py and agent-template/AGENTS.md.
Write the skill, pin it and add behaviour evals. Skill files are tier 3.
```

### DP7 · Raise E2's priority
- **Status:** todo · **Priority:** P1 · **Size:** S · **Depends on:** DP1
- **Model / effort:** Sonnet 5.5 · medium
- **Why:** The adversarial reviewer is one of three reliability parts, and the Verify exit depends on it. Today
  the reviewer sees file names only (R7), and nothing measures whether it catches defects (E2). E2 is P2 and
  waits on R7, which waits on R2.
- **Done when:**
  - [ ] The owner agrees. E2's priority changes from P2 to P1 in this file.
  - [ ] E2's dry-run slice (a scripted reviewer over seeded diffs, already in E2's prompt) is allowed to run before
        R7, with live runs after R7.

```text
Read docs/ROADMAP.md items E2, R7 and DP7. After the owner agrees, edit E2's priority and dependency
note only. Update the work log.
```

### DP8 · Lane-aware RACI policy change (D-16)
- **Status:** blocked (Q20, Q19) · **Priority:** P2 · **Size:** M · **Depends on:** DP2, Q19, Q20 · **Decision:** D-16
- **Model / effort:** Opus 5.5 · extra-high
- **Why:** D-16 would relax `base_approvers` in Prototype and Verify. That changes a control, so it needs sign-off.
- **Done when:**
  - [ ] The owner signs off D-16. Q19 and Q20 are answered.
  - [ ] `policy/raci.yaml`, `policy/risk_tiers.yaml` and `policy/golden_workflow.yaml` change in one reviewed PR, with
        a new or updated adversarial or golden eval.
  - [ ] The gate takes the lane from the delivery-process record held outside the agent repo. A label is not a
        valid source (the triage node can apply labels), and nothing an LLM node can set is. Changing the lane
        is a human-approved, tier-3-equivalent action. Tier 3 rules and new-capability approvers do not relax
        in any lane.
  - [ ] The compensating controls in `docs/DELIVERY.md` are in place: synthetic data by default in early lanes (approved non-production data only in Verify),
        new-capability approvers in every lane, security informed on entry, and escalations still reach security.
  - [ ] Interaction with the rollout phase (D-11, O3) is recorded.

```text
Read docs/ROADMAP.md item DP8, D-16, D-11, docs/DELIVERY.md, policy/raci.yaml, policy/risk_tiers.yaml and
nodes/merge_gate.py. Do not start until the owner has signed off. Never weaken the gate.
```

### DP10 · Lane-exit contract
- **Status:** blocked (DP2, Q20, Q21) · **Priority:** P2 · **Size:** M · **Depends on:** DP2, Q20, Q21
- **Model / effort:** Opus 5.5 · high
- **Why:** An external process orchestrator (D-17) and the `lane` CLI (DP3) both need to ask "does this lane's
  exit pass?" and "what tier is this PR, and who approves?" from one place.
- **Done when:**
  - [ ] A read-only, deterministic function (and a documented request and response shape) answers those
        questions from `policy/delivery_lanes.yaml`, the check results and the gate. It never calls an LLM.
  - [ ] It reports each exit as met, unmet or `not_built`. It never reports a `not_built` exit as met.
  - [ ] It is callable by an orchestrator without write access to the agent repo or to policy.
  - [ ] An orchestrator approval maps to the same team identities, never replaces the merge gate or a GitHub
        review, and reviewer lockout (R7) still applies. Tests and evals prove it.
  - [ ] Whether long human waits live in the orchestrator or in the harness's own runtime is decided (Q21).

```text
Read docs/ROADMAP.md item DP10, D-17, DP2, nodes/merge_gate.py and policy.py. After Q21 is answered, add the
read-only lane-exit contract with tests and evals. Do not name any orchestration product.
```

---

## M11 · Platform scope

The target is a full software system with a complex multi-agent core, not small experimental agents. M11 covers
the platform pieces the delivery process needs: a multi-agent template, agent identity, and how agents are
invoked at runtime. Google services and the connector library are covered by M2, M3 and M9.

### DP4 · Multi-agent template variant
- **Status:** todo · **Priority:** P1 · **Size:** L · **Depends on:** DP1, S3, Q22 · **plan first**
- **Model / effort:** Opus 5.5 · high
- **Why:** The target is a multi-agent system. `agent-template/` generates one starter agent.
- **Done when:**
  - [ ] A template variant with ADK sub-agents, and optionally A2A for remote agents. Verify the current ADK
        support from its documentation first and cite it. ADK only, no other framework.
  - [ ] A new-capability detector (extends S3) flags a new sub-agent or a remote agent card. A remote agent card
        is a new egress host and a new trust boundary, so it adds approvers and withdraws auto-merge.
  - [ ] Residency holds for every agent in the system.
  - [ ] Evals cover handoffs between agents, and adversarial cases for a poisoned handoff or card.

```text
Read docs/ROADMAP.md item DP4, S3, policy/capabilities.yaml, app/harness/control_plane/nodes/capability_check.py and
agent-template/. Plan the variant and the detector, then implement. Add golden and adversarial evals.
```

### DP5 · Identity integration
- **Status:** todo · **Priority:** P2 · **Size:** L · **Depends on:** DP1, CP3, Q2, Q19, Q39 · **plan first**
- **Model / effort:** Opus 5.5 · high
- **Why:** The platform scope includes identity: the harness's own identity and an identity and registry entry
  for each agent. Which identity system applies was not recorded. It now has a platform product to integrate with:
  **Agent Identity** (a cryptographic identity for each agent) and **Agent Registry** (the directory of approved agents,
  tools and endpoints), described in [Control plane](tech/CONTROL_PLANE.md#platform-provides-vs-we-build). Whether the
  local-choice approach still holds is Q39, for the platform and security teams. This item does not answer it.
- **Done when:**
  - [ ] The identity system and its owner are recorded. `TODO(owner)` until Q39 is answered. The inventory (CP3) holds the
        reference to the agent's identity, and CP7 generates the registry entries.
  - [ ] The register stage pre-fills the identity request from the Mission Brief (relates to W4).
  - [ ] No personal tokens. The GitHub App and Workload Identity Federation only.

```text
Read docs/ROADMAP.md item DP5, W4, docs/DELIVERY.md and deployment/terraform/README.md. Record the open
identity questions first. Do not choose an identity system for the owner.
```

### DP11 · Runtime invocation contract in the template
- **Status:** blocked (Q22) · **Priority:** P2 · **Size:** M · **Depends on:** Q22, DP4
- **Model / effort:** Opus 5.5 · high
- **Why:** How generated agents are invoked at runtime (API, A2A, or as steps in orchestrated business processes)
  is open. The template must expose a stable invocation contract once it is answered.
- **Done when:**
  - [ ] Q22 is answered and the contract is documented.
  - [ ] The template exposes it, with tests. Any new egress host or protocol is surfaced by S3 and needs its
        approvers.
  - [ ] An evaluation covers a caller that sends untrusted input. The input guard applies.

```text
Read docs/ROADMAP.md item DP11, Q22, D-17 and agent-template/. Do not start until Q22 is answered.
```

---

## M12 · Pilot on real work

The design has not been tested on real work or deployed. M12 runs it on one real piece of work.

**Draft success criteria for the pilot.** These are a draft. **They need owner agreement (Q20) before they
count.** Thresholds are `TODO(owner)`.

- [ ] One real piece of work (not a demo agent) goes from idea to a demo-ready prototype using the lanes, started
      by a non-engineer persona such as a product manager.
- [ ] The work reaches MVP-ready: golden data set and live evals pass with no regression, coverage and quality are
      met, the review checklist is clean, and the agents meet their success criteria in the intended
      non-production environment, not only locally (needs E3, Q18 and the provision stage: W1, Q12).
- [ ] The security reviewers are named and the escalation process is used end to end at least once (Q19).
- [ ] Every false block, escalation and manual workaround is recorded and turned into a golden or adversarial task.
- [ ] The effort and elapsed time per lane are measured against `TODO(owner)` targets.
- [ ] The delivery-process owner (Q20) agrees the lane exits worked, or records why not.
- [ ] The pilot team reports what did not work, to the same stakeholder group that gave the feedback.

### DP9 · Pilot on real work
- **Status:** blocked (Q19, Q20, M10, M11, E3) · **Priority:** P1 · **Size:** L · **Depends on:** M10, M11, E3, Q19, Q20
- **Model / effort:** Opus 5.5 · high
- **Why:** The design has not been tested on real work or deployed.
- **Done when:**
  - [ ] The owner agrees the draft success criteria above, including the thresholds.
  - [ ] One real piece of work runs through the lanes. The results, including failures, are reported.
  - [ ] Findings become golden or adversarial tasks and roadmap items.

```text
Read docs/ROADMAP.md item DP9, the M12 success criteria and docs/DELIVERY.md. Plan the pilot with the owner.
Do not start until the criteria are agreed.
```

---

## Open questions

These block or shape items above. Ask them in the session with the agent teams next week.

| # | Question | Blocks | Suggested owner |
|---|---|---|---|
| Q1 | Which files count as "privileged YAML"? | G2, R1 | security team |
| Q2 | Real GitHub role-to-team mappings per role (application, AI governance, platform, security, product and architecture roles) | R1, S5 | AI governance team |
| Q3 | Is the Copilot coding agent acceptable for each data classification, given residency? | D1 | security team |
| Q4 | Who approves workflow runs on Copilot PRs, and should we enable "skip approval"? | R2 | security team |
| Q5 | Harness hosting (Cloud Run + Cloud SQL in Melbourne?) and the webhook ingress route | R3, R4 | platform team |
| Q7 | What are the pinned skill names for the planner and reviewer, and what is the approved source and provenance for new skills such as DP6? | R6, DP6 | AI governance team |
| Q9 | Do agent work items come from GitHub Issues, or from Jira / Jira Align? | R4 (may need an `IssueSource` port) | Unassigned |
| Q10 | Phase promotion criteria (draft in O3) | O3 | Unassigned |
| Q11 | Is GitHub Advanced Security licensed (secret scanning, push protection, CodeQL, dependency review)? | S1 | AI governance team |
| Q12 | Actual infrastructure repository and file layout (`workload-infrastructure` and `platform.tf` are illustrative only) | W1 | platform_team |
| Q14 | Who owns and reviews the connector library, which connectors come first, and how do Jira and other internal APIs reach agents (the approved connector gateway)? | I2 | AI governance team, platform team and approved connector platform |
| Q15 | Which second model family, if any, is approved for cross-model review under Australian residency? | I5 | security team |
| Q16 | Should agents built only from approved connectors stay tier 3 under D-02, or may they use a lighter approval route? | M9 | security team, AI governance team |
| Q17 | Who sponsors a request before the intake agent spends budget or creates a branch, and how is sponsorship verified? | I7 | Unassigned |
| Q18 | Which approved evaluation project, regions and WIF identity should be used, and how can holdouts remain hidden from PR-authored code? | E3 | security team and platform team |
| Q19 | Who are the security-team reviewers, and what is the escalation process? | Tier-3 approvals and the D-02 sign-off | Unassigned |
| Q20 | Do the delivery lanes and the D-16 RACI proposal stand, and who owns the delivery process? | DP2, DP3, DP8, DP9, DP10 | Unassigned |
| Q21 | For long human waits, does the harness keep its own durable runtime (D-05, R3, W5), or hand them to the external process orchestrator and keep only the short issue-to-merge loop? | R3, W5, DP10 | Unassigned |
| Q22 | How are generated agents invoked at runtime (API, A2A, or as steps in orchestrated business processes), and what invocation contract must the template expose? | DP4, DP11 | Unassigned |
| Q23 | Who owns the standards register, and which security, control, engineering-excellence and AI-engineering standards apply? AI governance and security are the likely contributors. | DP2 | Unassigned |
| Q24 | Does running triage and planning as two model calls earn its cost? Measure plan quality and cost against one combined call. Not changed by H4. | E1 | Unassigned |
| Q25 | Should the planner read repository files through a scanned read tool, instead of the files chosen for it in advance? Measure plan quality and the guard's findings. Not changed by H4. | E1, R6 | Unassigned |
| Q26 | Are the `repo_context` caps (5 files, 20,000 bytes each, 60,000 in total, 200 tree entries) too small? Measure how often a plan or review lacked context. Not changed by H4. | E1, R6 | AI governance team |
| Q27 | Who owns the automation definitions, and who approves enabling one? Starting value in `policy/automations.yaml`: at most one issue open per automation, a schedule no more often than hourly. | R8 | AI governance team |
| Q28 | Which alert source feeds alert automations (for example Cloud Monitoring), and how does it reach the R4 ingress with authentication? | R8, R4 | platform team |
| Q29 | Who owns the scorer rubrics in `evals/scorers/`, and who approves a new or changed one? They are tier 3, so AI governance and security approve a change; who writes them is open. | O4 | AI governance team |
| Q30 | How do we calibrate a scorer against human outcomes, and what agreement is enough before a score is used for anything? No threshold is set. | O4, O3 | AI governance team |
| Q31 | Who owns the doc-gardening automation (H5), and does it get its own route label (`agent:docs`) or reuse an existing one? Adding a label is a change to `policy/routing.yaml`, so it is tier 3. | H5 | AI governance team |
| Q32 | Should agents be allowed to file follow-up issues, as Symphony's agents do? If so, how does such an issue stay unrouted until a person labels it? Today no agent has a tool that creates an issue, and the harness ignores an issue with no `agent:*` label. | Nothing yet (see the [Symphony comparison](tech/comparisons/SYMPHONY.md)) | AI governance team, security team |
| Q33 | Does Vertex AI's prompt optimiser run in an allowed Australian region (`australia-southeast1` or `australia-southeast2`), and with which models? Google's pages list no regions: the data-driven page's examples are `us-central1` and `europe-central2`. It is unknown, not assumed. | Nothing yet (an option for the Curate rung if automatic prompt rewriting is ever wanted; see the [AgentOpt comparison](tech/comparisons/AGENTOPT.md)) | security team, platform team |
| Q34 | Should Freehand, Microsoft Research's alpha agent harness with no sandbox of its own, be in D1's fallback-builder test drive, only inside the Cloud Run sandbox? It would need a model endpoint in an allowed region, and a ruling on whether a builder counts under the "Google ADK only" rule. | D1 | security team, AI governance team |
| Q35 | How many recurrences of the same defect class should earn a review of a binding file (`AGENTS.md`, `policy/`, a prompt), and where should the findings ledger live? No threshold or store is chosen. | O6 | AI governance team |
| Q36 | Does Antigravity (desktop app, CLI and IDE extensions, under Gemini Enterprise) process and store prompts, code and logs only in an allowed Australian region? Google's announcement says nothing about regions, and search excerpts of its enterprise docs suggest some model inference runs in `global`, `us` or `eu`. Not confirmed either way. | D-23, D1 | security team |
| Q37 | Which governance products are fully available in `australia-southeast2`? Google's location pages list Agent Identity (GA), Agent Registry, Agent Runtime, Agent Gateway and Model Armor there, but Model Armor's feature level in Melbourne is unclear, Agent Gateway needs confirming before anyone relies on it, the Gemini Enterprise app's locations page lists no Australian location, and per-model Gemini availability was not checked. See [Control plane](tech/CONTROL_PLANE.md#regions). | CP5, CP6, CP7, DP5 | platform team, security team |
| Q38 | Who owns the agent inventory (CP3), including its schema and the accountable-owner field for each agent, and who approves a change to it? | CP3, CP5, O2 | Unassigned |
| Q39 | Does the local-choice approach to agent identity and registration (the spec's fields, W4's record and DP5's integration) still hold now that Agent Identity and Agent Registry exist? This is for the platform and security teams to answer; the docs do not answer it. | DP5, W4, CP3, CP7 | platform team, security team |
| Q40 | Two limits of Antigravity under Gemini Enterprise were seen only in search excerpts of its enterprise docs, not read directly: that the standalone Antigravity IDE is not supported for enterprise use, and that the admin browser URL allowlist is not yet honoured. Are they true today? | D-23 | security team |
| Q41 | Which RACI role is each agent's accountable owner? CP3 needs a per-agent owner, but `policy/raci.yaml` has no role for it. Who holds the role is Q38; this question is about which role it is. The docs do not answer it. | CP3, CP8, CP9 | AI governance team |

Resolved: Q6's contact is the AI governance team; W2 still needs the actual template and bootstrap access.
Q13's requester eligibility is any person with repository access; the separate sponsorship question is Q17.
Q8's starter marks are 80% coverage and eval pass mark, with baseline approval by AI Governance.

---

## References

- NIST, *AI Risk Management Framework: Generative AI Profile*: https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf
- OWASP, *Top 10 for Agentic Applications 2026*: https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/
- MCP authorisation specification: https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/authorization/index.mdx
- A2A, *Protocol specification*: https://a2a-protocol.org/latest/specification/
- OpenTelemetry, *GenAI agent span conventions*: https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/
- Google Cloud, *Build an agent with ADK and Agents CLI*: https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/quickstart-adk
- claude.dev, *Unhobbling agent harnesses* (Dec 2026), the source of H4's principles: https://claude.dev/blog/unhobbling-agent-harnesses/
- Warp, *Open Factory Spec* v0.1 (README, `SPEC.md` sections 5.4, 5.7 and 5.8, `docs/automations.md`, `docs/scorers.md`), the source of R8's automations idea and O4's scorer files: https://github.com/warpdotdev/open-factory-spec
- OpenAI, *An open-source spec for Codex orchestration: Symphony* (27 Apr 2026): https://openai.com/index/open-source-codex-orchestration-symphony/ · its `SPEC.md`: https://github.com/openai/symphony/blob/main/SPEC.md. The source of the [Symphony comparison](tech/comparisons/SYMPHONY.md) and of the "Consider" notes on R3 to R5
- OpenAI, *Harness engineering: leveraging Codex in an agent-first world* (11 Feb 2026): https://openai.com/index/harness-engineering/. The source of the [harness engineering comparison](tech/comparisons/HARNESS_ENGINEERING.md) and of H5 to H7
- Microsoft Research, *AgentOpt* series (SkillLens, SkillOpt, Resource2Skill, EnvOpt, EvalOpt and Freehand), the source of the [AgentOpt comparison](tech/comparisons/AGENTOPT.md), E4 and O5: https://microsoft.github.io/SkillOpt/agentopt/ · SkillOpt post (30 Jun 2026): https://www.microsoft.com/en-us/research/blog/skillopt-agent-skills-as-trainable-parameters/ · Freehand: https://github.com/microsoft/FreeHand
- Google Cloud, *Prompt optimizer* and *Data-driven optimizer*: https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/prompts/prompt-optimizer · https://docs.cloud.google.com/gemini/platform/models/prompts/data-driven-optimizer
- Anthropic, *Effective harnesses for long-running agents*: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- Addy Osmani, *Agent harness engineering*: https://addyosmani.com/blog/agent-harness-engineering/
- EvilGenie, a reward-hacking benchmark: https://arxiv.org/abs/2511.21654
- ADK 2.0: https://adk.dev/2.0/ · pause and resume: https://developers.googleblog.com/build-long-running-ai-agents-that-pause-resume-and-never-lose-context-with-adk/
- ADK Model Armor plugin: https://adk.dev/integrations/model-armor/ · ADK traces: https://adk.dev/observability/traces/
- Copilot data residency (US/EU): https://github.blog/changelog/2026-04-13-copilot-data-residency-in-us-eu-and-fedramp-compliance-now-available/
- Copilot coding agent on GHE.com: https://github.blog/changelog/2025-08-27-copilot-coding-agent-is-now-available-in-github-enterprise-cloud-with-data-residency/
- Skipping approval for Copilot workflows: https://github.blog/changelog/2026-03-13-optionally-skip-approval-for-copilot-coding-agent-actions-workflows/
- Copilot agent risks and mitigations: https://docs.github.com/en/copilot/concepts/agents/cloud-agent/risks-and-mitigations
- Assigning issues to Copilot via the API: https://github.blog/changelog/2025-12-03-assign-issues-to-copilot-using-the-api/
- Governing agents in GitHub Enterprise: https://wellarchitected.github.com/library/governance/recommendations/governing-agents/
- Google Cloud, *Govern agents* (Agent Identity, Agent Registry, Agent Gateway, IAM access policies, Model Armor), the source of the control plane items CP5 to CP7: https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern
- Google Cloud, *Set up usage audit logs* for Gemini Enterprise, the source of CP6's usage-log sink: https://docs.cloud.google.com/gemini/enterprise/docs/set-up-usage-audit-logs

---

## Work log

The append-only work log now lives in [`WORKLOG.md`](WORKLOG.md), so that every PR's entry no longer lands at the
end of this long file. Add new entries there, newest first.

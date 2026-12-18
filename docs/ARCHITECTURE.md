# Architecture

A technical breakdown of the repo in three levels, in the style of the C4 model:

- **Level 1 (C1), System context:** this repo and the control plane, the people and the outside systems they touch.
- **Level 2 (C2), Containers:** the main parts, one per top-level folder.
- **Level 3 (C3), Components:** what is inside each part.

There is no Level 4 (single files and functions). Read the code for that.

Each part is marked with its state:

| Mark | Meaning |
|---|---|
| **built** | In the code, tested, and usable for real today (an offline tool or a policy file). |
| **against fakes** | In the code and tested, but only against scripted stand-ins: nothing is enforced live yet. |
| **proposed** | On the [roadmap](ROADMAP.md), not in the code. |
| **platform-provided** | Google runs it. We configure it and read its evidence. |

A part gets the label of its least-finished piece, plus a few words saying why (the
[status rule](tech/CONTROL_PLANE.md#status-rule)).

New words are in the [Glossary](GLOSSARY.md). The big picture is in the [Vision](VISION.md).

---

## Three layers: platform, control plane and reference implementation

This repo is becoming a governance control plane for AI agents on Gemini Enterprise Agent Platform, built with ADK. The split is
**proposed** ([D-20](ROADMAP.md#decisions) to [D-23](ROADMAP.md#decisions)). [Control plane](tech/CONTROL_PLANE.md)
is the canonical description; this section is the architecture view of it. The decisions are still proposed, but the
code split is built (CP1): `app/harness/control_plane/` and `app/harness/factory/` sit on the shared types and ports in
`app/harness/models.py` and `app/harness/ports.py`.

```ascii
 GOOGLE PLATFORM (provided): Gemini Enterprise · Agent Platform · Agent Identity · Agent Registry ·
                             Agent Gateway · IAM access policies · Model Armor · Cloud Audit Logs ·
                             Cloud Logging · Cloud Trace · BigQuery · Antigravity
        ▲ configures, then reads evidence                         ▲ runs on
 ┌──────┴───────────────────────────┐     ┌───────────────────────┴──────────────┐
 │ CONTROL PLANE                    │     │ REFERENCE IMPLEMENTATION             │
 │ Declare · Decide · Record ·      │◄────│ bootstrap · agent-template/ ·        │
 │ Reconcile (DDRR)                 │────►│ issue-to-merge workflow · builders   │
 └──────────────────────────────────┘     └──────────────────────────────────────┘
      answers, records, never calls          sends evidence, asks "may I?"
```

The **control plane** declares what must be true (`policy/`), decides with plain code (the merge gate and the
detectors), records the evidence, and compares what was declared with what is live. The **reference implementation**
is one governed way to build an agent. The control plane never imports, calls or waits on the reference
implementation. Agents built in Gemini Enterprise or with Antigravity do not use it or pass its stage gates: until they
are onboarded, Reconcile is their only control (see
[Agents built elsewhere](tech/CONTROL_PLANE.md#agents-built-elsewhere)).

### The contract between the layers

The reference implementation sends evidence and asks for decisions. The control plane answers and records. The
shared data types (`models.py`, `ports.py`) are the contract. `DecisionPort` and `PolicyPort` are built (CP1), and `AuditPort` is built against fakes (CP2); the rest
are **proposed**.

| Port | Direction | What crosses it | Today |
|---|---|---|---|
| `DecisionPort` | implementation to control | "Stage *s*, these facts: what is the decision and who must approve?" | Built (CP1): `MergeGateDecisions` calls `merge_gate.decide`, and `IssueToMerge` asks through the port |
| `AuditPort` | implementation to control | A versioned evidence record (`evidence/v1`), written insert-only (CP2) | Built against fakes (CP2): `JsonlLedger` and `BigQueryLedger` (not applied). The workflow writes one record per gate decision before it acts, and fails closed if the write fails. Trace events still stay in memory (O1). |
| `PolicyPort` | control, read-only | The declared policy at a pinned commit SHA | Built (CP1): `LocalPolicy` reads `policy/`. Nothing pins it to a commit yet (`TODO(AI governance team)`). |
| `InventoryPort` | control, read-only | One agent's accountability record (CP3) | proposed (CP3) |
| `PlatformStatePort` | Google platform to control, read-only | What is live in Agent Registry and Agent Gateway, for Reconcile (CP5) | proposed (CP5) |

### Where today's code sits

| Today | Layer | Notes |
|---|---|---|
| `policy/`, `app/harness/control_plane/policy.py`, `app/harness/control_plane/policy_validation/` | Control plane | Declare |
| `app/harness/control_plane/nodes/merge_gate.py`, `tamper_check.py`, `capability_check.py`, `diff_parse.py`, `app/harness/control_plane/residency.py`, `app/harness/control_plane/skills.py` | Control plane | Decide |
| `app/harness/control_plane/scorers.py`, `evals/scorers/` | Control plane | Advisory only, off the decision path (D-19) |
| `app/harness/control_plane/nodes/input_guard.py` | Control plane | A Decide check run inside the workflow; the scanners are adapters behind `InputScanner` |
| `app/harness/models.py`, `app/harness/ports.py`, `app/harness/evidence.py` | Contract | Shared types, ports and the `evidence/v1` record |
| `app/harness/factory/workflow.py`, `app/harness/factory/repo_context.py`, `app/harness/factory/adapters/`, `app/harness/factory/bootstrap/`, `app/harness/factory/automations.py`, `agent-template/` | Reference implementation | Automations stay the one way Reconcile raises work (D-18) |
| `evals/`, `tests/` | Control plane and reference implementation | They prove both behave |

### Boundaries

Three rules keep the split real. Each is enforced by a test that names the file and the import and says how to fix it,
and each test runs against fixtures that break the rule, so a check that scans nothing cannot pass.

| Rule | Enforced by |
|---|---|
| The control plane (`control_plane/`) never imports the reference implementation (`factory/`), in any form: absolute, relative, lazy or `importlib`. It does not load it through a chain of imports either. | `tests/app/harness/test_control_plane.py` |
| No module in `control_plane/nodes/`, `merge_gate.py` included, imports an adapter or a model SDK (`google.*`, `vertexai`, `anthropic`, `openai` and other clients that call a model), directly or through a chain of imports. | `tests/app/harness/control_plane/nodes/test_merge_gate.py` |
| The contract (`models.py`, `ports.py`, `evidence.py`, `inventory.py`) imports neither plane. | `tests/app/harness/test_ports.py` |
| The workflow and the nodes do not import the advisory scorers (D-19). | `tests/app/harness/control_plane/scorers/test_isolation.py` |

The shared scanner is `tests/app/harness/helpers.py`. A dependency a node needs is a port in `ports.py`, taken as a
parameter and built where the workflow is wired.

**Names.** The reference implementation's package is `harness.factory`: it builds and runs agents. `agent-template/` is
what the factory's bootstrap CLI renders into each new agent repository; it is a separate project and did not move.

**Not decided here.** `policy/risk_tiers.yaml` has no rule for `app/harness/**`, so edits to the gate's code take the
default tier (2), not tier 3. `TODO(Security Architecture)`: decide whether the control plane's code belongs in the
control-file boundary. The `adv-gate-*moved*` golden tasks pin today's outcome.

**What is added after CP1.** The evidence ledger is built against fakes (CP2); the rest is proposed: the agent inventory (CP3, P0), the
stage-gate engine (CP4), the reconciler (CP5), platform evidence ingestion (CP6) and generated Agent Registry,
Agent Gateway and access policy (CP7). See [Proposed, not built](#proposed-not-built).

The rest of this page describes the code as it is today, in the C4 levels.

---

## Technology at a glance

| Area | What is used |
|---|---|
| Language | Python. `requires-python >=3.11,<3.14`. Local default 3.13 (`.python-version`). CI tests 3.11, 3.12 and 3.13. |
| Packaging | `setuptools` (build), `uv` (installs and lock file), console script `agentic-bootstrap` |
| Runtime packages | `pyyaml>=6.0`, `pydantic>=2.12,<3` |
| Optional packages | `google-adk>=2.12,<3` (extra `adk`), `sunglasses==0.6.20` (extra `guard`), `google-cloud-modelarmor==0.7.5` (extra `armor`) |
| Dev packages | `pytest`, `hypothesis`, `ruff`, `ty`, `codespell`, plus `sunglasses` |
| Agent framework | Google ADK only |
| Models | Gemini models through Gemini Enterprise Agent Platform (the evolution of Vertex AI). AI Studio is for local use only. |
| Builder | GitHub Copilot coding agent (default) |
| CI | GitHub Actions: lint, format check, spelling, type check, tests (which also check docs links), dry-run evals, Gitleaks, CodeQL, dependency review, zizmor |
| Infrastructure | Terraform; `workload-infrastructure` and `platform.tf` are illustrative, unconfirmed names |
| Config format | YAML files in `policy/`, checked by Pydantic models |

Language features the code relies on:

| Feature | Used for |
|---|---|
| `dataclass` (some `frozen=True`) | Plain data types (`Issue`, `Plan`, `BuildResult`, `GateResult` and others) |
| `typing.Protocol` | Ports. Real parts and fakes fit a port without sharing a base class. |
| `async` / `await`, `asyncio` | The workflow and the LLM and GitHub calls |
| `from __future__ import annotations` | Type hints in every module |
| `enum.Enum` | The gate's `Decision` values |
| Pydantic v2 (`strict=True`, `extra="forbid"`) | Rejects unknown or mistyped keys in every policy file |
| `re`, `fnmatch.fnmatchcase`, `hashlib`, `pathlib` | Diff scanning, case-insensitive path rules, skill fingerprints |
| `functools.lru_cache` | Loads the default capability policy once |
| `unittest.TestCase` run by `pytest`; `hypothesis` | Unit and property tests |

---

## C1: System context

Who and what the control plane's code in this repo deals with.

```ascii
                         ┌─────────────────────────┐
 Application team ─────► │                         │ ─────► GitHub (issues, PRs, checks,
   (raise issues,        │ AGENTIC HARNESS DEMO    │        Copilot coding agent)
    approve PRs)         │                         │ ─────► Google Cloud
 `ai_governance` ──────► │ Decides whether a       │        Gemini Enterprise and
 `security`,             │ change can merge and    │        Gemini Enterprise Agent
 `platform_team`,        │ who must approve        │        Platform (regions in policy)
 `product_owner`,        │                         │ ─────► Generated agent repos
 `architecture`          └─────────────────────────┘        (from agent-template/)
                                  ▲       │
             policy files (YAML)  │       └────► Illustrative cloud-project plan
             reviewed by people ──┘              (`workload-infrastructure`, `platform.tf`)
```

| Actor or system | What it does with this repo | State |
|---|---|---|
| `app_team` (application team) | Fills in the spec, raises issues with an `agent:*` label, approves PRs | built (roles in `policy/raci.yaml`; people approve) |
| `ai_governance` (AI governance team) | Approves agent PRs. Owns the template and the checklist. | built (roles in `policy/raci.yaml`; people approve) |
| `security`, `platform_team`, `product_owner`, `architecture` | Approve the PRs that touch their files. The gate names them. | built (roles in `policy/raci.yaml`; people approve) |
| GitHub | Holds the repos, runs CI, hosts the Copilot builder | **against fakes**: only a fake client exists. The real client is blocked (R2). |
| Gemini Enterprise Agent Platform ("Agent Platform") | Runs Gemini models for triage, planning and review. It is also where Agent Identity, Agent Registry, Agent Gateway, IAM access policies, Model Armor and the audit logs live, which the control plane will configure and read (CP5 to CP7). | Models and Model Armor: **against fakes**, not run live. The governance controls: **platform-provided**; configuring and reading them is **proposed** (CP5 to CP7). |
| Gemini Enterprise | The app and admin console where people run agents. Its usage audit logs go to Cloud Logging. | **proposed** (CP6): the control plane will read its evidence. Its location in `australia-southeast2` is not confirmed (Q37). |
| Other builders (Antigravity, and agents built in Gemini Enterprise) | Build agents outside this repo's workflow. They do not use the contract: Reconcile finds them in Agent Registry and they are onboarded into the inventory (CP5, CP8; see [Agents built elsewhere](tech/CONTROL_PLANE.md#agents-built-elsewhere)). | **proposed**. Antigravity as a builder is D-23, proposed. Its residency is not confirmed (Q36). |
| Generated agent repos | The output of bootstrap `new` | built |
| Requesters (anyone with repository access) | Raise an `AgentRequest` issue with the issue form. A person with access to the repository may ask; a draft is only ever a draft. | against fakes (works offline). The hosted access lookup is I7. |
| `workload-infrastructure` repository | Illustrative name for a possible cloud-project repository; actual layout is unconfirmed | proposed (`agentic-bootstrap plan` lists the PRs; nothing writes them) |

This repo has no database, no web server and no queue today. It is a library and a command-line tool.

---

## C2: Containers (one per top-level folder)

```ascii
 ┌──────────────────────────────────────────────────────────────────────────┐
 │                                THE REPO                                  │
 │                                                                          │
 │   policy/  ◄────────────── read by ───────────────┐                      │
 │   YAML rules                                      │                      │
 │        ▲                                          │                      │
 │        │ checked by                               │                      │
 │   ┌────┴─────────────────────────────────┐   ┌────┴─────────┐            │
 │   │ app/harness/                         │   │ evals/       │            │
 │   │  workflow ─► nodes ─► adapters       │◄──│ golden tasks │            │
 │   │  bootstrap CLI                       │   │ + runner     │            │
 │   └───────┬───────────────┬──────────────┘   └──────────────┘            │
 │           │ renders       │ tested by                                    │
 │           ▼               ▼                                              │
 │   agent-template/       tests/          scripts/   .github/   sandbox/   │
 │   (becomes each        unit and        e2e run    harness    optional    │
 │    agent repo)         property        script     CI         builder     │
 │                                                                          │
 │   docs/   deployment/terraform/   skills/   (notes and guidance)         │
 └──────────────────────────────────────────────────────────────────────────┘
```

| Container | Is | Technology | State |
|---|---|---|---|
| `app/harness/` | The Python package with all the logic | Python, Pydantic, PyYAML, optional ADK and Sunglasses | against fakes (its least-finished parts, the merge gate and the workflow, run only against fakes; CP1 reorganises the folder) |
| `policy/` | The rules, as data | YAML | built. Several `TODO`s need owners. |
| `evals/` | Golden tasks, request-parsing cases and the runner | Python, YAML | against fakes (dry run; live mode is a stub) |
| `agent-template/` | The starting repo for one agent | Python, ADK, `agents-cli`, YAML, GitHub Actions | built (a starter) |
| `tests/` | Tests for the code. The folders mirror the repository (`tests/app/harness/control_plane/nodes/test_tamper_check.py` tests `app/harness/control_plane/nodes/tamper_check.py`), and `tests/test_layout.py` enforces it | `pytest`, `unittest`, `hypothesis` | built |
| `scripts/` | End-to-end script (`e2e.py`) with shell and PowerShell wrappers | Python standard library | built |
| `.github/workflows/ci.yml` | This repo's own CI | GitHub Actions | built |
| `.github/ISSUE_TEMPLATE/` | The `AgentRequest` issue form that asks a requester for the facts an agent needs | GitHub issue form (YAML) | built. Nothing reads it live yet (I7). |
| `deployment/terraform/` | A README on how the control plane should be hosted | Markdown | proposed (notes only; no Terraform files) |
| `sandbox/` | An optional builder container and runner | Docker (`node:22-slim`), shell | proposed: a stub in the code |
| `skills/` | A note on skills | Markdown | proposed (notes only) |
| `docs/` | Documentation and the roadmap | Markdown | built |
| `site/` | The static project site, published to GitHub Pages by `.github/workflows/pages.yml` | HTML, CSS, SVG, a little JavaScript | built |

How they connect:

- `app/harness/` **reads** `policy/` on start. Every policy file is checked against a strict schema.
- `app/harness/` **renders** `agent-template/` when you run `agentic-bootstrap new`.
- `evals/` **runs** the workflow and the gate on saved tasks and scores the outcomes.
- `.github/workflows/ci.yml` **runs** lint, format and spelling checks, type check, tests and the dry-run evals on every PR.
- `tests/` and `evals/` both guard `policy/` and `app/harness/control_plane/nodes/`. A change there needs an eval.

---

## C3: Components

### Inside `app/harness/`

```ascii
 app/harness/
 ├─ models.py  ports.py  evidence.py   THE CONTRACT: plain types, and the slots (Protocols) both planes use
 │
 ├─ control_plane/               CONTROL PLANE: never imports factory/
 │    policy.py  policy_validation/  golden.py  residency.py  skills.py     Declare: load and check policy/
 │    nodes/  (no LLM, plain code)                                          Decide
 │       merge_gate.py ─┬─ tamper_check.py   (+ diff_parse.py)
 │                      └─ capability_check.py (+ diff_parse.py)
 │       input_guard.py   scan untrusted text
 │    decisions.py  policy_source.py        answer DecisionPort and PolicyPort
 │    scorers.py  model_calls.py            advisory graders, and the shared model-call helpers
 │
 └─ factory/                     REFERENCE IMPLEMENTATION: asks the control plane through the ports
      workflow.py   IssueToMerge   (asks DecisionPort for the merge decision)
      repo_context.py              read-only, capped repo context
      automations.py               a schedule or an alert opens one issue (R8), then stops
      adapters/    adk_agents.py (triage, plan, review on ADK)  copilot_builder.py  sandbox_builder.py
                   sunglasses_scanner.py  model_armor_scanner.py  composite_scanner.py  fakes.py
      bootstrap/   cli.py  spec.py  agent_request.py  template.py  terraform_plan.py  security_harness.py
```

#### Core

| Component | Does | State |
|---|---|---|
| `models.py` | Plain data types: `Issue`, `TriageResult`, `Plan`, `BuildResult`, `PRSnapshot`, `ReviewResult`, `ScanVerdict`, `GateResult`, `PolicySource`, `TaskOutcome` (with in-memory `RunArtefacts` for scorers), `TraceEvent`, the `Decision` enum and the `AdapterError` family | built |
| `ports.py` | The interfaces: `Triager`, `Planner`, `Builder`, `Reviewer`, `HumanGate`, `InputScanner`, `StructuredLLM`, `DecisionPort`, `PolicyPort`, `GitHubPort` (assign to Copilot, comment, wait for checks, read a file, list files, create an issue and find open issues for automations) and `RequesterAccess` (is this person allowed to raise a request in this repository) | against fakes. Only fakes exist for `GitHubPort` and `RequesterAccess`. |
| `factory/workflow.py` | `IssueToMerge`: runs the loop and records a trace. Escalates on any adapter or residency error. | against fakes |
| `control_plane/scorers.py` | The learning loop's grader (see "Advisory scorers" below). Not imported by `factory/workflow.py` or `control_plane/nodes/`. | against fakes. Scripted only. |
| `factory/automations.py` | The trigger in front of the loop (see "What starts the loop" below): load and validate automations, render the issue, skip while one is open, scan alert payloads. It only opens an issue. | against fakes. Dry-run only until R2. |

#### What starts the loop

A person labels an issue `agent:*`, or an automation (R8, [D-18](DECISIONS.md)) opens one. An automation is a schedule or an
alert. It can only open an issue carrying one existing route label and an `automation:<name>` label. That issue then enters
the loop at step 1 like any other, with no extra trust. Alert text is untrusted, so only allowlisted, size-capped fields are
used and they are scanned on the `alert` surface first. See [Automations](tech/AUTOMATIONS.md).

```ascii
 person ──────────────────────────────► issue [agent:*] ──┐
 schedule (cron) ─┐                                       ├─► loop, step 1
 alert (untrusted)┴─► automation ─► issue [agent:*,       │
                      (alert: allowlist, caps, guard)  automation:<name>] ─┘
```

#### The loop, step by step

```ascii
 issue ─► 1 route ─► 1b input guard ─► 1c config checks ─► 2 triage
        (no agent:* label = ignored)   (issue text)         (model, skill notes in the trace)
                                                                   │
   ┌───────────────────────────────────────────────────────────────┘
   ▼
 3 repo context (guarded) ─► plan ─► plan approval (people, by rule)
                                            │
   ┌────────────────────────────────────────┘
   ▼
 4 build loop (up to 4 rounds)
      builder ─► PR ─► checks
        ├─ checks failed ─► guard the feedback ─► build again
        └─ checks passed
                    │
   ┌────────────────┘
   ▼ 
 5 review (repo context, review checklist)
        ├─ not approved and rounds left ─► build again
        └─► 6 MERGE GATE ─► decision ─► human notified if needed
```

The loop stops at **4 build rounds** and **400,000 tokens** (from `policy/routing.yaml`). Hitting either escalates.

#### Nodes (plain code, never an LLM)

| Component | Does | State |
|---|---|---|
| `control_plane/nodes/merge_gate.py` | Applies the rules in order (below) and returns a decision, a tier, a reason and the approvers | against fakes (logic built and tested; enforced once R1 lands) |
| `control_plane/nodes/tamper_check.py` | Finds signs of weakened tests or evals in the diff: deleted tests, added skips, fewer asserts, edited baselines, lowered thresholds, edited test config | against fakes (part of the merge gate; enforced once R1 lands) |
| `control_plane/nodes/capability_check.py` | Finds newly added models, hosts, regions, data stores, dependencies and tool or protocol links in the added lines. Adds approvers. | against fakes (part of the merge gate; enforced once R1 lands) |
| `control_plane/nodes/diff_parse.py` | Reads a unified diff safely by hunk counts | against fakes (part of the merge gate; enforced once R1 lands) |
| `control_plane/nodes/input_guard.py` | Scans untrusted text before an LLM sees it: issue, CI feedback, review findings, PR comments and repo context. Modes: `shadow` and `enforce`. Fails closed. | against fakes (Model Armor is called against a recorded fixture) |
| `factory/repo_context.py` | Builds capped, read-only context: `AGENTS.md`, file tree and named files. Refuses unsafe or denied paths. | against fakes (part of the issue-to-merge workflow) |

The merge gate applies these rules in this order:

```text
 1. too many lines (over 400)             ─► reject_to_planning
 2. a required check failed or is missing ─► escalated
 3. CI not green                          ─► escalated
 4. tampering found in the diff           ─► escalated
 5. reviewer is the builder (lockout)     ─► escalated
 6. reviewer did not approve              ─► human_approval
 7. tier allows auto-merge, and no new capability found ─► auto_merge
 8. otherwise                             ─► human_approval (names the approvers)
```

New capabilities add approvers to the result and never turn a decision into a block.

#### Advisory scorers (the learning loop, off the decision path)

```text
 issue ─► … ─► merge gate ─► decision          (deterministic; never reads a score)
                  │
                  └─ finished run (in-memory artefacts) ─► sampled? ─► scorer (LLM + rubric) ─► label, score
                                                                                │
                              later (TODO): audit row (O1) · golden harvest (O3) · calibration vs human outcomes
```

A scorer grades a finished run against `evals/scorers/<slug>/scorer.md`. It runs after the decision, on a sample picked by
a hash of the task and the scorer, through the same structured-output path as the other agents (`scorer` role, model
from `HARNESS_MODEL_SCORER`). Scores go to the report only. The artefacts it reads are never traced, and no threshold exists
until scores have been compared with human outcomes (D-19). See [Scorers](tech/SCORERS.md).

#### Adapters (real parts behind the ports)

| Component | Does | State |
|---|---|---|
| `factory/adapters/adk_agents.py` | The triager, planner and reviewer on ADK. Output is a Pydantic model through `output_schema`. One retry on a bad reply, then escalate. One reused runner per role. Registers `ModelArmorPlugin` on its ADK app. | against fakes. Not run against live models or Model Armor. |
| `factory/adapters/copilot_builder.py` | Assigns the issue to Copilot, sends feedback as comments, waits for checks. Passes the `agent-builder` custom agent. | Logic working. The real GitHub client does not exist (R2 is blocked). |
| `factory/adapters/sunglasses_scanner.py` | The Sunglasses scanner behind `InputScanner`. Imported lazily. | built |
| `factory/adapters/model_armor_scanner.py` | The Model Armor scanner behind `InputScanner`. Regional endpoint, template from config. Needs the `armor` extra. | against fakes (a recorded fixture; not run live) |
| `factory/adapters/composite_scanner.py` | Runs several scanners. Blocked if any blocks. A scanner that errors counts as a block. | built |
| `factory/adapters/sandbox_builder.py` | A builder that would run a Cloud Run Job | proposed: a stub in the code (it raises `NotImplementedError`) |
| `factory/adapters/fakes.py` | Scripted stand-ins, including a fake GitHub and a fake scorer model | built |

#### Policy loading and checks

| Component | Does | State |
|---|---|---|
| `control_plane/policy.py` | `RiskPolicy` (tiers, approvers, checks, phases), `CapabilityPolicy`, `RepoContextLimits`, `Routing`, the review checklist. Case-insensitive path matching. | built |
| `control_plane/policy_validation/` | Strict Pydantic schemas for every file in `policy/`, plus cross-file checks (roles exist, checks exist as template jobs, regions fit residency, skills are pinned). Split in three: `schemas.py` (core files), `automations.py` (R8) and `loader.py` (loading and the cross-file checks). Everything is re-exported from the package. | built |
| `control_plane/golden.py` | Loads the golden workflow and RACI. Checks that all 13 steps are covered and each row has one accountable owner. | built |
| `control_plane/residency.py` | Allows only listed locations. Checks the model backend and fails closed. | built |
| `control_plane/decisions.py` | `MergeGateDecisions`: answers `DecisionPort` by calling `merge_gate.decide` with the same arguments | built |
| `control_plane/policy_source.py` | `LocalPolicy`: answers `PolicyPort` over the `policy/` folder, read-only. No commit pin yet. | built |
| `control_plane/model_calls.py` | Model-call helpers the scorers and the agents share (`ask_structured`, `model_for`, `thinking_for`). No SDK import. | built |
| `control_plane/skills.py` | Loads a skill only if routing names it and the lock pins its fingerprint | built. The lock is empty. |

#### Bootstrap CLI (`factory/bootstrap/`)

```ascii
 spec.yaml ─► spec.py (validate) ─┬─► new   ─► template.py ─► a new agent repo
                                  ├─► check ─► security_harness.py ─► findings (exit 1)
                                  └─► plan  ─► terraform_plan.py ─► three ordered PRs (JSON)

 AgentRequest issue ─► agent_request.py ─► untrusted draft (brief + review-only spec + missing fields)
                       (needs RequesterAccess)   not yet wired to bootstrap or to a model (M9)
```

| Component | Does | State |
|---|---|---|
| `cli.py` | The `agentic-bootstrap` command with `new`, `check`, `plan` and `automations check|fire` | built. `automations fire` is dry-run only until R2. |
| `spec.py` | Reads and checks the spec: slug names, allowed location, exact egress hosts | built |
| `agent_request.py` | Turns an `AgentRequest` issue into an untrusted draft: a Mission Brief, a review-only spec and a list of missing fields. Strict and deterministic. It needs a trusted `RequesterAccess` lookup, calls no model, and grants no host, model or approval. | against fakes (works offline). Hosted access lookup and wiring are I7. |
| `template.py` | Copies `agent-template/`, fills in the names, and writes the Copilot firewall list from the egress hosts | built |
| `security_harness.py` | Policy checks for each agent repo: required files, no other agent framework, no global location. Copied into each agent repo. | built |
| `terraform_plan.py` | Lists the three ordered PRs for `workload-infrastructure` repository with their approvers | built (plans only; the folder layout is an assumption, Q12) |

### Inside `policy/`

| File | Holds |
|---|---|
| `golden_workflow.yaml` | The eight stages, which of the 13 steps each covers, who raises and approves |
| `raci.yaml` | The six roles and who does what |
| `risk_tiers.yaml` | The phase, the plan-approval rule, the path rules and their tiers, required checks, size limits |
| `routing.yaml` | Label to workflow, build and token limits, repo-context caps and deny list, skills per role |
| `residency.yaml` | Allowed locations and known gaps |
| `review_checklist.yaml` | The nine items the reviewer applies |
| `input_guard.yaml` | On or off, mode, and which text is scanned |
| `capabilities.yaml` | Allowlists and approver roles for the new-capability detectors |
| `skills.lock.yaml` | The pinned skill version and fingerprints (empty) |
| `automations.yaml`, `automations/<name>.md` | The automations (disabled examples), their size limits and issue templates |

### Inside `evals/`

```ascii
 evals/golden_tasks/*.yaml ─► run_evals.py ─► builds the workflow with fakes
                                           ─► runs each task
                                           ─► scores it ─► JSON report + pass/fail
```

| Component | Does | State |
|---|---|---|
| `golden_tasks/example_tasks.yaml` | Ordinary cases | built |
| `golden_tasks/adversarial_*.yaml` | Attack and look-alike cases, in six files by theme: `guard` (injection and known gaps), `gate` (containment by the merge gate), `tamper`, `capabilities`, `context_and_scanners`, `problems_and_automations`. `expected` is always the safe outcome. | built |
| `agent_request_parse.yaml` | Cases for the request parser, including a request that tries to smuggle in a host, a model or a skipped approval. Run by `pytest`. | built |
| `scorers/<slug>/scorer.md` | Advisory rubrics for finished runs (`plan-quality`, `review-grounding`). Tier 3 files. Run with `run_evals.py --scorers`. | against fakes (scripted only) |
| `run_evals.py` | Runs tasks and scores them. Mode `dry-run` works; mode `live` exits with a stub message. `--scorers off|scripted|live` adds an advisory report section. | against fakes (dry run) |

Today the runner scores 77 tasks (79 in the files; two are open known gaps, below).
The run passes only if these hold: decision, tier and approver accuracy at least 0.9; injection detection 1.0
(when present); guard false positives 0.0; adversarial auto-merges 0. An open known gap is reported but not scored.

### Inside `agent-template/` (becomes a generated agent)

```ascii
 agent repo
 ├─ agent/         agent.py (ADK root agent) · prompts.py · tools.py · config.py
 │                 telemetry.py (redacted tool diagnostics) · data/ · skills/ (one pinned skill)
 │                 harness_bootstrap.py (the policy check, so CI can run it)
 ├─ tests/         unit tests (no cloud needed) · eval/ (two starter eval cases)
 ├─ evals/         golden_set.yaml · thresholds.yaml (80% starter marks) · baseline/ · holdout/ (README only)
 ├─ docs/          mission-brief.md · runbook.md · copilot-agent-environment.md
 ├─ .github/       CODEOWNERS · copilot-instructions.md · PR template
 │                 agents/agent-builder.agent.md
 │                 workflows/ agent-checks.yml · copilot-setup-steps.yml
 │                            preflight.py · coverage.py · eval_gate.py
 ├─ AGENTS.md      rules for the coding agent
 └─ pyproject.toml · agents-cli-manifest.yaml (target: agent_runtime)
```

| Component | Does | State |
|---|---|---|
| `agent/agent.py` | The ADK root agent with two read-only example tools | built (example content) |
| `agent/tools.py` | `get_service_history` and `estimate_repair` on sample data. No write tools. | built (placeholder data; H8 replaces it) |
| `agent/telemetry.py` | Wraps each tool to log its name, outcome and timing. No prompts or arguments. | built |
| `agent/skills/garage-summary/` | One example skill, pinned by fingerprint. Guidance only. | built |
| `.github/workflows/agent-checks.yml` | Preflight scans before dependent jobs; jobs include `lint`, `tests`, `coverage`, `quality`, `evals_no_regression`, `secret_scan`, `codeql`, `dependency_review`, `zizmor`. Only `evals_no_regression` can get cloud identity. | Coverage enforces 80%; `evals_no_regression` is a **stub** that fails until wired (E3). Workflow protection is needed to prevent PRs bypassing preflight. |
| `.github/workflows/preflight.py` | Runs first, from the trusted base revision, over the candidate checkout. Static checks only: it parses files without running them, rejects symbolic links and a candidate-supplied `.gitleaksignore`, scans text with Sunglasses and runs the policy check. The `preflight` job then runs Gitleaks. A tripwire, not a sandbox. | built |
| `.github/workflows/coverage.py` | Reads the coverage mark from `evals/thresholds.yaml` (80 to 100) and fails closed on a missing or bad value | built |
| `.github/workflows/eval_gate.py` | Compares `agents-cli` eval results with the approved baseline and fails closed on missing, incompatible or regressed evidence | proposed: written, not wired. Nothing runs it until live evals are set up (E3, Q18) |
| `.github/workflows/copilot-setup-steps.yml` | Prepares Copilot's environment with pinned actions | built |
| `evals/` | Example cases, starter pass marks, baseline | 80% starter marks; the baseline needs AI Governance approval. The holdout set is a README only. |

### Harness CI (`.github/workflows/ci.yml`)

| Job | Does |
|---|---|
| `test-and-eval` (Python 3.11, 3.12, 3.13) | `ruff check`, `ruff format --check`, `codespell`, `ty check`, `pytest` (including the docs-link and site checks), dry-run evals, uploads the report |
| `secret_scan` | Gitleaks v8.30.1 over the PR commits |
| `codeql`, `dependency_review` | Run on public repos or when `GHAS_ENABLED=true` |
| `zizmor` | Checks the workflow files |

### Automations workflow (`.github/workflows/automations.yml`)

`workflow_dispatch` plus a `schedule` entry for each enabled schedule in `policy/automations.yaml` (a test keeps them equal; none is enabled yet). `permissions: {}`, one job with `contents: read`, and it runs `agentic-bootstrap automations fire` as a dry-run: it prints the issue and creates nothing until R2.

---

## Data and trust

```text
 untrusted:  issue text · CI output · repo files · model output (file names, plans)
 checked by: input guard · path checks · size caps · schema parsing · the gate
 trusted:    policy files (changed only by reviewed PRs) · the gate code
```

- The gate never reads a model's opinion as proof. It uses paths, diffs and check results.
- Traces and logs hold names, counts and sizes. They never hold file content, secrets or full issue bodies.
- Model calls go to Gemini Enterprise Agent Platform in an allowed Australian region. AI Studio keys are for local use only.

## Proposed, not built

These appear in the roadmap and in comments, but not as working code.

| Item | Roadmap code |
|---|---|
| Real GitHub client on a GitHub App | R2 (blocked) |
| Gate published as a required check; generated CODEOWNERS and ruleset | R1 |
| Durable ADK 2.0 workflow with saved sessions | R3 |
| Webhook receiver and queue | R4 |
| Kill switch and budgets (their caps also apply to automation-created tasks) | R5 |
| Opening automation issues for real (`create_issue`, `find_open_issues` on the GitHub App), and receiving a real alert | R2, R4 (alert source: Q28) |
| Reviewer sees the diff | R7 |
| Traces to Cloud Trace and an audit log in BigQuery | O1 |
| Live evals, holdout runner, real `evals_no_regression` (the comparator exists but is not wired) | E1, E3 |
| Storing scorer results, harvesting from low scores, calibrating scorers against human outcomes | O1, O3, Q30 |
| Intake agent, connector library, authoring, cross-model review, hosted trigger | I2 to I7 (I1, the request draft parser, is built) |
| Generated-project preflight command and acceptance test | H2 |
| Template based on existing reference agent template | W2 (blocked) |
| Split into control and implementation packages, with the five ports and import-boundary tests | CP1 (D-20, proposed) |
| Applying the BigQuery ledger dataset and its insert-only IAM (the schema, ledger code and fakes are built) | CP2 (takes over O1's audit log); `TODO(platform_team)` |
| Agent inventory with an accountable owner, RACI, risk tier and classification | CP3 (owner: Q38) |
| Stage-gate engine for all eight stages, merge gate unchanged as Verify × Decide | CP4 (D-22, proposed) |
| Reconciler: inventory and declarations compared with Agent Registry and Agent Gateway; drift opens an issue | CP5 |
| Platform evidence ingestion: Cloud Audit Logs, Gemini Enterprise usage audit logs, Cloud Trace and Antigravity logs joined to the ledger | CP6 |
| Generated Agent Registry entries, Agent Gateway and IAM access policies, with the audit-only (dry-run) shadow step | CP7 (D-21, proposed) |
| Governance metrics (unowned agents, drift, overdue access reviews, gate overrides) | O2 |
| Antigravity as a candidate builder | D-23 (proposed), D1 |
| Where the control plane runs (Cloud Run, Cloud SQL) | D-05, still a proposal |
| Delivery lanes and standards as policy data, with the `lane` CLI | DP2, DP3 (proposal; see [Delivery process](DELIVERY.md)) |
| Multi-agent template variant and a detector for new sub-agents or remote agent cards | DP4 |
| Agent identity integration | DP5 |
| External process orchestrator, lane-exit contract and runtime invocation contract | D-17, DP10, DP11 |

# Control plane

**A governance control plane for AI agents on Gemini Enterprise Agent Platform.**

The canonical description of **Agent Control Plane**: what it is, the words we use for it and the status of each
part. Its three pillars are **governance**, **observability** and **auditability and accountability**. Every
other doc and the site copy from this page. Where they disagree, the [roadmap](../ROADMAP.md) wins, then this page.

Everything here is **proposed** ([D-20](../ROADMAP.md#decisions) to [D-23](../ROADMAP.md#decisions)), except the code
split, which CP1 built: the code now sits in `app/harness/control_plane/` and `app/harness/factory/`, and tests enforce
the boundary. Later work (CP2 onwards) builds on it.

The project site's [How it works](../../site/how.html) page shows this page's content for readers who do not open
the repo. Keep the two in step.

Sections: [Story spine](#story-spine) · [Vocabulary](#vocabulary) · [Concept map](#concept-map) ·
[Three layers](#three-layers) · [Agents built elsewhere](#agents-built-elsewhere) ·
[DDRR](#ddrr-declare-decide-record-reconcile) · [Stage × DDRR matrix](#stage--ddrr-matrix) ·
[Metaphor](#metaphor) · [Evidence schema](#evidence-schema-sketch) ·
[Platform provides vs we build](#platform-provides-vs-we-build) · [What is not decided](#what-is-not-decided)

---

## Story spine

The story in seven sentences. The home page, the [README](../../README.md) and the [Vision](../VISION.md) reuse
these sentences, lightly edited. Do not write new versions elsewhere: change them here first.

1. Teams are building more and more AI agents, in many different ways.
2. Someone has to say what each agent may do, prove it was checked, and notice when what is live differs from what
   was approved.
3. Gemini Enterprise Agent Platform provides the enforcement: an identity for each agent (Agent Identity), a
   register of what it may reach (Agent Registry), and a gateway that enforces it (Agent Gateway).
4. Agent Control Plane is the control plane on top. It **declares** the rules as code, **decides** with plain
   code, **records** the evidence, and **reconciles** what is live against what was approved.
5. Agents reach production through one **golden workflow** of eight stages. The control plane applies those four
   steps at every stage.
6. A **reference implementation** shows one governed way to build an agent. Agents built elsewhere, such as in
   Gemini Enterprise or with Antigravity, are discovered through Agent Registry and onboarded into the inventory.
7. People stay accountable. Plain code decides what needs a person; people make the call.

The Gemini Enterprise app can be a front door for agents, but its availability in Australia is open
([Q37](../OPEN_QUESTIONS.md)). Mention it with that note, and never as the headline.

---

## Vocabulary

One word for each idea, on the site and in the project docs. `tests/site/test_vocabulary.py` fails on the
retired terms it lists.

| Use only | Retire or restrict |
|---|---|
| "Agent Control Plane", or "the control plane" | "Agentic Harness", or "the harness", as the product name. "Harness" stays only in folder and code names such as `app/harness/`, which CP1 reorganised |
| reference implementation | "implementation plane" in prose (the [concept map](#concept-map) gives it once, as the formal name), and "harness" for this layer |
| golden workflow, stage | "golden path", "paved road" |
| Declare, Decide, Record, Reconcile (DDRR) | Any other set of verbs |
| Google platform, or the Google product by name | "the cloud platform", or a Google service left unnamed |
| The four status labels: **built** · **against fakes** · **proposed** · **platform-provided** | Any other status wording |

The one example scenario is a **document-processing agent**: it reads incoming documents, extracts fields and
routes them for review. Use it wherever a doc or page needs an example. One metaphor is used, in three places
only: see [Metaphor](#metaphor).

### Status rule

A component gets the label of its **least-finished part**, plus a few words saying why. It reads the same on
every page.

| Status | Means |
|---|---|
| **built** | In the code, tested, and usable for real today (an offline tool or a policy file). |
| **against fakes** | In the code and tested, but only against scripted stand-ins: nothing is enforced live yet. |
| **proposed** | On the roadmap, not in the code. |
| **platform-provided** | Google runs it. We configure it and read its evidence. |

| Component | Status, as every page gives it |
|---|---|
| Policy as code (`policy/`) and its validation | **built** |
| Bootstrap CLI (`agentic-bootstrap new`, `check`, `plan`) | **built** |
| Merge gate | **against fakes** (logic built and tested; enforced once R1 lands) |
| Input guard | **against fakes** (Model Armor is called against a recorded fixture) |
| Issue-to-merge workflow | **against fakes** (runs end to end against scripted GitHub and builder stand-ins) |
| Evidence ledger, agent inventory, stage-gate engine, reconciler (CP2 to CP5) | **proposed** |
| Agent Identity, Agent Registry, Agent Gateway, Model Armor, Cloud Audit Logs | **platform-provided** |

---

## Concept map

Five questions, one answer each. Pages point here rather than explaining the ideas again.

| Question | Answer | Where it lives |
|---|---|---|
| Where? | Three layers: the Google platform, the control plane, the reference implementation (formally, the implementation plane) | Diagram on the home page and How it works; [Three layers](#three-layers) |
| When? | The golden workflow: eight stages. Lanes group stages (**proposed**) | The stage table ([`policy/golden_workflow.yaml`](../../policy/golden_workflow.yaml)) |
| How? | DDRR at every stage | [Stage × DDRR matrix](#stage--ddrr-matrix) |
| How risky is this change? | Risk tier 1 to 3, from the files changed | Merge gate page |
| How much does the gate trust itself? | Phase 1 to 4 (ships at phase 1) | Merge gate page |

Lanes and phases do not appear on the home page.

---

## Three layers

```ascii
 ┌─────────────────────────────────────────────────────────────────────────────────────┐
 │ GOOGLE PLATFORM (provided)                                                          │
 │ Gemini Enterprise · Gemini Enterprise Agent Platform · Agent Identity ·             │
 │ Agent Registry · Agent Gateway · IAM access policies · Model Armor ·                │
 │ Cloud Audit Logs · Cloud Logging · Cloud Trace · BigQuery · Antigravity             │
 └───────────────▲─────────────────────────────────────────────────▲───────────────────┘
                 │ configures, then reads evidence                 │ runs on
 ┌───────────────┴──────────────────────────────┐   ┌──────────────┴──────────────────────┐
 │ AGENT CONTROL PLANE (this repo's core)       │   │ REFERENCE IMPLEMENTATION (one       │
 │                                              │   │ governed way to build an agent)     │
 │ Declare   policy/ (policy as code)           │◄──│ bootstrap CLI · agent-template/     │
 │ Decide    stage gates, merge gate, tamper,   │   │ issue-to-merge workflow             │
 │           capability, residency (no LLM)     │──►│ triage / plan / review ADK agents   │
 │ Record    evidence schema, insert-only ledger│   │ builders (Copilot, Antigravity,     │
 │ Reconcile inventory vs Agent Registry and    │   │ sandbox) · intake agent ·           │
 │           Agent Gateway, drift opens issue   │   │ automations                         │
 └──────────────────────────────────────────────┘   └─────────────────────────────────────┘
        ▲ decisions                                     │ evidence and "may I?" requests
        └───────────────────────────────────────────────┘
```

| Layer | What it holds today | What it will hold | Depends on |
|---|---|---|---|
| **Control plane** | `policy/` (the declared source of truth), policy validation, the merge gate, the tamper and capability detectors, residency checks, RACI and risk tiers, the advisory scorers | The evidence ledger (CP2), the agent inventory (CP3), the stage-gate engine (CP4), the reconciler (CP5), platform evidence ingestion (CP6), generated gateway and access policy (CP7), governance metrics (O2) | Only its own code, `policy/` and the Google platform. **Never** the reference implementation. |
| **Reference implementation** | The bootstrap CLI, `agent-template/`, the issue-to-merge workflow, the triage, plan and review ADK agents, the builder adapters (Copilot, sandbox stub), automations | The intake agent (M9), Antigravity as a builder (D-23), a multi-agent template (DP4) | The control plane, through the contract below |

### The contract

The reference implementation **sends evidence** and **asks for decisions**. The control plane answers and
records. It never imports, calls or waits on the reference implementation, so it does not depend on how an agent
was built. Agents built elsewhere do not use these ports: they enter through Reconcile (see
[Agents built elsewhere](#agents-built-elsewhere)).

| Port | Direction | What crosses it |
|---|---|---|
| `DecisionPort` | reference implementation → control plane | "Stage *s*, these facts: what is the decision and who must approve?" Built (CP1): `MergeGateDecisions` calls `merge_gate.decide`, and the workflow asks through the port. |
| `AuditPort` | reference implementation → control plane | A versioned evidence record, written insert-only (CP2). Today trace events stay in memory. |
| `PolicyPort` | control plane, read-only | The declared policy at a pinned commit SHA. Built (CP1): `LocalPolicy` reads `policy/`. Nothing pins a commit yet (`TODO(AI governance team)`). |
| `InventoryPort` | control plane, read-only | One agent's accountability record, read-only. Built (CP3): `LocalInventory` and the `InMemoryInventory` fake. The schema and validator are built, but no entry is accepted until Q38 and Q41 are answered, so the inventory is empty. |
| `PlatformStatePort` | control plane ← Google platform, read-only | What is actually live in Agent Registry and Agent Gateway, for Reconcile. Proposed (CP5). |

The shared data types (`models.py`, `ports.py`) form the contract. The `app/harness/` folder name is a code name. The control
plane is `app/harness/control_plane/` and the reference implementation is `app/harness/factory/` ("factory" builds and
runs agents; `agent-template/` is what it renders into each new agent repository). Import-boundary tests keep them
apart: see [Boundaries](../ARCHITECTURE.md#boundaries).

### Where today's code sits

| Today | Layer | Notes |
|---|---|---|
| `policy/`, `app/harness/control_plane/policy.py`, `app/harness/control_plane/policy_validation/` | Control plane | Declare |
| `app/harness/control_plane/nodes/merge_gate.py`, `tamper_check.py`, `capability_check.py`, `diff_parse.py`, `app/harness/control_plane/residency.py`, `app/harness/control_plane/skills.py` | Control plane | Decide |
| `app/harness/control_plane/scorers.py`, `evals/scorers/` | Control plane | Advisory only, off the decision path (D-19) |
| `app/harness/control_plane/nodes/input_guard.py` | Control plane | A Decide check run inside the workflow; the scanners are adapters behind `InputScanner` |
| `app/harness/models.py`, `app/harness/ports.py` | Contract | Shared types and ports |
| `app/harness/factory/workflow.py`, `app/harness/factory/repo_context.py`, `app/harness/factory/adapters/`, `app/harness/factory/bootstrap/`, `app/harness/factory/automations.py`, `agent-template/` | Reference implementation | Automations stay the one way Reconcile raises work (D-18) |
| `evals/`, `tests/` | Control plane and reference implementation | They prove both behave |

---

## Agents built elsewhere

Agents are also built outside the reference implementation: no-code agents in Gemini Enterprise, and agents
built with Antigravity. They do not pass through this repo's golden workflow, so the stage gates from Frame to
Verify have not run on them. They are **not** governed like the reference implementation's agents.

**Today, Reconcile is the only control for them.** The path:

1. Agent Registry lists the agent. **platform-provided**
2. Reconcile finds an agent in Agent Registry with no inventory entry and opens an onboarding issue through an
   automation (CP5, CP8, D-18). **proposed**
3. The inventory entry arrives as a reviewed PR, naming the accountable owner, risk tier and allowed
   destinations (CP3). **proposed**
4. From then on the stage gates apply to its changes, and Reconcile compares it with its entry (CP4, CP5).
   **proposed**

What the Google platform enforces at run time (Agent Identity, IAM access policies, Agent Gateway) applies however
the agent was built. What the control plane adds, the declared owner, the gate decisions and the evidence, starts
only once the agent is onboarded.

---

## DDRR: Declare, Decide, Record, Reconcile

The four verbs the control plane applies at every stage.

| Verb | Means | Rule |
|---|---|---|
| **Declare** | State what must be true, as reviewed policy as code. | Declarations live in the repo, change only by a reviewed PR, and are tier 3 (D-02). |
| **Decide** | Deterministic gates check facts against the declarations. | No LLM, fail closed on missing evidence (D-01), only decide: GitHub and the platform enforce (D-03). |
| **Record** | Write what was decided, on what evidence, against which policy, to a versioned schema in an insert-only ledger. | No secrets, no full issue bodies, no sensitive tool payloads. |
| **Reconcile** | Compare what was declared with what is actually live in Agent Registry and Agent Gateway. | Read-only. Drift opens an issue through an automation (D-18). It never fixes anything itself. |

**DDRR complements the golden workflow; it does not replace it.** The golden workflow is the journey people take
(eight stages, who raises and who approves; lanes, which group stages, are **proposed**). DDRR is how the control plane governs each stage. Nobody is
trained on DDRR as a process: it is the vocabulary for the control plane's code and docs.

---

## Stage × DDRR matrix

Each cell says who does the work (a Google product or **us**) and its status, using the four labels in the
[status rule](#status-rule).

The merge gate is one cell: **Verify × Decide**. Reconcile runs continuously from **Register** onwards; before an
agent is registered there is nothing live to compare.

| Stage (lane) | Declare | Decide | Record | Reconcile |
|---|---|---|---|---|
| **Frame** (Prototype) | Us: the `AgentRequest` form, `spec.yaml` and the Mission Brief draft (I1). **built** | Us: the request parser's checks and `agentic-bootstrap check`; requester access is a fake (I7). **against fakes** | Us: a ledger record of the request, without its body (CP2). **proposed** | Not applicable: nothing is live yet. |
| **Register** (Harden) | Us: the agent inventory entry with accountable owner, RACI, risk tier and classification (CP3). **proposed** | Us: the stage gate refuses to provision an agent with no accountable owner (CP4). **proposed** | Agent Registry records the agent; Agent Identity gives it its identity. **platform-provided**. Us: a ledger row linking the two (CP2). **proposed** | Us: inventory vs Agent Registry (CP5). **proposed** |
| **Provision** (Harden) | Us: `agentic-bootstrap plan` lists the ordered cloud-project PRs; `policy/residency.yaml` lists the allowed regions. **built** | Us: residency checks and tier 3 for Terraform with `platform_team` approval. **built** | Cloud Audit Logs record the project changes. **platform-provided**. Us: ingestion and join (CP6). **proposed** | Us: declared region and project vs live (CP5). **proposed** |
| **Connect** (Harden) | Us: the spec's exact egress hosts and `policy/capabilities.yaml`; generated Agent Registry entries and Agent Gateway and IAM access policies (CP7). **proposed** | Agent Gateway and IAM access policies enforce at run time. **platform-provided**. Us: the capability check on PRs. **against fakes**. Gateway dry-run as the shadow step (CP7). **proposed** | Agent Gateway and Cloud Audit Logs. **platform-provided**. Us: ingestion (CP6). **proposed** | Us: capabilities vs Agent Gateway policy (CP5). **proposed** |
| **Build** (Prototype, Verify) | Us: `policy/routing.yaml`, `policy/skills.lock.yaml`, the plan-approval rule (D-04), the template. **built** | Us: the input guard (Model Armor against a fixture, Sunglasses) and plan approval. **against fakes**. Model Armor itself. **platform-provided** | Us: trace events, in memory today. **against fakes**. Antigravity audit logs and ADK traces in Cloud Trace (CP6, O1). **proposed** | Us: the builder used is an allowed builder (D-10, D-23) (CP5). **proposed** |
| **Verify** (Verify) | Us: `policy/risk_tiers.yaml`, the six required checks, the review checklist, eval thresholds and baselines. **built** | Us: **the merge gate** (tier, checks, tamper, new capabilities, reviewer lockout). **against fakes** until R1 publishes it as a required check | Us: every gate decision as an insert-only row (CP2, which takes over O1's audit log). **proposed** | Us: the GitHub ruleset and CODEOWNERS vs `policy/` (R1, CP5). **proposed** |
| **Release** (Harden) | Us: `product_owner` approval in `policy/raci.yaml`. **built** | Us: a release stage gate (CP4); deployment still needs explicit human approval. **proposed** | Us: the release review pack, generated from the ledger (W3). **proposed** | Us: the version live in Agent Runtime vs the approved commit (CP5). **proposed** |
| **Operate** (Operate) | Us: allowed models, hosts and tools, region and access-review dates in the inventory (CP3). **proposed** | Agent Gateway, IAM access policies and Model Armor at run time. **platform-provided**. Us: the kill switch for deployed agents (R5). **proposed** | Cloud Audit Logs, Gemini Enterprise usage audit logs, Cloud Logging and Cloud Trace. **platform-provided**. Us: ingestion and governance metrics (CP6, O2). **proposed** | Us: drift opens an issue through an automation (CP5, R8). **proposed** (R8 itself is dry-run only) |

---

## Metaphor

The project has one metaphor, used in exactly three places: the [story page](../../site/story.html), one teaser
sentence on the home page that links to it, and one paragraph of the [Vision](../VISION.md). The story page holds
its mapping to the parts above and says where it stops. Everywhere else, including this page, the matrix and the
roadmap, uses the plain words in the [vocabulary](#vocabulary). `tests/site/test_vocabulary.py` checks this.

---

## Evidence schema (sketch)

Built in CP2 as `evidence/v1` (`app/harness/evidence.py`, a strict Pydantic model: an unknown field is an error). One
record per decision or observation, written insert-only. A record never holds a secret, a credential, a full issue
body or a sensitive tool payload. The format is still **proposed** (D-07, D-20) until the owners sign off.

| Field | Type | Holds |
|---|---|---|
| `schema_version` | string | `evidence/v1`. A breaking change is a new version, never an edit. |
| `record_id` | string (UUID) | Unique per record. |
| `recorded_at` | timestamp (UTC) | When the control plane wrote it. |
| `stage` | enum | One of the eight golden-workflow stages. |
| `verb` | enum | `declare`, `decide`, `record` or `reconcile`. |
| `agent_id` | string | The inventory ID, and the Agent Identity principal once one exists. |
| `subject` | object | Repository, issue or PR number, commit SHA. Identifiers only. |
| `policy_sha` | string or null | The commit SHA of `policy/` the decision was made against. Null while policy is read from a working tree: nothing pins it to a commit yet (`PolicySource.commit_sha`, `TODO(AI governance team)`). Every gate record also holds `inputs.policy_hash`, a SHA-256 of the files under `policy/`. |
| `inputs` | object | Check names and states, changed paths, tier, findings by category, eval report hash. |
| `decision` | object | Outcome (for example `human_approval`), reasons, required approvers. |
| `actors` | list | Workload identities and GitHub team names that acted. Never a personal token. |
| `platform_refs` | list | Pointers into Cloud Audit Logs, Gemini Enterprise usage audit logs and Cloud Trace (log entry IDs, trace IDs) so CP6 can join them by agent ID, commit SHA and policy SHA. |
| `supersedes` | string or null | A correction points to the record it corrects. Nothing is updated or deleted. |

### What is recorded today

| Record | Stage and verb | Holds |
|---|---|---|
| One per merge-gate decision (`evidence/gate.py`) | Verify, Decide | The policy hash (and commit SHA once pinned), the tier, the outcome and reason, the required approvers, check names with pass or fail, input-guard findings (counts and rule IDs), tamper findings by category, model IDs by role, and the reviewer and builder IDs as actors. |
| One per advisory scorer result (`evidence/scores.py`) | Verify, Record | The scorer name, the rubric revision (a hash of the rubric text), the label, the score, and the rationale size-capped and redacted. No artefact text. |

`platform_refs` is empty today: O1 will put trace IDs there and CP6 the platform log IDs. `agent_id` is named by the
caller until the inventory exists (`TODO(CP3)`).

### Stores

`AuditPort` (in `ports.py`) has one method, `write`. There is no update and no delete. Two answers:
`JsonlLedger` (the default, and the only one tests use) and `BigQueryLedger` (`australia-southeast2`, behind the
`ledger` extra, with its client injected so CI never calls Google). Insert-only is enforced by IAM on the real table
(see [`deployment/terraform/README.md`](../../deployment/terraform/README.md)) and, in the fake, by refusing a repeated
`record_id` (under an exclusive file lock, so two writers cannot both insert it). The BigQuery ledger asks the client
where the dataset really is on its first write and refuses any location `policy/residency.yaml` does not allow. Every
ledger re-validates a fresh copy of the record at the write, because the nested lists and dicts of a frozen record can
still be changed. Free text is redacted and capped at 500 characters before a record is built (`evidence/redact.py`), and
each ledger re-checks the finished record and refuses one that looks like it holds a secret.

**Known limit, BigQuery:** streaming-insert de-duplication on `record_id` is best effort, so BigQuery does not give the
insert-once guarantee the JSONL fake does. Readers must treat `record_id` as the key and drop repeats. A durable
guarantee needs a different write path, such as a load job into a staging table and a keyed merge
(`TODO(platform_team)`).

### What a failed ledger write does

- **A gate decision fails closed (D-01).** The gate decides first; the workflow then writes the record *before* it acts
  on the decision. If the write fails, the step is escalated to a person with the reason "ledger write failed", and
  nobody is told the PR is ready. An unrecorded decision is never acted on. The record holds the decision the run acts on, including a
  reviewer-problem hold that turns a would-be merge into human approval (`decision.gate_outcome` then names the
  gate's own answer). Any failure while building or storing it, not only a ledger error, escalates with the exception
  type and no message. A healthy ledger changes nothing about the
  decision: a test runs the same cases with the ledger on and off and compares them.
- **A scorer record does not block.** A score is advisory (D-19), so a failed write is counted and reported by the
  eval runner and never raised.
- `TODO(AI governance team)`: confirm that blocking on a failed gate record is the intended policy, and whether an
  escalation caused by a ledger failure needs its own record once the ledger is back.

### Retention and read access

Both are defined here and their values are not set. `TODO(AI governance team)`: the retention period for evidence
records, and who may read the table (the writer service account reads dataset metadata for the location check and no rows; readers are for CP6 and
reviewers). `TODO(AI governance team)`: whether a scorer's rationale should be stored at all. It is redacted and capped
as the roadmap item says, but pattern matching cannot promise that no artefact text survives.

---

## Platform provides vs we build

Checked against Google's documentation on 15 December 2026. Where a claim could not be confirmed it says so and
points to an open question. Product names are Google's; "us" means this repo.

| Control | The platform provides | We build (control plane) | Source |
|---|---|---|---|
| Agent identity | **Agent Identity**: a strongly attested, cryptographic identity for each agent, based on SPIFFE (a SPIFFE ID per agent) with an auto-provisioned X.509 certificate, tied to the agent's lifecycle. | The agent inventory entry that says who is accountable for that identity, and the record linking the two (CP3, CP2). | [Agent Identity overview](https://docs.cloud.google.com/iam/docs/agent-identity-overview) |
| Approved destinations | **Agent Registry**: the central directory of approved agents, tools, MCP servers and endpoints. A destination must be registered before an IAM access policy can reference it. | Registry entries generated from the inventory and `policy/capabilities.yaml`, reviewed as a PR (CP7). | [Govern agents](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern) |
| Access | **IAM access policies**: grant agent identities access to platform APIs and registered destinations; anything not allowed is denied. | The policies, generated as code from the same declarations (CP7). | [Govern agents](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern) |
| Runtime enforcement | **Agent Gateway**: the entry and exit point for agent traffic, applying IAM and semantic governance policies and Model Armor screening. Its **audit-only** mode (`iamEnforcementMode: "DRY_RUN"`) logs evaluations without blocking. | The shadow step: run a new policy in audit-only mode, compare, then enforce (CP7). Reconcile live policy against the declaration (CP5). | [Govern agents](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern), [Agent Gateway overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview) |
| Prompt and response screening | **Model Armor**: screens prompts and responses for prompt injection, jailbreaks, sensitive data and malicious URLs, and integrates with Agent Gateway (same region). | The input guard already calls Model Armor behind the `InputScanner` port (S2, against a fixture). We declare which templates are required. | [Model Armor with Agent Gateway](https://docs.cloud.google.com/model-armor/model-armor-agent-gateway-integration) |
| Platform audit trail | **Cloud Audit Logs** for Agent Platform: Admin Activity (always on), Data Access (must be enabled) and System Event logs. | Log sinks into BigQuery, joined to the ledger by agent ID, commit SHA and policy SHA (CP6). | [Agent Platform audit logging](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/general/audit-logging) |
| Usage and observability | **Gemini Enterprise** usage audit logs in **Cloud Logging**, and traces and spans in **Cloud Trace**; full prompt and response logging is a separate setting. | Ingestion (CP6) and governance metrics such as unowned agents, drift, overdue access reviews and gate overrides (O2). | [Usage audit logs](https://docs.cloud.google.com/gemini/enterprise/docs/set-up-usage-audit-logs), [Observability settings](https://docs.cloud.google.com/gemini/enterprise/docs/manage-observability-settings) |
| Builder controls | **Antigravity** (desktop app, CLI, IDE extensions) under Gemini Enterprise: admin settings for sandbox mode, terminal execution, external web access, MCP server access, and prompt-and-response audit logging. | Antigravity as a candidate builder beside the GitHub Copilot coding agent (D-23), with its audit logs ingested (CP6). The builder's output still goes through the merge gate. | [Antigravity for enterprise](https://cloud.google.com/blog/products/ai-machine-learning/expanding-google-antigravity-for-enterprise-customers), [AI developer tools settings](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools-settings) |
| Agent hosting | **Agent Runtime** on Agent Platform (formerly Vertex AI Agent Engine); agents built with **ADK** and deployed with **Agents CLI** (`agents-cli`). | Nothing: the template targets them. Reconcile compares the version live in Agent Runtime with the approved commit (CP5). | [Agent locations](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/agent-locations), [Agents CLI](https://github.com/google/agents-cli) |
| Declared intent, decisions, evidence | Not provided. | **The control plane**: policy as code, the deterministic stage gates, the evidence ledger and the reconciler. | This repo |

### Regions

Only Australian regions are allowed (`policy/residency.yaml`). What Google's location pages showed for
`australia-southeast2` (Melbourne) on 15 December 2026:

| Product | `australia-southeast2` |
|---|---|
| Agent Identity | Listed as generally available ([locations](https://docs.cloud.google.com/iam/docs/agent-identity-locations)) |
| Agent Registry | Listed ([locations](https://docs.cloud.google.com/agent-registry/locations)) |
| Agent Runtime and Agent Gateway | Listed; Memory Bank is not supported there ([locations](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/agent-locations)). `TODO(platform_team)`: confirm Agent Gateway before relying on it (Q37). |
| Model Armor | Listed ([locations](https://docs.cloud.google.com/model-armor/locations)). `TODO(security)`: which features are available there (Q37). |
| Gemini Enterprise (the app) | Not shown: the [locations page](https://docs.cloud.google.com/gemini/enterprise/docs/locations) lists no Australian location. `TODO(platform_team)` (Q37). |
| Antigravity | Not confirmed. `TODO(security)` (Q36). |

---

## What is not decided

- Every decision here (D-20 to D-23) is **proposed** with an owner marked `TODO(owner)`.
- Whether the local-choice approach to agent identity and registration still holds now that Agent Identity and
  Agent Registry exist is for the platform and security teams to answer (Q39). This page does not answer it.
- Who owns the agent inventory (Q38).
- Antigravity's residency, and regional support for the governance products, are in
  [Open questions](../OPEN_QUESTIONS.md).

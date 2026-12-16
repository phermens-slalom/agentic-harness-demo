# Control plane

The canonical description of the pivot: this repo is becoming a **governance control plane on top of Gemini
Enterprise**, built with ADK. Its three pillars are **governance**, **observability** and **auditability and
accountability**. Every other doc and the site copy from this page. Where they disagree, the
[roadmap](../ROADMAP.md) wins, then this page.

Everything here is **proposed** ([D-20](../ROADMAP.md#decisions) to [D-23](../ROADMAP.md#decisions)). No code
has moved. The split is documented now so later work (CP1 onwards) has one place to start from.

The project site's [How it works](../../site/how.html) page shows this page's content for readers who do not open
the repo. Keep the two in step.

Sections: [Two planes](#two-planes) · [DDRR](#ddrr-declare-decide-record-reconcile) ·
[Stage × DDRR matrix](#stage--ddrr-matrix) · [The fleet metaphor](#the-fleet-metaphor) ·
[Evidence schema](#evidence-schema-sketch) · [Platform provides vs we build](#platform-provides-vs-we-build) ·
[What is not decided](#what-is-not-decided)

---

## Two planes

```ascii
 ┌─────────────────────────────────────────────────────────────────────────────────────┐
 │ GOOGLE PLATFORM (provided)                                                          │
 │ Gemini Enterprise · Gemini Enterprise Agent Platform · Agent Identity ·             │
 │ Agent Registry · Agent Gateway · IAM access policies · Model Armor ·                │
 │ Cloud Audit Logs · Cloud Logging · Cloud Trace · BigQuery · Antigravity             │
 └───────────────▲─────────────────────────────────────────────────▲───────────────────┘
                 │ configures, then reads evidence                 │ runs on
 ┌───────────────┴──────────────────────────────┐   ┌──────────────┴──────────────────────┐
 │ CONTROL PLANE (this repo's core)             │   │ IMPLEMENTATION PLANE (one reference │
 │                                              │   │ way to build agents)                │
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

| Plane | What it holds today | What it will hold | Depends on |
|---|---|---|---|
| **Control plane** | `policy/` (the declared source of truth), policy validation, the merge gate, the tamper and capability detectors, residency checks, RACI and risk tiers, the advisory scorers | The evidence ledger (CP2), the agent inventory (CP3), the stage-gate engine (CP4), the reconciler (CP5), platform evidence ingestion (CP6), generated gateway and access policy (CP7), governance metrics (O2) | Only its own code, `policy/` and the Google platform. **Never** the implementation plane. |
| **Implementation plane** | The bootstrap CLI, `agent-template/`, the issue-to-merge workflow, the triage, plan and review ADK agents, the builder adapters (Copilot, sandbox stub), automations | The intake agent (M9), Antigravity as a builder (D-23), a multi-agent template (DP4) | The control plane, through the contract below |

### The contract

The implementation plane **sends evidence** and **asks for decisions**. The control plane answers and records.
It never imports, calls or waits on the implementation plane, so an agent built in Gemini Enterprise or
Antigravity is governed in exactly the same way as one built by this repo's workflow.

| Port (planned, CP1) | Direction | What crosses it |
|---|---|---|
| `DecisionPort` | implementation → control | "Stage *s*, these facts: what is the decision and who must approve?" Today this is a direct call to `merge_gate.decide`. |
| `AuditPort` | implementation → control | A versioned evidence record, written insert-only (CP2). Today trace events stay in memory. |
| `PolicyPort` | control, read-only | The declared policy at a pinned commit SHA. Today `policy.py` loads it. |
| `InventoryPort` | control, read-only | One agent's accountability record (CP3). Not built. |
| `PlatformStatePort` | control ← Google platform, read-only | What is actually live in Agent Registry and Agent Gateway, for Reconcile (CP5). Not built. |

The shared data types (`models.py`, `ports.py`) form the contract. How the code is split into packages, and the
import-boundary tests that keep it split, are CP1. See [Architecture](../ARCHITECTURE.md) for today's layout.

### Where today's code sits

| Today | Plane | Notes |
|---|---|---|
| `policy/`, `app/harness/policy.py`, `app/harness/policy_validation/` | Control | Declare |
| `app/harness/nodes/merge_gate.py`, `tamper_check.py`, `capability_check.py`, `diff_parse.py`, `app/harness/residency.py`, `app/harness/skills.py` | Control | Decide |
| `app/harness/scorers.py`, `evals/scorers/` | Control | Advisory only, off the decision path (D-19) |
| `app/harness/nodes/input_guard.py` | Control | A Decide check run inside the workflow; the scanners are adapters behind `InputScanner` |
| `app/harness/models.py`, `app/harness/ports.py` | Contract | Shared types and ports |
| `app/harness/workflow.py`, `app/harness/nodes/repo_context.py`, `app/harness/adapters/`, `app/harness/bootstrap/`, `app/harness/automations.py`, `agent-template/` | Implementation | Automations stay the one way Reconcile raises work (D-18) |
| `evals/`, `tests/` | Both | They prove both planes behave |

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
(eight stages, lanes, who raises and who approves). DDRR is how the control plane governs each stage. Nobody is
trained on DDRR as a process: it is the vocabulary for the control plane's code and docs.

---

## Stage × DDRR matrix

Each cell says who does the work (a Google product or **us**) and its status.

| Status | Means |
|---|---|
| **built** | In the code, tested, and usable for real today (an offline tool or a policy file). |
| **against fakes** | In the code and tested, but only against scripted stand-ins: nothing is enforced live yet. |
| **proposed** | On the roadmap, not in the code. |
| **platform-provided** | Google runs it. We configure it and read its evidence. |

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

## The fleet metaphor

Each **agent is a car**. The control plane only earns its place once there are many cars on the road, which matches
the multi-agent target.

| Part | Maps to |
|---|---|
| Engine | Gemini models |
| Transmission | ADK |
| Standard chassis and factory line | The **implementation plane**: `agent-template/` and the bootstrap. Every car is built on the same chassis, with brakes, seatbelts and a black box fitted at the factory |
| Workshop crew and factory robots | Antigravity and GitHub Copilot, which build and modify cars |
| Driver | The work-item requester, who orders a car and decides where it goes |
| Number plates | Agent Identity |
| Vehicle register | Agent Registry |
| Road rules and toll gates | Agent Gateway and IAM access policies |
| Fleet operations centre | The **control plane**: the fleet logbook (agent inventory), roadworthy rules (Decide), black-box data and telematics (Record and observability), and spot checks for cars on the road without plates or outside their permit (Reconcile). It can also ground or recall a car (the R5 kill switch) |
| Order to keys handover | The golden workflow: Frame = order, Register = plates and registration, Provision = garage space, Connect = road access permits, Build = factory line, Verify = roadworthy inspection, Release = handover, Operate = on the road with servicing |
| Trim levels | The roadmap: more features each model year |

**Where the metaphor stops.** Drivers pick the destination but cannot remove the brakes. Human approvers are the
inspectors, and they stay accountable: the operations centre decides what needs inspecting, never whether a person
signs off. Use the metaphor on the site and in one paragraph of the [Vision](../VISION.md), nowhere else.

---

## Evidence schema (sketch)

A sketch for CP2, not a decided format. One record per decision or observation, written insert-only. A record
never holds a secret, a credential, a full issue body or a sensitive tool payload.

| Field | Type | Holds |
|---|---|---|
| `schema_version` | string | `evidence/v1`. A breaking change is a new version, never an edit. |
| `record_id` | string (UUID) | Unique per record. |
| `recorded_at` | timestamp (UTC) | When the control plane wrote it. |
| `stage` | enum | One of the eight golden-workflow stages. |
| `verb` | enum | `declare`, `decide`, `record` or `reconcile`. |
| `agent_id` | string | The inventory ID, and the Agent Identity principal once one exists. |
| `subject` | object | Repository, issue or PR number, commit SHA. Identifiers only. |
| `policy_sha` | string | The commit SHA of `policy/` the decision was made against. |
| `inputs` | object | Check names and states, changed paths, tier, findings by category, eval report hash. |
| `decision` | object | Outcome (for example `human_approval`), reasons, required approvers. |
| `actors` | list | Workload identities and GitHub team names that acted. Never a personal token. |
| `platform_refs` | list | Pointers into Cloud Audit Logs, Gemini Enterprise usage audit logs and Cloud Trace (log entry IDs, trace IDs) so CP6 can join them by agent ID, commit SHA and policy SHA. |
| `supersedes` | string or null | A correction points to the record it corrects. Nothing is updated or deleted. |

The ledger's first store is a JSONL fake; the planned adapter is BigQuery in `australia-southeast2` (CP2).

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

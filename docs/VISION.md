# Vision

**A governance control plane for AI agents on Gemini Enterprise Agent Platform.**

A short summary of what this repo is for, what is in each folder, and where it is heading.
New words are explained in the [Glossary](GLOSSARY.md). The canonical description of the pivot to a control plane
is [Control plane](tech/CONTROL_PLANE.md); this page is the summary.

## The idea in one paragraph

Teams are building more and more AI agents, in many different ways. Someone has to say what each agent may do,
prove it was checked, and notice when what is live differs from what was approved. Gemini Enterprise Agent
Platform ("Agent Platform" below) provides the enforcement: an identity for each agent (Agent Identity), a
register of what it may reach (Agent Registry), and a gateway that enforces it (Agent Gateway). Agent Control
Plane is the control plane on top. It **declares** the rules as code, **decides** with plain code, **records**
the evidence, and **reconciles** what is live against what was approved. It has three pillars: **governance**
(policy as code and deterministic gates, with no LLM in a decision), **observability** (collecting platform logs
and traces so governance can be measured) and **auditability and accountability** (an insert-only record of who
decided what, on what evidence, against which policy, and a named accountable owner for every agent).

Agents reach production through one **golden workflow** of eight stages, and the control plane applies those
four steps at every stage. This repo's issue-to-merge workflow is a **reference implementation**: one governed way
to build an agent. Agents built elsewhere, such as in Gemini Enterprise or with Antigravity, are discovered
through Agent Registry and onboarded into the inventory. The **merge gate**, the first piece of the control
plane to be built, stays exactly as it is and becomes one cell of the control plane. The **delivery process**
guides different people, including product managers, from idea to production in lanes (prototype, verify, then
harden). People stay accountable: plain code decides what needs a person, and people make the call. See
[Control plane](tech/CONTROL_PLANE.md), [Delivery process](DELIVERY.md) and [Personas](PERSONAS.md).

The split into three layers, the platform-first approach, and the stage-gate engine are **proposed**
([D-20, D-21 and D-22](ROADMAP.md#decisions)). Their owners have not signed off.

**Maturity.** This design comes from theory, documentation and experience. It has **not** yet been tested on
real work or deployed. Today the code runs against fakes. What is built is the policy files and the bootstrap CLI. The
merge gate (logic built and tested; enforced once R1 lands), the detectors and the issue-to-merge workflow run against fakes. The control plane's other parts (the
evidence ledger, the agent inventory, the stage-gate engine, the reconciler, platform evidence ingestion and
generated platform policy, the onboarding of agents built elsewhere and the access review) are **proposed** (CP0 to CP9
in the [Roadmap](ROADMAP.md)). No code has moved into a
separate control plane package yet. The security team members and the escalation process are unknown (Q19). The
lanes are a proposal that still needs an owner (Q20), and so is the owner of the agent inventory (Q38).

## The problem it solves

Agents are built in many tools by many people. Google's platform can enforce controls on them, but someone has to
decide what those controls should be, prove they are set, and show who is accountable.

| Without the control plane | With the control plane |
|---|---|
| Each team invents its own path to production. | One standard path: the **golden workflow** (eight stages). |
| An AI builder could change its own tests, rules or permissions. | Files that control the gate are always high risk and need people. |
| Missing evidence can look like a pass. | Missing evidence is a stop (**fail closed**). |
| Approvers are chosen by hand. | The gate works out who must approve from the files changed. |
| Data might leave Australia. | Only Australian regions are allowed. |
| Nobody can list the agents in use or say who owns each one. | An agent inventory with an accountable owner for every agent (proposed, CP3). |
| Platform controls are set by hand in a console, and nobody can show they are still set. | The controls are declared as reviewed code, generated, and compared with what is live (proposed, CP5 and CP7). |
| Decisions leave no durable trail. | Every decision is recorded to a versioned, insert-only ledger (proposed, CP2). |

The first five rows are built, against fakes. The last three are proposed. The control plane governs an agent
whatever tool built it: this repo's workflow, Antigravity or a team's own pipeline.

## The overall picture

Three layers. The **Google platform** runs agents and enforces controls. The **control plane** declares, decides,
records and reconciles. The **reference implementation** is one governed way to build agents. The control plane
never depends on the reference implementation. The diagram is adapted from [Control plane](tech/CONTROL_PLANE.md#three-layers).

```ascii
 GOOGLE PLATFORM (provided: we configure it and read its evidence)
 ---------------------------------------------------------------------------------------------------
 Gemini Enterprise · Gemini Enterprise Agent Platform · Agent Identity · Agent Registry · Agent Gateway
 IAM access policies · Model Armor · Cloud Audit Logs · Cloud Logging · Cloud Trace · BigQuery · Antigravity
                 ▲ configures, then reads evidence                                 ▲ runs on
                 │                                                                 │
 CONTROL PLANE (this repo's core)                          REFERENCE IMPLEMENTATION (one way to build)  
 -------------------------------------------------         -----------------------------------------------
 Declare    policy/ (policy as code)                       bootstrap CLI · agent-template/
 Decide     stage gates, MERGE GATE, tamper,        ◄───   issue-to-merge workflow
            capability, residency (no LLM)          ───►   triage / plan / review ADK agents
 Record     evidence schema, insert-only ledger            builders (Copilot, Antigravity, sandbox)
 Reconcile  inventory vs Agent Registry and                intake agent · automations
            Agent Gateway; drift opens an issue
                 ▲ decisions                                  │ evidence and "may I?" requests
                 └────────────────────────────────────────────┘

 Pillars: governance · observability · auditability and accountability
 Status:  built: policy/ and its validation. Against fakes (logic built and tested; enforced once R1 lands):
          the merge gate, tamper, capability and residency checks.
          Proposed: the other stage gates (CP4), the inventory (CP3), the ledger (CP2), Reconcile (CP5)
          and generated access policy (CP7).
```

The delivery process is what a person moves through. The control plane, and the merge gate inside it, checks each
step. The diagram below shows how a change travels today, from a team's spec to the merge gate. The merge gate
is one cell of the control plane: **Verify × Decide**. The delivery process is a proposal; the merge gate runs
against fakes.

```ascii
 DELIVERY PROCESS (proposed, see DELIVERY.md), run by an external process orchestrator (proposed, D-17)

   idea ─► PROTOTYPE ─► VERIFY ─► HARDEN ─► OPERATE
           demo-ready   MVP-ready

   people come in by orchestrator, issue form or CLI:
   product manager, application engineer, AI governance, security, platform, architecture
                  │
                  │  asks the control plane: "does this lane's exit pass?"  "what tier, who approves?"
                  ▼
 HARNESS (this repo: the controls, which stay as they are; the first part of the control plane)
 ---------------------------------------------------------------------------------------------------
 teams using this repo                       THIS REPO                                  GitHub and Google Cloud
 ------------------------                    ---------                                  -----------------------

 write a spec  ───────►  1. BOOTSTRAP  (agentic-bootstrap)
 (spec.yaml)                new   → makes an agent repo from agent-template/
                            check → policy checks
                            plan  → lists the ordered cloud-project PRs
                                         │
                                         ▼
 raise a GitHub  ─────►  2. ISSUE-TO-MERGE LOOP  (workflow)
 issue                      route → guard → triage → plan (+ human) ─►  Copilot builds a PR
                            ◄── CI feedback ◄── required checks ◄────   (GitHub Actions)
                            review (review checklist)
                                         │
                                         ▼
                         3. MERGE GATE  (plain code, no AI)
                            tier + checks + tamper + new capabilities
                                         │
              ┌───────────────┬──────────┴──────────┬───────────────┐
              ▼               ▼                     ▼               ▼
         auto_merge    human_approval        reject_to_planning   escalated
        (tier 1 only,   (named roles                (too big)     (a person
         phase 3-4)      must approve)                             looks)

 All of it is steered by  policy/  (YAML files, reviewed by people)
 and tested by            evals/   (golden tasks the checks must get right)
```

The target is a system of several agents that work together, not one small agent. Today `agent-template/`
generates a single starter agent. A multi-agent template variant is planned (DP4 in the [Roadmap](ROADMAP.md)).

### What is automated today, by stage

The eight stages of the golden workflow, the lane each belongs to, and what the control plane's code automates today:

| Stage | Lane | What the code automates today |
|---|---|---|
| frame | Prototype | Request form and offline draft parser (I1). No intake agent yet. |
| register | Harden | Nothing. Identity and support records are manual. |
| provision | Harden | `plan` lists the ordered cloud-project PRs. It writes no Terraform. |
| connect | Harden | The spec holds exact egress hosts. The tfvars PR is not built. |
| build | Prototype (sandbox) and Verify | Template and builder, against fakes. |
| verify | Verify | Required checks, review checklist and merge gate, against fakes. |
| release | Harden | Nothing. The review pack is planned (W3). |
| operate | Operate | Nothing. Monitoring is planned. |

The code covers **build** and **verify** in code. The bootstrap helps with the early stages
(it makes the repo and lists the cloud PRs). The other stages are still manual.

### Stage × DDRR matrix

**DDRR** is the control plane's four verbs: **Declare**, **Decide**, **Record** and **Reconcile**. It does not
replace the golden workflow. It says how the control plane governs each stage, and it is vocabulary, not a second
process to train people on. This is a compact version. The full matrix, with who does each piece of work and the
roadmap ID, is in [Control plane](tech/CONTROL_PLANE.md#stage--ddrr-matrix).

Status words: **built** (in code, tested, usable today), **against fakes** (in code, tested, nothing enforced
live), **proposed** (on the roadmap only) and **platform-provided** (Google runs it; we configure it and read its
evidence). "Us" means this repo.

| Stage (lane) | Declare | Decide | Record | Reconcile |
|---|---|---|---|---|
| frame (Prototype) | built | against fakes | proposed (CP2) | not applicable |
| register (Harden) | proposed (CP3) | proposed (CP4) | platform-provided (Agent Registry, Agent Identity); our ledger link proposed (CP2) | proposed (CP5) |
| provision (Harden) | built | built | platform-provided (Cloud Audit Logs); our ingestion proposed (CP6) | proposed (CP5) |
| connect (Harden) | proposed (CP7) | platform-provided (Agent Gateway, IAM access policies); our capability check against fakes | platform-provided; our ingestion proposed (CP6) | proposed (CP5) |
| build (Prototype, Verify) | built | against fakes; platform-provided (Model Armor) | against fakes; Antigravity and ADK traces proposed (CP6) | proposed (CP5) |
| verify (Verify) | built | **merge gate**: against fakes (logic built and tested; enforced once R1 lands) | proposed (CP2) | proposed (R1, CP5) |
| release (Harden) | built | proposed (CP4) | proposed (W3) | proposed (CP5) |
| operate (Operate) | proposed (CP3) | platform-provided; our kill switch proposed (R5) | platform-provided; our ingestion and metrics proposed (CP6, O2) | proposed (CP5, R8) |

Reconcile runs continuously from register onwards. Before an agent is registered there is nothing live to compare.

### A way to picture it

We build two things: the standard chassis (the reference implementation) and the fleet operations centre (the
control plane). Picture each agent as a car and the control plane as that operations centre. Agent Identity is the number
plate, Agent Registry the vehicle register, and Agent Gateway and IAM access policies the road rules and toll
gates. The reference implementation is the standard chassis and factory line, and the golden workflow is the path
from order to keys. The operations centre keeps the fleet logbook (the agent inventory), sets the roadworthy rules
(Decide), collects the black-box data (Record) and spot-checks for cars with no plates or outside their permit
(Reconcile). The picture stops at people: drivers choose the destination but cannot remove the brakes, and human
approvers are the inspectors, who stay accountable. The operations centre decides what needs inspecting, never
whether a person signs off.

## Platform scope

The control plane sits on Google's platform, and the system it governs is wider than one agent's code. Products
are named as Google names them. The platform facts come from Google's documentation, checked on 15 December 2026
([Control plane](tech/CONTROL_PLANE.md#platform-provides-vs-we-build) has the sources).

| Area | What it covers | Where it stands |
|---|---|---|
| Gemini Enterprise | The app where people discover, create, share and run agents, and the admin console for licences, security, observability and usage. Its usage audit logs go to Cloud Logging. | Platform-provided. We configure and read it; we do not build a second console (D-21, proposed). The app's location in `australia-southeast2` is not shown on Google's locations page (Q37) |
| Gemini Enterprise Agent Platform | Google's platform for building, scaling, governing and optimising agents, and the evolution of Vertex AI. Build: Agent Development Kit (ADK), Gemini models and Agent Runtime. Govern: Agent Identity, Agent Registry, Agent Gateway, IAM access policies and Model Armor. | Against fakes: the ADK adapters and the Model Armor scanner are built and tested (Model Armor against a recorded fixture only). Nothing is configured live yet. Generated platform policy is proposed (CP7) |
| Observability and audit | Cloud Audit Logs, Cloud Logging and Cloud Trace, joined to our ledger in BigQuery | Platform-provided logs. Our ingestion and join are proposed (CP6, O1). BigQuery is the proposed ledger store (D-07, CP2) |
| Builders | The GitHub Copilot coding agent (default) and Antigravity (desktop app, CLI, IDE extensions) as a candidate (D-23, proposed). Builder output goes through the merge gate whichever tool built it. | Against fakes: the Copilot adapter is tested with fakes. Antigravity's residency is not confirmed (Q36) |
| Hosting | Cloud Run, Cloud SQL and Cloud Tasks for the control plane's own runtime, and Agent Runtime for governed agents | Proposed (D-05 to D-07) |
| Integrations | A curated connector library so agents reach other systems only through reviewed connectors (D-14, I2), and an optional agent-to-agent protocol for a multi-agent core. How agents are invoked at runtime is open (Q22). | Proposed (I2, DP4, DP11) |
| Orchestration | An external process orchestrator that holds each idea-to-production journey as a long-running case, routes human tasks and is the UI for non-engineers. The control plane supplies deterministic evidence and decisions; GitHub enforces merges. | Proposed (D-17). Q21 is open. |
| Identity | A GitHub App and Workload Identity Federation for the control plane, and an Agent Identity and Agent Registry entry for each governed agent | Control plane identity: R2 is blocked. Agent identity integration: proposed (CP3, DP5, W4). Whether the local-choice approach still holds is open (Q39) |
| Adjacent technologies | The configuration database and support records, infrastructure as code, secret and dependency scanning | Proposed (W1, W4), except scanning, which is built (S1) |

Only Australian regions are allowed. Which governance products run in `australia-southeast2` is not fully
confirmed (Q37). Whether other adjacent technologies are in scope is for the owner to say (Q20).

## What each top-level folder holds

Layer is where the folder sits in the [split into three layers](tech/CONTROL_PLANE.md#where-todays-code-sits). The code
is split (CP1): `app/harness/control_plane/` and `app/harness/factory/`, with the shared types and ports between them.

| Folder or file | Layer | Holds | Why it exists |
|---|---|---|---|
| `app/harness/` | Control plane (`control_plane/`) and reference implementation (`factory/`) | The Python code: workflow, merge gate, detectors, adapters, bootstrap CLI | Runs the issue-to-merge loop and the bootstrap |
| `policy/` | Control plane | YAML rules: stages, roles, risk tiers, routing, regions, checklist, guard, allowlists, skills lock | The rules live as data so people can review them |
| `evals/` | Control plane and reference implementation | Golden tasks and the runner | Proves the checks still behave correctly when anything changes |
| `agent-template/` | Reference implementation | The starting repo for a new agent | Every agent starts with the same safe setup |
| `tests/` | Control plane and reference implementation | Unit and property tests, laid out like the code they check | Checks the code and the policy files |
| `deployment/terraform/` | Reference implementation | Notes on how the control plane is hosted | Cloud setup follows the same reviewed-PR rule |
| `sandbox/` | Reference implementation | A stub for an optional container builder | A possible fallback, not the default |
| `skills/` | Reference implementation | A note on where skills come from | Skills are pinned and reviewed |
| `scripts/` | Reference implementation | The end-to-end script and wrappers | A quick check that everything works together |
| `docs/` | Not code | These documents and the roadmap | Explains the repo and tracks the work |
| `site/` | Not code | A static project site (HTML, CSS, SVG) | A visual overview, published to GitHub Pages ([Site](tech/SITE.md)) |
| `.github/` | Reference implementation | The repo's own CI, the Pages deploy and the `AgentRequest` issue form | Lint, format, spelling, type check, tests, evals and security scans on every PR |
| `AGENTS.md`, `CLAUDE.md` | Not code | Rules for coding agents working on this repo | `CLAUDE.md` just imports `AGENTS.md` |
| `spec.yaml.example` | Reference implementation | Example input for the bootstrap | Shows the fields a team fills in |
| `pyproject.toml`, `uv.lock`, `Makefile` | Not code | Packaging, locked versions, shortcuts | |

## How this lines up with the direction

These rules come from [`AGENTS.md`](../AGENTS.md) and the README's ground rules. Each folder serves them.

| Rule | Where it shows up |
|---|---|
| The merge gate never calls an LLM | `app/harness/control_plane/nodes/merge_gate.py` |
| Google ADK is the only agent framework | The adapters, the template, and a check that rejects other frameworks |
| Never weaken a gate, threshold or golden task to pass a test | `evals/` and `AGENTS.md` |
| Policy and node changes need an eval | `policy/` and `evals/golden_tasks/` |
| Prompts and skills change behaviour, so pin and review them | `policy/skills.lock.yaml`, the control-files rule |
| No secrets in code or traces; GitHub App and WIF, no personal tokens | `deployment/terraform/README.md`, CI, trace design |
| Every change is a reviewed PR | The roadmap and the CI |
| Stay in Australian regions | `policy/residency.yaml`, `app/harness/control_plane/residency.py` |
| Configure and prove Google's controls; do not rebuild them (proposed, D-21) | [Control plane](tech/CONTROL_PLANE.md#platform-provides-vs-we-build) |

## Where things stand

The roadmap ([`ROADMAP.md`](ROADMAP.md)) is the source of truth. In short:

- **Built:** the policy files and their checks, the residency check, the bootstrap `new` and `check`, the template,
  the dry-run evals and the CI.
- **Against fakes (logic built and tested; not yet live):** the merge gate (enforced once R1 lands), the tamper and
  new-capability detectors, the input guard, the issue-to-merge workflow and the ADK adapters, and the `AgentRequest`
  form and offline parser (the hosted access lookup is I7).
- **Control plane, proposed:** the split into three layers (decisions D-20 to D-23), the evidence ledger
  (CP2, P0), the agent inventory (CP3, P0), the stage-gate engine (CP4), the reconciler (CP5), platform evidence
  ingestion (CP6) and generated Agent Registry, Agent Gateway and access policy (CP7). The code split and its import-boundary tests are built (CP1), and
  nothing is configured on Google's platform by this repo. D-20 to D-23 are proposed.
- **Phase:** the policy ships at **phase 1**: a person reviews every agent PR. Moving to a later phase
  needs agreed criteria. The roadmap has a draft (O3, proposed); owner assignment remains unresolved (Q10).
- **Built (plan only):** bootstrap `plan` lists the cloud-project PRs. It does not write the Terraform.
- **Blocked:** the real GitHub client (R2). GitHub's Copilot assignment API needs a kind of token that the
  "no personal tokens, installation token only" rule does not cover. The security team must decide.
  Several later items wait on it.
- **Proposed:** live evals, real traces and audit log, durable workflow and webhook ingress,
  the optional sandbox, and the later golden-workflow stages. Model Armor is wired in but has not been run live.

## What this repo is not

- Not the agents themselves. Those live in the repos it generates, or in whatever tool a team uses.
- Not a second console. Gemini Enterprise's admin console runs the controls. This repo is the policy-as-code
  and evidence layer that configures them and proves they work (D-21, proposed).
- Not tied to one builder. The control plane governs an agent whatever tool built it, so the workflow here is a
  reference, not a requirement.
- Not a replacement for people. Humans approve; the control plane only decides what needs approval.
- Not a second agent framework. ADK only.
- Not a deployment tool. Deployment is gated and needs explicit human approval.

## Where to go next

- The pivot in full: [Control plane](tech/CONTROL_PLANE.md)
- Words you do not know: [Glossary](GLOSSARY.md)
- How a person takes an idea to production: [Delivery process](DELIVERY.md) and [Personas](PERSONAS.md)
- How it is built: [Architecture](ARCHITECTURE.md)
- How it could be used: [Examples](EXAMPLES.md)
- Why choices were made: [Decisions](DECISIONS.md)
- What is still unknown: [Open questions](OPEN_QUESTIONS.md)

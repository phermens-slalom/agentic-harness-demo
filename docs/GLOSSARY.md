# Glossary

Plain-English meanings for the words, acronyms, teams and codes used in this repo.

How to read this page:

- **Plain English** lines say what a thing means in everyday words.
- **TODO: UNCONFIRMED** means the repo does not say, and we have not guessed.
- Where a word has two meanings in this repo, both are listed.
- Every table is in alphabetical order by its first column, so you can scan for a term. Add new terms in their sorted place.

Sections: [Acronyms](#acronyms) · [Teams and roles](#teams-and-roles) ·
[Core ideas](#core-ideas) · [The gate and its outcomes](#the-gate-and-its-outcomes) ·
[Safety words](#safety-words) · [Parts of the code](#parts-of-the-code) ·
[Google and GitHub products](#google-and-github-products) · [Roadmap codes](#roadmap-codes)

---

## Acronyms

| Term | Means | Plain English |
|---|---|---|
| **A2A** | Agent2Agent protocol | A standard way for one AI agent to talk to another. Not used by this repo. The roadmap says to wait until it is really needed. |
| **ADK** | Google Agent Development Kit | The one agent framework allowed in this repo. It is the toolkit that builds the AI agents. |
| **AGENTS.md** | A file name | A short instruction sheet for a coding agent. It lists the commands, rules and boundaries for a repo. |
| **AI governance team** | A generic role name | Reviews agent work against the review checklist. |
| **ASCII** | Plain text characters | Diagrams drawn with keyboard characters. |
| **CI** (1) | Continuous integration | Automatic checks that run on every pull request. |
| **CI** (2) | Configuration item | A record in the CMDB. The "AI Agent" CI is the record for one agent. |
| **cloud platform** | A generic platform term | The cloud services used by this project; specific services and constraints are described where relevant. |
| **CMDB** | Configuration management database | A register of systems and their configuration items. Each agent gets an "AI Agent" record. |
| **CODEOWNERS** | A GitHub file | A list that says which people or teams must review changes to which files. |
| **DDRR** | Declare, Decide, Record, Reconcile | The four things the control plane does at every stage of the golden workflow: state what must be true as reviewed policy (Declare), check it with plain code and no AI (Decide), write down what was decided and why (Record), and compare what was declared with what is actually live (Reconcile). Vocabulary for the control plane, not a second process. See [Control plane](tech/CONTROL_PLANE.md#ddrr-declare-decide-record-reconcile) (D-20). |
| **GHAS** | GitHub Advanced Security | A GitHub package with additional security scanning. Licensing and availability remain open questions (Q11). |
| **GHE.com** | GitHub Enterprise Cloud with data residency | GitHub's enterprise hosting where data stays in a chosen region. |
| **HCL** | HashiCorp Configuration Language | The language Terraform files are written in. |
| **HITL** | Human in the loop | A person must approve before the work goes on. |
| **IAM** | Identity and Access Management | Who or what is allowed to do what in a cloud system. |
| **LLM** | Large language model | The AI model (here, Gemini) that reads and writes text. |
| **MCP** | Model Context Protocol | A standard way to plug tools into an AI agent. Optional here. If used, it needs review. |
| **OIDC** | OpenID Connect | How a GitHub job proves who it is to Google Cloud, without a stored password. |
| **PR** | Pull request | A proposed change to the code that others review before it is merged. |
| **RACI** | Responsible, Accountable, Consulted, Informed | An adaptable policy format for recording who does, owns, advises and is informed. The example configuration is [`policy/raci.yaml`](../policy/raci.yaml). |
| **REST** | Representational State Transfer | A common way for programs to talk over the web. |
| **SHA** | Secure hash (git commit ID / file fingerprint) | A long code that identifies one exact version of something. "Pin to a SHA" means "use this exact version, never a moving one". |
| **WIF** | Workload Identity Federation | A way for GitHub jobs to get short-lived Google Cloud access without keys or passwords. |
| **YAML** | A text format | The format used for the policy files in `policy/`. |

---

## Teams and roles

These are the six role IDs in [`policy/raci.yaml`](../policy/raci.yaml). They are the words the gate
uses when it names who must approve.

| Role ID | Team | What the repo says they do |
|---|---|---|
| `ai_governance` | AI governance team | Owns the golden workflow, the template and the review checklist. Always an approver on agent PRs. |
| `app_team` | Application team | Builds and owns one agent. Raises the work. Always an approver on agent PRs. |
| `architecture` | Architecture | Reviews before production. |
| `platform_team` | platform team | Reviews Terraform (`*.tf`) changes. The illustrative `workload-infrastructure` repository and `platform.tf` filename do not assert an actual repository layout. |
| `product_owner` | Product Owner | Approves production deployment. |
| `security` | security team | Approves changes to the files that steer or control agents, IAM files and sensitive areas. |

Other team words you will see:

| Term | Plain English |
|---|---|
| **Agent teams / app teams** | The teams that build agents using the reference implementation. |
| **platform team ingress route** | The network path for GitHub events to reach this repo. Not yet agreed. |
| **security team** | Named in the roadmap as the owner of several security decisions. TODO: UNCONFIRMED whether this is the same group as the `security` role. |

---

## Core ideas

| Term | Plain English |
|---|---|
| **Agent** | An AI program that can use tools and make choices. This repo has agents that plan and review. The generated agent repos hold the agents that the app teams build. |
| **Agent Control Plane** | This project: a governance control plane for AI agents on Gemini Enterprise Agent Platform. It declares the rules as code, decides with plain code, records the evidence and reconciles what is live against what was approved. |
| **Agent inventory** | Schema, validator and read-only port built; no entries yet, as the accountable-owner role is open (CP3, Q41). One reviewed record per agent: its accountable owner, RACI, risk tier, lane, data classification, allowed models, hosts and tools, eval baseline and region. |
| **AgentRequest** | A GitHub issue, raised with the issue form, that asks for a new agent. This repo turns it into an untrusted draft (a Mission Brief, a review-only spec and a list of missing fields). A draft grants nothing. |
| **Allowed regions** | `australia-southeast1` (Sydney) and `australia-southeast2` (Melbourne), listed in [`policy/residency.yaml`](../policy/residency.yaml). |
| **Baseline** | The last accepted eval results. A new PR may not do worse than it. |
| **Build stage / Verify stage** | Build: an agent writes the change. Verify: checks and a review decide if it can merge. |
| **Classification** | A label for how sensitive an agent is. TODO: UNCONFIRMED the list of values; the example uses `internal`. |
| **Connector library** | Planned (I2). A fixed, reviewed set of ways for generated agents to reach other systems. Anything outside it goes to a person. |
| **Control plane** | The layer of Agent Control Plane that governs agents, whoever built them: policy as code, the deterministic gates, RACI and risk tiers, the advisory scorers, and the planned evidence ledger, agent inventory, reconciler and governance metrics. It never depends on the reference implementation. Proposed (D-20); see `docs/tech/CONTROL_PLANE.md`. |
| **Coverage / Quality** | Two required checks in generated repos. Coverage enforces a minimum share of agent code run by tests (80% to start). Quality runs the style, complexity and type checks. |
| **Delivery process** | The path a person follows from idea to production, in lanes, with exit requirements. It sits on top of this repo. Proposed; see [`DELIVERY.md`](DELIVERY.md). |
| **Demo-ready** | The Prototype exit: the agent runs in the sandbox against synthetic data, works through the main cases of the drafted golden data set, and the hypotheses are visible. A recorded demo is the evidence. Not secure, reviewed or connected to real systems. |
| **Division** | The business area that owns an agent. |
| **Drift** | A difference between what was declared (the agent inventory, `policy/`) and what is actually live in Agent Registry or Agent Gateway. Reconcile looks for it; finding it opens an issue (planned, CP5). |
| **Dry-run eval** | An eval that uses scripted fakes. It is free and fast. |
| **Egress host** | A website or service that an agent is allowed to call out to. The spec lists exact host names only. |
| **Escalate** | Stop and hand the task to a person. |
| **Evals** | Tests of how an AI behaves (not just whether code runs). |
| **Evidence ledger** | Built against fakes (CP2). An insert-only store of `evidence/v1` records: what was decided, at which stage, on what evidence, against which policy. There are a local JSONL file (the default) and a BigQuery adapter (`australia-southeast2`, not applied). Nothing in it is edited or deleted; a correction is a new record. No secrets or full issue bodies. |
| **Exit requirement** | What must be true before work leaves a lane. Each one is enforced by an existing control, or marked Not built with its roadmap ID. |
| **Generated agent / agent repo** | A new repo this repo creates from `agent-template/` for one agent. |
| **Global endpoint** | A cloud address with no fixed location. Never allowed. |
| **Golden data set** | In a generated agent: the cases that verification judges the agent against (the same idea as the golden set, used as a lane exit). Not this repo's own golden tasks. |
| **Golden set** | In a generated agent: example cases for the agent's own behaviour. |
| **Golden task** | A saved example case used to test this repo. It says what the right outcome is. |
| **Golden workflow** | The one standard way an agent reaches production. It has eight stages: frame, register, provision, connect, build, verify, release, operate. The control plane applies DDRR at every stage. Defined in `policy/golden_workflow.yaml`. |
| **Harness** | The project's old name. Say Agent Control Plane, or the control plane. "Harness" stays only in folder and code names such as `app/harness/`, which CP1 split into `control_plane/` and `factory/`. |
| **Holdout** | Secret test cases the coding agent never sees. Described in the template; the runner is still to be built (E3). |
| **Implementation plane** | The formal name for the reference implementation, used once in the concept map in `docs/tech/CONTROL_PLANE.md`. In prose, say reference implementation. |
| **Intake agent** | Planned (M9). An agent that would interview the requester on the issue and open a PR for the agent they need. It only raises PRs and never approves or merges. |
| **Issue-to-merge loop** | The part of this repo that turns a GitHub issue into a merged change. It covers the Build and Verify stages only. |
| **Landing zone** | The ready-made cloud setup that new projects are placed in. Referred to for WIF and for provisioning. |
| **Lane** | Proposed. A group of golden-workflow stages in the delivery process: prototype, verify, harden or operate. Each has exit requirements. A lane never switches off a deterministic control. |
| **Lint** | An automatic style and error check on code. |
| **Live eval** | An eval that calls real models. It costs money and needs approved cloud access. Not built yet. |
| **Mission Brief** | A short document that states what an agent is for, who uses it, what data it uses and which hosts it calls. Its test ideas become eval criteria. |
| **MVP** | A minimum viable product. In the delivery process, **MVP-ready** is the Verify exit: golden data set and evals pass with no regression, coverage and quality are met, the review checklist is clean, and the agents meet their success criteria in the intended non-production environment. MVP-ready is what starts Harden, where formal security work happens (proposed). |
| **Onboarding steps (13)** | The 13 example steps in the adaptable RACI configuration. The eight stages group them. |
| **Opportunity Canvas** | Drafted in the Frame stage. TODO: UNCONFIRMED what it contains. |
| **Persona** | A kind of person who works with this repo and delivery process, described by role: product manager, application engineer, AI governance, security or platform. See [`PERSONAS.md`](PERSONAS.md). |
| **Phase** | How much the gate trusts itself. Phase 1: a person reviews every agent PR. Phases 3 and 4: the lowest-risk changes may merge by themselves. The file ships at phase 1. |
| **pinned skills repository** | The configured source of approved skills. This repo does not copy skills in; it reads a pinned checkout. |
| **Pinning** | Locking to one exact version so nothing changes without a reviewed PR. |
| **Plan approval** | A person approves the plan before the builder starts. |
| **Preflight** | The first job in a generated repo's checks. It inspects a candidate checkout without running it, using trusted code from the base revision. A tripwire, not a sandbox. |
| **Provision** | Create the cloud project and its settings for an agent. |
| **Reconcile** | The fourth DDRR verb. Read-only comparison of what was declared with what is live in Agent Registry and Agent Gateway. Drift opens an issue through an automation; Reconcile never fixes anything itself. Planned (CP5). |
| **Reference implementation** | One governed way to build an agent: the bootstrap CLI, `agent-template/`, the issue-to-merge workflow, the triage, plan and review agents, the builders, the intake agent and automations. It sends evidence to the control plane and asks it for decisions. Agents built elsewhere are onboarded through Reconcile instead. Proposed (D-20). |
| **Registry entry** | A record for each allowed egress host in the Agent Registry. |
| **Required checks** | Six automatic checks every agent PR must pass: `lint`, `tests`, `coverage`, `quality`, `evals_no_regression`, `secret_scan`. |
| **Residency (data residency)** | Keeping data and AI processing inside allowed places. Here: Australian regions only. |
| **Runbook** | A how-to-operate guide for one agent: what it does, how to spot faults, how to roll back. |
| **Skill** | A text file of guidance that changes how an agent behaves. It does not give the agent any new powers. |
| **Skills lock** | [`policy/skills.lock.yaml`](../policy/skills.lock.yaml): the exact approved version and fingerprint of each skill. Empty today. |
| **Spec (`spec.yaml`)** | A small file with the facts the bootstrap needs: name, division, owner, sponsor, classification, description, and optional location, environments and egress hosts. |
| **Sponsor** | The business person who backs an agent. |
| **Stage** | One step of the golden workflow. |
| **Stage-gate engine** | Planned (CP4, D-22). Deterministic gate decisions for every stage of the golden workflow, not only Verify. The merge gate stays exactly as it is, as the Verify stage's decision. |
| **Status labels** | The four labels for how finished a part is: built, against fakes, proposed and platform-provided. A component gets the label of its least-finished part, plus a few words saying why. See the status rule in `docs/tech/CONTROL_PLANE.md`. |
| **Threshold** | A pass mark for an eval. The business owner sets it, not the builders. |
| **Tier** | How risky a change is. Tier 1 is low (tests and docs). Tier 2 is the default. Tier 3 is high (controls, Terraform, IAM, production, sensitive areas, agent instructions). |
| **TODO(owner)** | A marker for a decision that needs an accountable role or owner. Do not guess; keep it unresolved until assigned. |
| **TODO: UNCONFIRMED** | A marker used in these docs for facts that the repo does not confirm. |
| **Trace** | A step-by-step log of what this repo did on one task. |

---

## The gate and its outcomes

The **merge gate** ([`merge_gate.py`](../app/harness/control_plane/nodes/merge_gate.py)) is plain code. It never calls an LLM.

| Outcome | Plain English |
|---|---|
| `auto_merge` | The change may merge without a person. Only for tier 1, only at phase 3 or 4, and only if nothing new was detected. |
| `escalated` | Something is wrong or unknown (failed or missing check, tampering, a blocked input). A person must look. |
| `human_approval` | A named set of people must approve before it merges. |
| `ignored` | The issue has no `agent:*` label, so this repo does nothing. |
| `reject_to_planning` | The change is too big (over 400 lines). Split it and plan again. |

| Term | Plain English |
|---|---|
| **Approvers** | The roles that must sign off. The gate works them out from the changed file paths. |
| **Capability check** | Looks at a change for newly added models, hosts, regions, data stores, dependencies or tool and protocol links. It adds approvers. It never approves or blocks by itself. |
| **Fail closed** | When unsure, stop. Missing evidence counts as a failure, never as a pass. |
| **Harness controls** | Files that control the gate or agent behaviour (workflows, CODEOWNERS, policy, skills, prompts, eval thresholds). Always tier 3, never auto-merged. |
| **Privileged YAML** | Config files that grant access. TODO: UNCONFIRMED which files count (Q1). |
| **Reviewer lockout** | The agent that built a change cannot approve it. |
| **Tamper check** | Looks at a change for signs the agent weakened its own tests or evals (deleted tests, added skips, lowered thresholds). |

---

## Safety words

| Term | Plain English |
|---|---|
| **Adversarial task** | A golden task that tries bad behaviour to prove this repo catches it. |
| **Alert payload** | The data an alert carries. It is untrusted: only allowlisted, size-capped fields reach an issue, after an input-guard scan (surface `alert`). |
| **Automation** | A schedule or an alert that opens one GitHub issue and does nothing else. The issue has an existing `agent:*` label and an `automation:<name>` label, and then goes through the same checks and approvals as any issue. It cannot set a model, skills, budgets, phase, tier or approvers. See [Automations](tech/AUTOMATIONS.md) (R8, D-18). |
| **CodeQL / dependency review** | GitHub code-scanning and dependency checks. They run on public repos or when `GHAS_ENABLED=true`. |
| **Composite scanner** | Runs Model Armor and Sunglasses on the same text. Blocked if either blocks. A scanner that errors counts as a block. |
| **Enforce mode** | A match, crash or incomplete scan stops the task. |
| **GitHub App** | The way this repo acts on GitHub. No personal access tokens. |
| **Gitleaks** | A tool that finds secrets (keys, passwords) in code. Used in CI. |
| **Input guard** | A scan of untrusted text before an LLM reads it. Ships in `shadow` mode. |
| **Known gap** | A documented miss. It is reported as open and must be removed once it is fixed. |
| **Least privilege** | Give only the access that is needed and no more. |
| **Model Armor** | A Google Cloud service that screens prompts and replies for prompt injection and other risks. The main scanner (S2). Wired in and tested with a fixture. Not run against the live service yet. |
| **ModelArmorPlugin** | The part of ADK that screens a model's input and replies with Model Armor. Registered on this repo's own ADK app. |
| **Prompt injection** | Text that tries to give an AI new orders (for example "ignore previous instructions"). |
| **Provenance label** | The `automation:<name>` label that says which automation opened an issue. It gives no extra trust and does not route on its own. |
| **Reward hacking** | An agent passing its checks by cheating (for example by editing the tests) rather than by doing the work. |
| **Sampling rate** | The percentage of runs a scorer grades, from 0 to 100 (default 100; 0 turns it off). Which runs are picked comes from a hash of the task id and the scorer name, so the same run is always in or out. |
| **Scorer** | A written rubric that an LLM applies to one finished run, returning a label, its score and a short rationale. It is advisory and sampled: a score never changes a decision, approval, tier or approver, and the merge gate never calls an LLM (D-19). See [Scorers](tech/SCORERS.md) (O4). |
| **Secret** | A password, key or token. Never kept in code, traces or audit records. |
| **Shadow mode** | Record what would have been blocked, but let the task continue. Used while we learn about false alarms. |
| **Sunglasses** | The pattern-matching scanner used by the input guard. A cheap tripwire, not a full defence. |
| **Template (Model Armor)** | A saved set of Model Armor settings in one cloud region. Not the same as `agent-template/`. |
| **zizmor** | A tool that checks GitHub workflow files for security mistakes. |

---

## Parts of the code

| Term | Plain English |
|---|---|
| **Adapter** | A real part that plugs into a port (for example the ADK agents or the Copilot builder). |
| **`agents-cli`** | Google's command-line tool for agent projects (lint, evals, scaffold, deploy). |
| **Bootstrap** | The `agentic-bootstrap` command with three stages: `new` (make an agent repo), `check` (policy checks), `plan` (the ordered PRs for a cloud project). |
| **Builder** | The part that writes the code change. Default: GitHub Copilot. |
| **e2e script** | `scripts/e2e.py`: runs this repo end to end, then cleans up. |
| **Fake** | A scripted stand-in used in tests and dry-run evals. No network. |
| **Hypothesis** | A Python library that tests rules across many generated inputs (property tests). |
| **Port** | A named slot in the code (such as `GitHubPort`) that real or fake parts plug into. Lets the workflow stay the same when parts change. |
| **Pydantic** | A Python library that checks data has the right shape. |
| **Repo context** | AGENTS.md, the file tree and a few named files, read-only, size-capped and scanned, given to the planner and reviewer. |
| **Sandbox** | An optional, not-yet-built way to run a build in a Cloud Run Job. Not the default. |
| **Template (`agent-template/`)** | The starting repo that `new` copies for each agent. |
| **Triager / Planner / Reviewer** | The three LLM roles: size the issue, write the plan, review the result. |
| **ty / ruff / codespell** | Type checker, style checker and spell checker. |
| **`uv`** | A Python tool for installs and environments. |

---

## Google and GitHub products

| Term | Plain English |
|---|---|
| **Agent Gateway** | Google's entry and exit point for agent traffic on Gemini Enterprise Agent Platform. It applies IAM and semantic governance policies and Model Armor screening, and has an audit-only (dry-run) mode. |
| **Agent Identity** | Google's identity for each agent: a strongly attested, cryptographic SPIFFE ID with its own certificate, used for authentication, access control and auditing. |
| **Agent Registry** | Google's central directory of approved agents, tools, MCP servers and endpoints. An IAM access policy can only point at something registered. |
| **Agent Runtime** | Google's managed runtime for deployed agents on Gemini Enterprise Agent Platform (formerly Vertex AI Agent Engine). The deployment target in the template. |
| **AI Studio key** | A simple API key for Gemini. Allowed for local development only (`HARNESS_ENV=local`). |
| **Antigravity** | Google's agentic development tool: a desktop app, a CLI and IDE extensions, managed under Gemini Enterprise (sandboxing, web and MCP access, audit logging). A candidate builder beside Copilot (D-23); its Australian residency is not confirmed (Q36). |
| **Check run** | A single status line on a PR. |
| **Cloud Audit Logs** | Google Cloud's audit trail. Agent Platform writes Admin Activity (always on), Data Access (must be switched on) and System Event logs. Planned to be joined to the evidence ledger (CP6). |
| **Cloud Logging** | Google Cloud's log store. Gemini Enterprise writes its usage audit logs there. Planned to be brought into BigQuery (CP6). |
| **cloud platform module** | A Terraform module for cloud resources. |
| **Cloud Run** | Google Cloud's service for running containers. The roadmap proposes it to host this repo (not yet agreed). |
| **Cloud SQL / Cloud Tasks / Cloud Trace / BigQuery** | Google Cloud database, task queue, tracing and data warehouse. Proposed in the roadmap; none are built. |
| **`copilot-setup-steps.yml`** | A workflow file that prepares Copilot's work environment. |
| **Custom agent profile** | A file in `.github/agents/` that tells Copilot how to behave in this repo. |
| **existing reference agent template** | A generic reference to a possible template source. Access and use remain unconfirmed (Q6). |
| **External process orchestrator** | A proposed category of tool (D-17) that would run the delivery process as long-lived cases mixing agents, APIs and people, with human tasks, SLAs and an audit trail. This repo supplies evidence and decisions and GitHub enforces merges. W5 keeps a port ready. No product or adoption decision is recorded. See Q21. |
| **Firewall allowlist (Copilot)** | A list of hosts Copilot may reach. Set in GitHub settings, not in a repo file. |
| **Gemini** | Google's AI models, used for triage, planning and review. |
| **Gemini CLI** | A Google coding-agent tool named as an option for the optional sandbox builder. |
| **Gemini Enterprise** | Google's enterprise app where people discover, create, share and run agents, with an admin console for licences, security, observability and usage. The control plane sits on top of it (D-20, D-21). |
| **Gemini Enterprise Agent Platform** | Google's platform for building, scaling, governing and optimising agents (Agent Platform for short), the evolution of Vertex AI. Its governance products include Agent Identity, Agent Registry, Agent Gateway, IAM access policies and Model Armor. |
| **GitHub Copilot coding agent** | GitHub's AI that takes an issue and opens a PR. The default builder. |
| **IAM access policies** | Google Cloud policies that grant an agent identity access to platform APIs and registered destinations. Anything not granted is denied. Planned to be generated from the agent inventory and `policy/capabilities.yaml` (CP7). |
| **memory service** | An optional service whose regional availability remains unconfirmed. |
| **Ruleset / branch protection** | GitHub rules that block merges until checks pass. Planned (R1). |
| **Secret Manager** | Google Cloud's store for secrets. |
| **Terraform** | A tool that sets up cloud resources from text files. |
| **Vertex AI** | Google Cloud's former name for its AI platform, now part of Gemini Enterprise Agent Platform (April 2026). Some code, settings and pages still use the old name. |
| **`workload-infrastructure` repository** | An illustrative repository name only. The actual repository and layout remain unconfirmed (Q12). |

---

## Roadmap codes

The roadmap ([`ROADMAP.md`](ROADMAP.md)) numbers its work. Each code is stable.

| Code | Plain English |
|---|---|
| **A1 … A3** | Generated-agent items: authorisation boundary, telemetry, governed skill. |
| **CP1 … CP7** | Control plane MVP items: package boundary, evidence schema and ledger, agent inventory, stage-gate engine, reconciler, platform evidence ingestion, gateway and access policy as code. |
| **D-01 … D-23** | Decisions. Short design choices with a reason and an owner. See [`DECISIONS.md`](DECISIONS.md). |
| **D1** | Builder residency (not the same as the `D-` decisions). |
| **DP1 … DP11** | Delivery-process items in M10 to M12: this documentation (DP1), lane and standards policy files, the `lane` CLI, a spec-gap skill, the E2 priority change, the D-16 policy change, the lane-exit contract, a multi-agent template variant, identity integration, the runtime invocation contract, and the pilot. Not the same as the `P0 / P1 / P2` priorities. |
| **E1 … E4** | Evals: live replay, reviewer defects, real template evals, evidence for skill and prompt changes. |
| **G1 … G7** | Gate items: fail closed, control files in tier 3, tamper detection, plan approval, path matching, least-privilege CI, policy validation. |
| **H0 to H7** | Hygiene items: the repo guide (H0), CI and repo tidy-up (H1), the generated-project preflight and acceptance test (H2), the agents-cli follow-up (H3), prompts and agent signals (H4), a weekly docs-drift automation (H5), architecture tests with fix messages (H6), and doc-freshness checks (H7). |
| **I1 … I7** | Agent intake items: request form and parser, connector library, intake agent, authoring, cross-model review, tailoring through comments, hosted trigger. |
| **M0 … M12** | Milestones (groups of work). M0 makes the gate trustworthy; M8 gets a generated agent ready for the pilot; M9 lets a person request an agent and get a governed PR; M10 builds the delivery process, M11 the platform scope, and M12 pilots them on real work. |
| **O1 … O6** | Observability: traces and audit, metrics, shadow gate and phase promotion, advisory scorers, scorer calibration from disagreements, a findings ledger with recurrence counts. |
| **P0 / P1 / P2** | Priority: before the agent discussion, before the pilot agent, after the pilot. |
| **Q1 … Q40** | Open questions for this project. See [`OPEN_QUESTIONS.md`](OPEN_QUESTIONS.md). |
| **R1 … R9** | Runtime items: GitHub checks and CODEOWNERS, real GitHub client, durable workflow, ingress queue, controls, hardened ADK adapters, reviewer sees the diff, automations, the approved plan pinned by hash. |
| **S / M / L** (size) | Up to half a day, up to two days, more than two days. |
| **S1 … S5** | Security items: scanners, Model Armor, new-capability detectors, Copilot environment, supply chain. |
| **Status words** | `todo`, `doing`, `blocked`, `review`, `done`, `dropped`. |
| **W1 … W5** | Workflow coverage: workload PR checks, template from existing reference agent template, release pack, registration, GitHub-native human gate. |

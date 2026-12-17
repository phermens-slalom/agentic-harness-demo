# Open questions

What is blocked, unknown or waiting on an owner. Nothing here has been guessed.

Sections: [Open questions](#open-questions) · [Blockers](#blockers) · [TODOs in the code and policy](#todos-in-the-code-and-policy) ·
[Unconfirmed items in these docs](#unconfirmed-items-in-these-docs)

## Open questions

From the [Roadmap](ROADMAP.md). "Suggested owner" shows a generic role where one is recorded; it is not a confirmed assignment.

| # | Question | Blocks | Suggested owner |
|---|---|---|---|
| Q1 | Which files count as "privileged YAML"? | G2, R1 | security team |
| Q2 | What are the real GitHub team names for application, AI governance, platform, security, product and architecture roles? | R1, S5 | AI governance team |
| Q3 | Is the Copilot coding agent acceptable for each data classification, given residency? | D1 | security team |
| Q4 | Who approves workflow runs on Copilot PRs, and should "skip approval" be switched on? | R2 | security team |
| Q5 | Where is the harness hosted (Cloud Run and Cloud SQL in Melbourne?), and what is the webhook route? | R3, R4 | platform team |
| Q7 | What are the pinned skill names for the planner and reviewer, and what is the approved source and provenance for new skills such as DP6? | R6, DP6 | AI governance team |
| Q9 | Do work items come from GitHub Issues, or from Jira or Jira Align? | R4 (may need an `IssueSource` port) | Unassigned |
| Q10 | What are the criteria for moving to a later phase? (Draft in O3.) | O3 | Unassigned |
| Q11 | Is GitHub Advanced Security licensed (secret scanning, push protection, CodeQL, dependency review)? | S1 | AI governance team |
| Q12 | What is the actual infrastructure repository and file layout? `workload-infrastructure` and `platform.tf` are illustrative only. | W1 | platform team |
| Q14 | Who owns and reviews the connector library, which connectors come first, and how do Jira and other internal APIs reach agents (approved connector gateway)? | I2 | AI governance team and platform team |
| Q15 | Which second model family, if any, is approved for cross-model review under Australian residency? | I5 | security team |
| Q16 | Should agents built only from approved connectors stay tier 3, or may they use a lighter approval route? | M9 | security team, AI governance team |
| Q17 | Who sponsors an `AgentRequest` before spending budget or creating a branch, and how is sponsorship verified? | I7 | Unassigned |
| Q18 | Which approved evaluation project, regions and WIF identity should be used, and how can holdouts remain hidden from PR-authored code? | E3 | security team and platform team |
| Q19 | Who are the security-team reviewers, and what is the escalation process? | Tier-3 approvals and the D-02 sign-off | Unassigned |
| Q20 | Do the delivery lanes and the D-16 RACI proposal stand, and who owns the delivery process? | DP2, DP3, DP8, DP9, DP10, D-16 | Unassigned |
| Q21 | For long human waits, does the harness keep its own durable runtime (D-05, R3, W5), or hand them to the external process orchestrator and keep only the short issue-to-merge loop? | R3, W5, DP10 | Unassigned |
| Q22 | How are generated agents invoked at runtime (API, A2A, or as steps in orchestrated business processes), and what invocation contract must the template expose? | DP4, DP11 | Unassigned |
| Q23 | Who owns the standards register, and which security, control, engineering-excellence and AI-engineering standards apply? AI governance and security are the likely contributors. | DP2 | Unassigned |
| Q24 | Does running triage and planning as two model calls earn its cost? It is to be measured against one combined call, not changed now. | E1 | Unassigned |
| Q25 | Should the planner read repository files through a scanned read tool, instead of the files chosen for it in advance? It is to be measured, not changed now. | E1, R6 | Unassigned |
| Q26 | Are the `repo_context` caps (5 files, 20,000 bytes each, 60,000 in total) too small? It is to be measured, not changed now. | E1, R6 | AI governance team |
| Q27 | Who owns the automation definitions, and who approves enabling one? The starting values (at most one open issue per automation, a schedule no more often than hourly, the size limits) are not agreed. | R8 | AI governance team |
| Q28 | Which alert source feeds alert automations (for example Cloud Monitoring), and how does it reach the webhook ingress with authentication? | R8, R4 | platform team |
| Q29 | Who owns the scorer rubrics in `evals/scorers/`, and who writes them? They are tier 3, so AI governance and security approve a change. | O4 | AI governance team |
| Q30 | How should a scorer be calibrated against human outcomes, and how much agreement is enough before a score is used for anything? No threshold is set. | O4, O3 | AI governance team |
| Q31 | Who owns the doc-gardening automation, and does it get its own route label (`agent:docs`) or reuse an existing one? Adding a label is a change to `policy/routing.yaml`, so it is tier 3. | H5 | AI governance team |
| Q32 | Should agents be allowed to file follow-up issues, as Symphony's agents do? If so, how does such an issue stay unrouted until a person labels it? Today no agent has a tool that creates an issue, and the harness ignores an issue with no `agent:*` label. | Nothing yet (see the [Symphony comparison](tech/comparisons/SYMPHONY.md)) | AI governance team, security team |
| Q33 | Does Vertex AI's prompt optimiser run in an allowed Australian region (`australia-southeast1` or `australia-southeast2`), and with which models? Google's pages list no regions: the data-driven page's examples are `us-central1` and `europe-central2`. It is unknown, not assumed. | Nothing yet (an option for the Curate rung if automatic prompt rewriting is ever wanted; see the [AgentOpt comparison](tech/comparisons/AGENTOPT.md)) | security team, platform team |
| Q34 | Should Freehand, Microsoft Research's alpha agent harness with no sandbox of its own, be in D1's fallback-builder test drive, only inside the Cloud Run sandbox? It would need a model endpoint in an allowed region, and a ruling on whether a builder counts under the "Google ADK only" rule. | D1 | security team, AI governance team |
| Q35 | How many recurrences of the same defect class should earn a review of a binding file (`AGENTS.md`, `policy/`, a prompt), and where should the findings ledger live? No threshold or store is chosen. | O6 (see the [internal-factory comparison](tech/comparisons/INTERNAL_FACTORY.md)) | AI governance team |
| Q36 | Does Antigravity (desktop app, CLI and IDE extensions, under Gemini Enterprise) process and store prompts, code and logs only in an allowed Australian region? Google's announcement says nothing about regions, and search excerpts of its enterprise docs suggest some model inference runs in `global`, `us` or `eu`. Not confirmed either way. | D-23, D1 | security team |
| Q37 | Which governance products are fully available in `australia-southeast2`? Google's location pages list Agent Identity (GA), Agent Registry, Agent Runtime, Agent Gateway and Model Armor there, but Model Armor's feature level in Melbourne is unclear, Agent Gateway needs confirming before anyone relies on it, the Gemini Enterprise app's locations page lists no Australian location, and per-model Gemini availability was not checked. See [Control plane](tech/CONTROL_PLANE.md#regions). | CP5, CP6, CP7, DP5 | platform team, security team |
| Q38 | Who owns the agent inventory (CP3), including its schema and the accountable-owner field for each agent, and who approves a change to it? | CP3, CP5, O2 | Unassigned |
| Q39 | Does the local-choice approach to agent identity and registration (the spec's fields, W4's record and DP5's integration) still hold now that Agent Identity and Agent Registry exist? This is for the platform and security teams to answer; the docs do not answer it. | DP5, W4, CP3, CP7 | platform team, security team |
| Q40 | Two limits of Antigravity under Gemini Enterprise were seen only in search excerpts of its enterprise docs, not read directly: that the standalone Antigravity IDE is not supported for enterprise use, and that the admin browser URL allowlist is not yet honoured. Are they true today? | D-23 | security team |
| Q41 | Which RACI role is each agent's accountable owner? CP3 needs a per-agent owner, but `policy/raci.yaml` has no role for it. Who holds the role is Q38; this question is about which role it is. The docs do not answer it. | CP3, CP8, CP9 | AI governance team |

Resolved: Q6's access contact is the AI governance team, though access is still needed. Q13's requester
eligibility is any person with repository access; the separate sponsorship decision is tracked as Q17.
Q8's starter thresholds are 80% coverage and eval pass mark; AI Governance approves the baseline.
The user accepts the risk of PR code accessing credentials on GitHub Actions, subject to minimising
credentials and deterministic pre-execution scanning. This does not resolve holdout isolation or
approve a project, region or identity.

## Blockers

| Blocked item | Reason | Needs |
|---|---|---|
| **R2** Real GitHub client | GitHub's Copilot issue-assignment API needs a user-to-server token. The harness rule allows installation tokens only. | A security team decision. Do not switch auth models quietly. |
| **I7** Hosted trigger | Needs the real GitHub client (R2), the durable runtime (R3, R4), the hosting route (Q5) and a sponsorship rule for requests (Q17). The offline request parser (I1) is done. | R2, platform team, Q17 owner unassigned |
| R3, R4, R7, W5 | Depend on R2, directly or through R3. R1, R5, O1 and the control plane items (CP0 to CP9) no longer wait on R2 (see the roadmap) | R2 |
| **W2** Template from existing reference agent template | No access yet | AI governance team |
| **E1** Live eval replay | No pilot repos or history yet | Pilot repos |
| **E3** Live and holdout evals | No accepted baseline, approved evaluation setup or reviewed holdout isolation | AI Governance baseline approval; Q18 |
| D1 (a possible blocker for Copilot as default builder) | Copilot residency in Australia is unconfirmed | Q3, GitHub's answer |
| D-23 (Antigravity as a candidate builder) | Antigravity's residency in Australia is unconfirmed | Q36, Q40 |

## TODOs in the code and policy

Each `TODO(owner)` means "ask the appropriate role or owner; do not invent the answer".

| Where | TODO | Owner |
|---|---|---|
| `policy/risk_tiers.yaml` | Sign off the full control-file boundary | security team |
| `policy/risk_tiers.yaml` | Confirm which files are "privileged YAML" | security team |
| `policy/capabilities.yaml` | Agree the starting allowlists (hosts, regions, models, stores, dependencies) and the package mirror | security team |
| `policy/input_guard.yaml` | Confirm Model Armor templates are required outside local use, and what they screen | security team |
| `docs/tech/INPUT_GUARD.md` | Confirm the Private Service Connect route for the Model Armor regional endpoint | platform team |
| `evals/fixtures/model_armor.json` | Replace the authored fixture with responses recorded from an approved non-production template | AI governance team |
| `policy/routing.yaml` | Confirm the repo-context caps and the deny list | AI governance team |
| `policy/automations.yaml`, `app/harness/control_plane/policy_validation/` | Confirm the automation size limits and the "at most hourly" schedule rule; decide who owns and enables automations (Q27) | AI governance team |
| `app/harness/ports.py` | `create_issue` and `find_open_issues` on the real GitHub client; count only issues the GitHub App opened | R2 |
| `docs/ROADMAP.md` (R4) | Route an authenticated alert to an automation; choose the alert source (Q28) | platform team |
| `docs/ROADMAP.md` (H5) | Name the owner of the doc-gardening automation and decide its route label (Q31) | AI governance team |
| `app/harness/control_plane/scorers.py` | Attach scores to the audit row (O1); turn low scores into golden-harvest candidates (O3); add the diff once the reviewer sees it (R7) | O1, O3, R7 |
| `app/harness/control_plane/scorers.py` | Add a calibration step comparing scores with human outcomes before any threshold is set (Q30) | AI governance team |
| `policy/routing.yaml`, `policy/skills.lock.yaml` | Name the real skills, their source and the approved revision | AI governance team (Q7) |
| `app/harness/factory/workflow.py` | Read the spec's `egress_hosts` at run time once the GitHub client can read repo files | AI governance team |
| `app/harness/factory/adapters/copilot_builder.py` | Confirm the exact `custom_agent` identifier the API expects | verify when R2 is built |
| `app/harness/factory/adapters/adk_agents.py` | Give the reviewer the diff | R7 |
| `deployment/terraform/README.md` | Confirm the landing-zone claim mapping, repository identity, service-account name and minimum Vertex role for WIF | platform team |
| `agent-template/.github/workflows/copilot-setup-steps.yml` | Install from an approved package source and pin `google-agents-cli` | security team |
| `agent-template/.github/workflows/agent-checks.yml` | Wire `evals_no_regression` through WIF and `agents-cli eval run` | verify |
| `.github/workflows/ci.yml`, template workflow | Enable GHAS for private repos and set `GHAS_ENABLED=true` | AI governance team |
| `docs/ROADMAP.md` (D-20, D-21, D-22) | Name the owner of the control-plane split, platform-first governance and the stage-gate engine | Unassigned |
| `docs/ROADMAP.md` (D-23) | Decide whether Antigravity may be a builder, and whether it may become the default (needs Q36 and D1) | security team |
| `docs/ROADMAP.md` (CP0) | Name the sandbox project, billing account and who may create and apply it; confirm Agent Gateway and the Gemini Enterprise app in `australia-southeast2` (Q37) | platform team |
| `docs/ROADMAP.md` (CP3, CP8, CP9) | Say which RACI role is each agent's accountable owner (Q41); do not add one until answered | AI governance team |
| `docs/tech/CONTROL_PLANE.md` | Confirm Agent Gateway, Model Armor features and the Gemini Enterprise app in `australia-southeast2` (Q37) | platform team, security team |

## Unconfirmed items in these docs

These are things the repo does not say. They are marked **TODO: UNCONFIRMED** in the docs.

| Item | Where it shows up |
|---|---|
| Scope of the cloud platform and responsibilities of the review teams | [Glossary](GLOSSARY.md) |
| Specific owner assignments where no team was recorded | [Decisions](DECISIONS.md), [Roadmap](ROADMAP.md) |
| Whether the `security` role maps to the security team | [Glossary](GLOSSARY.md) |
| What the Opportunity Canvas contains | [Glossary](GLOSSARY.md) |
| The list of classification values | [Glossary](GLOSSARY.md) |
| Whether an existing reference template is available | [Glossary](GLOSSARY.md) |
| Whether the external process orchestrator proposal (D-17) is adopted, and where long human waits live (Q21) | [Glossary](GLOSSARY.md), [Decisions](DECISIONS.md) |
| The repo licence, code of conduct and a security contact | [Index](README.md), [Contributing](CONTRIBUTING.md), [Security](SECURITY.md) |
| How to run the ADK adapters live | [Getting started](GETTING_STARTED.md) |
| Whether the booking-refusal eval passes live | [Examples](EXAMPLES.md) |
| Release and tagging practice (S5 is planned) | [Changelog](CHANGELOG.md) |
| Regional availability of memory services, beyond the known gaps in `policy/residency.yaml` | [Security](SECURITY.md) |
| Antigravity's data residency, and the Australian availability of Agent Gateway, Model Armor's features and the Gemini Enterprise app (Q36, Q37) | [Control plane](tech/CONTROL_PLANE.md#regions) |
| Antigravity's enterprise limits seen only in search excerpts (Q40) | [Control plane](tech/CONTROL_PLANE.md#platform-provides-vs-we-build) |

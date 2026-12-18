# Changelog

What changed, newest first, in plain English. It is a summary of the [work log](WORKLOG.md).
The work log has the detail and wins if they disagree.

The package version in `pyproject.toml` is `0.2.0`. TODO: UNCONFIRMED release and tagging practice. Tagged,
attested releases are planned (S5).

## 2026-12-18

- **The agent inventory has a schema, a validator and a read-only port, but no entries (CP3, `blocked`).** Each agent gets one
  file in `policy/inventory/`. Validation fails closed: a placeholder owner, a role not in `policy/raci.yaml`, or any owner at
  all (nobody has said which RACI role is the accountable owner, Q41) fails, so no real entry is accepted yet. Adding or editing
  an entry is tier 3 and never auto-merges; six new adversarial evals check it. The platform-identity field exists and must be empty (Q39). No RACI role, tier,
  approver or threshold changed.

- **The evidence ledger is built against fakes (CP2, still `doing`).** The control plane now has an `evidence/v1` record, an `AuditPort`, an insert-only local JSONL ledger and a BigQuery adapter that has never been applied or run against a real table. Each merge-gate decision is written as one record before anything acts on it, and each advisory scorer result as one record; free text is redacted and capped, and tests prove a secret, an issue body and a tool payload do not reach a record. If the ledger cannot store a gate record, the step is escalated to a person, never merged (D-01). The gate's decision is the same with the ledger on or off. `evals/run_evals.py --ledger PATH` writes the records. No policy, threshold, golden task or gate logic changed. Open: `policy_sha` is empty until policy is pinned to a commit; the dataset and its insert-only IAM are not written; retention, read access and the fail-closed rule need the AI governance team (`TODO(AI governance team)`).

## 2026-12-17

- **The code is split into a control plane and a reference implementation (CP1, which also finishes H6).** `app/harness/` now holds `control_plane/` (policy loading and validation, the merge gate and detectors, residency, skills, the advisory scorers) and `factory/` (the workflow, adapters, bootstrap CLI and automations), with `models.py` and `ports.py` as the contract. Behaviour is unchanged: the eval reports match `main` row for row. The workflow now asks the merge decision through a new `DecisionPort`, and a new `PolicyPort` reads policy. Tests now fail, with a message that says how to fix it, if the control plane imports the factory, or if a gate node imports an adapter or a model SDK, directly or through a chain of imports. Four adversarial eval tasks cover the moved gate paths. The `agentic-bootstrap` command is unchanged. One thing to decide: the gate's code takes the default tier (2), not tier 3, because `policy/risk_tiers.yaml` has no rule for it (`TODO(Security Architecture)`).

- **A demo environment, written but not applied (CP0; `deployment/` and docs, plus tests).** No code in `app/`, policy, eval, threshold or template changed. New Terraform in `deployment/terraform/demo/` describes a sandbox Google Cloud project with a small document-processing agent (`deployment/demo_agent/`, synthetic documents only) on Agent Runtime, Data Access audit logs, a keyless least-privilege agent identity and, behind a switch that is off until Q37 is answered, two Agent Gateways. Every regional resource is in `australia-southeast2`. It passes `terraform fmt -check` and `terraform validate`, but nothing has been applied: the project, billing account and who applies it are `TODO(platform_team)`, so CP0 is `doing`. CP5, CP6 and CP7 now name this environment as their live target. The docs link test now also covers Markdown under `deployment/`.

## 2026-12-16

- **One story, one vocabulary, one brand (docs, site and two site tests; a series of six PRs, "Simplify 0/5" to "5/5").** No code, policy, eval, threshold or template changed. The project is now called **Agent Control Plane**: "A governance control plane for AI agents on Gemini Enterprise Agent Platform." [Control plane](tech/CONTROL_PLANE.md) gains a seven-sentence story spine that the home page, README and Vision reuse, a vocabulary table (golden workflow, reference implementation, DDRR and the four status labels; "golden path", "paved road" and "Agentic Harness" are retired), a status rule (a part gets the label of its least-finished piece), a five-question concept map, and an honest "Agents built elsewhere" path: agents built in Gemini Enterprise or with Antigravity are found by Reconcile and onboarded, and are not governed like this repo's agents until then. The metaphor stays on the story page, one home-page teaser and one Vision paragraph. The one example is a document-processing agent. The site gains Merge gate, Architecture, Roles and Get started pages, a shorter home page with a three-layer diagram, and a simpler How it works. The roadmap gains CP0 (demo environment), CP8 (onboard agents built elsewhere), CP9 (access review automation), H8 (neutral examples in code and policy) and an open question on each agent's accountable owner. A new `tests/site/test_vocabulary.py` keeps retired terms off the site and out of the docs.

- **A simpler project site, with the control plane on it (site and docs only).** No code, policy, eval or threshold changed. The long home page is split into a short home page and three new pages: **How it works** (the full control-plane description, the stage × DDRR matrix, the merge gate, the architecture and the delivery lanes), **Trust** (safety, sources, validation) and **FAQ**. Status now heads the roadmap page, and the nav has seven links instead of twelve.

- **The site tests now check the control-plane milestone card (tests only).** No code, policy, eval, threshold or site content changed. The roadmap page's CP card must match the CP row and the CP1 to CP7 items in the [roadmap](ROADMAP.md): first card, the last item named, and a status that agrees with the items.

## 2026-12-15

- **Pivot to a governance control plane on Gemini Enterprise (docs and site only, a series of six PRs).** No code, policy, eval, threshold or template changed, and no dependency was added. The repo is repositioned from "an automated development harness" to a governance control plane on top of Gemini Enterprise, built with ADK, with three pillars: governance, observability, and auditability and accountability. A new canonical page, [Control plane](tech/CONTROL_PLANE.md), describes two planes (the control plane governs; the implementation plane is one reference way to build agents) and their contract, the four verbs the control plane applies at every stage (Declare, Decide, Record, Reconcile, or DDRR), a stage × DDRR matrix in which the merge gate is the Verify × Decide cell, a fleet-of-cars metaphor, an evidence schema sketch, and what Google's platform provides versus what we build, with each Google product claim checked against Google's documentation. DDRR complements the golden workflow; it does not replace it. Four decisions are proposed, each with its owner still to name: D-20 (the two planes, with DDRR), D-21 (platform-first governance), D-22 (a stage-gate engine across all eight stages, with the merge gate unchanged) and D-23 (Antigravity as a candidate builder beside Copilot; the default in code is unchanged). Open questions Q36 to Q40 cover Antigravity's residency and enterprise limits, Australian availability of the governance products, who owns the agent inventory, and whether the local-choice approach to agent identity and registration still holds (for the platform and security teams to answer). The series (#20 to #25): PR 0, the foundation (decisions, the control plane page, glossary, open questions, and a placeholder story page linked from every site page); PR 1, the roadmap (a new top milestone, Control plane MVP, CP1 to CP7, and re-prioritised items); PR 2, the core docs (vision, architecture, README, FAQ, delivery); PR 3a, the main site pages; PR 3b, the visual story page; PR 4, a naming sweep that uses Google's product names in the technical docs. No `done` item changed status.

- **Comparison with an internal, spec-driven software factory (docs only, anonymous).** No code, policy, eval or threshold changed, and no dependency was added. A new page, [Internal factory](tech/comparisons/INTERNAL_FACTORY.md), maps that factory's concepts onto this harness with a status for each, and lists the deliberate differences and what was not taken. Two roadmap items were added as `todo` (R9, pin the approved plan by content hash, and O6, a findings ledger with recurrence counts), two existing `todo` items were extended (W3 with an immutable evidence-bundle format, H7 with a command-and-path check of `AGENTS.md`), and "Consider" notes were added to R1, R3, R4, R5, H4, O1, O2 and D-15. `AGENTS.md` gained one line: observation is not action. No existing item's status changed.

- **Comparison with Microsoft Research's AgentOpt series (docs only).** No code, policy, eval or threshold changed, and no dependency was added. A new page, [AgentOpt](tech/comparisons/AGENTOPT.md), maps the series (Freehand, SkillOpt, SkillLens, Resource2Skill, EvalOpt and EnvOpt, plus Vertex AI's prompt optimiser as the platform option) onto this harness, with a status for each concept. It is a reading aid. Nothing is adopted as a package, and the page says why. The authors' figures are theirs and were not reproduced, and the page lists what could not be read. Two ideas are taken as roadmap items, both `todo`: [E4](ROADMAP.md#e4--evidence-for-skill-and-prompt-changes) (a report comparing a candidate skill or prompt with the current one, and with no skill, before a change is accepted) and [O5](ROADMAP.md#o5--scorer-calibration-from-disagreements) (queueing the runs where a scorer and the human outcome disagree, and accepting a rubric change only when held-out agreement improves). O3 gains a "Consider" note. The main lesson is written into [Prompts](tech/PROMPTS.md#changing-a-prompt-or-a-skill), [Scorers](tech/SCORERS.md#calibration-planned-not-built) and the [skills guide](../skills/README.md): accept a change on held-out evidence, re-run evals when the model changes, record the model and harness, and measure a skill against no skill. Open questions Q33 (does Vertex AI's prompt optimiser run in an allowed Australian region) and Q34 (should Freehand join D1's fallback-builder test drive) are added. No existing item changed status.

## 2026-12-14

- **Comparisons with OpenAI's Symphony and harness-engineering practices (docs only).** No code, policy, eval or threshold changed. A new folder, [`docs/tech/comparisons/`](tech/comparisons/README.md), now holds the comparison pages, and the [Open Factory Spec mapping](tech/comparisons/OPEN_FACTORY_SPEC.md) moved into it. Two pages are new: [Symphony](tech/comparisons/SYMPHONY.md) (an orchestrator that keeps one coding agent running per open task) and [Harness engineering](tech/comparisons/HARNESS_ENGINEERING.md). Each says what was read and when, maps the source's concepts to this harness with a status, and gives the reasons for the differences. They are reading aids, not claims that we follow either source. The main difference is plain: OpenAI's thin merge gates and agent self-merge rest on agent throughput far exceeding human attention, while this harness keeps a deterministic gate and named people accountable. Three roadmap items are added, none started: H5 (a disabled weekly automation that opens an issue about stale docs), H6 (tests that keep the gate's code free of adapter and AI-model imports, with fix messages) and H7 (checks that every technical page is listed and every finished item has a work-log entry). R3, R4 and R5 gain "Consider" notes from Symphony (recovery from tracker state, backoff, blocked-by, stall detection), which are not new work. Open questions Q31 and Q32 ask who owns the doc-gardening automation and whether agents may file follow-up issues. No existing item changed status.

- **Open Factory Spec page brought up to date.** Docs only: no code, policy, eval or threshold changed. The spec's
  JSON Schemas can now be read, so the [spec mapping](tech/comparisons/OPEN_FACTORY_SPEC.md) says which revision was checked
  (10 December 2026, still schema version 0.1) and states the scorer and automation fields as the schemas have them.
  It also records, as choices with reasons, where this harness is narrower than the spec: one target per scorer, no
  per-scorer model, runner or secrets, no `stages`, and one trigger per automation. SHA-pinned replay bases are now
  listed as planned in E1. The README's layout table and ground rules mention the adversarial
  evals, `--scorers` and decisions D-18 and D-19. The closed row in [Open questions](OPEN_QUESTIONS.md) is gone.

- **Tests laid out like the code.** No behaviour change. The tests now sit in folders that mirror the repository
  (the test for `app/harness/nodes/tamper_check.py` is `tests/app/harness/nodes/test_tamper_check.py`), and the four
  biggest test files are split into themed files. A new test keeps this tidy and a rule in `AGENTS.md` says how.

- **Repository tidy-up.** No behaviour change. The work log now has its own page ([Work log](WORKLOG.md)) instead of
  filling the end of the roadmap. The 65 adversarial eval tasks are split by theme into six files, the eval runner's
  main function is broken into small steps, and the policy schema code is a package of three modules. Every eval
  result is identical to before.
  The glossary tables, in the docs and on the site, are now in alphabetical order, and a test keeps them that way.

- **Advisory scorers (O4, D-19).** A scorer is a written rubric that an LLM applies to a finished run, to show where
  runs go wrong and to feed the learning loop. It is advisory: a score never changes a decision, an approval, a tier,
  an approver or whether CI passes, and the merge gate still never calls an LLM. Rubrics live in
  `evals/scorers/<slug>/scorer.md` and are checked against the Open Factory Spec's scorer rules; they are tier 3 files.
  Which runs are scored is a repeatable hash of the task and the scorer, not chance. `run_evals.py --scorers
  off|scripted|live` adds a report section (sampled, label spread, pass rate, errors); scores never fail the run. Two
  examples ship: `plan-quality` and `review-grounding`. CI runs the scripted mode. No live scoring has been run, and
  nothing is stored or calibrated yet (O1, O3, Q30). See [Scorers](tech/SCORERS.md).

- **Automations (R8, D-18).** Work can now start from a schedule or an alert, not only from a labelled issue. An
  automation can do one thing: open a GitHub issue with an existing `agent:*` label and an `automation:<name>` label.
  The issue then goes through the same checks and approvals as one a person raised, with no extra trust. An automation
  cannot set a model, skills, budgets, phase, tier or approvers. Definitions live in `policy/automations.yaml` and
  `policy/automations/` (tier 3). Alert text is untrusted, so only listed fields are used, each size-capped and scanned
  by the input guard (a new `alert` surface). `agentic-bootstrap automations check|fire` and
  `.github/workflows/automations.yml` only dry-run until the real GitHub client (R2) exists; alert ingress is R4. Two
  examples ship disabled. See [Automations](tech/AUTOMATIONS.md) and the [Open Factory Spec mapping](tech/comparisons/OPEN_FACTORY_SPEC.md).

- **Prompts and agent signals (H4).** The builder is now told the goal and what done looks like, with the plan as a
  suggested approach it may depart from if it says why in the PR. It sees "Attempt n of N" in each round of
  feedback. Triage, plan and review can report a problem (missing context, a contradictory issue, out of scope, an
  environment failure) instead of guessing. A triage or plan problem stops the run for a person; a reviewer problem
  keeps a person on the merge. A report can only add human involvement. Only its category appears in escalations,
  and its detail is traced only after an input-guard scan. The template's rules each give a reason, and model
  effort is set with `HARNESS_THINKING_DEFAULT` and `HARNESS_THINKING_<ROLE>`. See [Prompts](tech/PROMPTS.md). The
  live before/after comparison waits on E1.

## 2026-12-08

- **Follows agents-cli v1.9.0.** The harness accepts `GOOGLE_GENAI_USE_ENTERPRISE` (new ADK projects set it) as
  well as the deprecated `GOOGLE_GENAI_USE_VERTEXAI`, and refuses if the two disagree. The template workflows
  set `AGENTS_CLI_TELEMETRY=0`, because usage telemetry is now on by default and we keep egress and residency
  under our control. Roadmap item H3.

## 2026-11-27

- **Harness and delivery process separated (docs and site only).** Feedback from a stakeholder feedback session
  was that the harness was "small in thinking". The harness stays as the software controls. A new
  [Delivery process](DELIVERY.md) page proposes lanes (Prototype, Verify, Harden, Operate) with exit
  requirements, maps them to the eight golden stages, and says what enforces each exit today or marks it
  **Partly built** or **Not built** with a roadmap ID. **Demo-ready** (Prototype exit) and **MVP-ready** (Verify
  exit) are separate bars, and MVP-ready starts Harden. The deterministic controls apply in every lane. "Built"
  means the check exists and is tested; nothing is enforced on real PRs until R1.
- **Who runs the process.** An external process orchestrator is proposed to run the delivery process and its
  human steps, with the harness supplying deterministic evidence and decisions and GitHub enforcing merges
  (D-17). W5 now refers to an external process orchestrator.
- **Personas.** [Personas](PERSONAS.md) has one section per policy role, a note on the requester, and approvals
  taken from `policy/` as it is.
- **Platform scope and maturity.** [Vision](VISION.md) now describes a harness and delivery process for a
  multi-agent system, lists Google services, integrations, orchestration, identity and adjacent technologies, and
  states that the design is untested on real work and not deployed.
- **Reliability and standards.** DELIVERY.md brings together CI/CD checks, developer-agent skills (including a
  proposed spec-gap skill) and the adversarial reviewer, with built and planned parts. Its standards tables are
  a traceability structure only. Standards content is `TODO(owner)`, **TODO: UNCONFIRMED** (Q23).
- **Proposals, not policy.** D-16 (a lane-aware RACI, with compensating controls and a trusted lane source) and
  D-17 are Proposed, owner unassigned, Built: No. `policy/raci.yaml` and `policy/risk_tiers.yaml` did not change.
  New open questions Q19 to Q23. New milestones M10 (delivery process), M11 (platform scope) and M12 (pilot on
  real work) with items DP1 to DP11; DP1 is this change.
- **Site.** New "Two layers" and "Your path" sections (the orchestrator is in the diagram), a reframed hero and
  vision, a maturity statement in the status section, and cards for M10 to M12. The gate replay is unchanged.

## 2026-11-26

- **Site refreshed.** The site now has a roadmap page (what each milestone is worth, the next few steps, what is
  waiting on people) and a glossary page. The golden-path stages, status, blockers, architecture and figures match
  today's work (265 tests, 65 scored golden tasks). The gate replay has 16 scenarios. The human-decision colour is now
  orange so it cannot be mistaken for AI, and each loop step carries a CODE, AI or PERSON label. "To be validated"
  replaces `TODO: UNCONFIRMED` on the site. External facts were re-checked and the site has a validation log linking
  each source. GitHub's docs list Copilot data residency for the US and EU only, which supports D-10. The
  `(PR #n)` tags on three older entries were dropped: they came from earlier history and clashed with this repo's PRs.
  A docs scan also fixed stale text in the README, VISION, FAQ, SECURITY, GETTING_STARTED, EXAMPLES, ADK port notes,
  skills note and the template README (commands, the I1 intake files, the unwired `evals_no_regression` job, a
  placeholder and a duplicated word). The ADK version note was cross-checked on 2.14.0 (locked) and 2.15.1, and the
  OWASP reference was read. The architecture doc and glossary codes were brought up to date, and the stale I1 blocker row was
  replaced by I7.
- **E3 in progress.** Added required coverage and quality checks, 80% starter coverage and eval marks,
  pre-execution static scans, and an unwired regression comparator. AI Governance will approve the
  baseline. Live regression and isolated holdout evaluations remain open.
- **I1, request drafts.** Added the issue form, strict offline parser, repository-access contract and
  evals. Anyone with repository access may request an agent; hosted enforcement is I7. AI governance
  is the contact for reference template access, which W2 still needs.
- **Docs restructured.** Technical docs moved to `docs/tech/` (input guard, ADK port notes, project site), with an
  index; project-wide docs stay in `docs/`. The version-numbered alignment note was removed and its content moved
  here and into the open questions.
- **Work is recorded as done in its own PR.** The PR that does the work sets the roadmap item to `done` and adds
  the log entries. Merging is the approval, so no follow-up PRs are needed. R6, S2 and A2 were closed out this way.
- **H1 trimmed, H2 added.** The `run_evals.py` import-order fix is done. The preflight command and the
  generated-project acceptance test moved to a new item, H2, because they are new behaviour.
- **CI checks formatting, spelling and docs links.** `ruff format --check` and `codespell` now run in CI, and a new
  test fails on a broken docs link. Three files that were not clean were reformatted.
- **S2, Model Armor as the main scanner.** A Model Armor scanner and a composite scanner (blocked if either scanner
  blocks; any scanner error counts as a block) now sit behind the input guard beside Sunglasses. `ModelArmorPlugin`
  is registered on the harness's ADK app. Review findings and PR comments are now scanned too. `SUNGLASSES_EVALUATION.md`
  became `INPUT_GUARD.md`. CI plays back a fixture, so Model Armor has not run live. Eight golden tasks added.

## 2026-11-25

- **Project site.** A static site in `site/` summarises the vision, workflow, merge gate, architecture, safety,
  status, getting started and FAQ, with sources and a comparison with public tools. A Pages workflow publishes it
  and `tests/test_site.py` guards its links. Deploy steps and image prompts are in [Site](tech/SITE.md).
- **Australian spelling.** Skill provenance trace consumers must use the event name
  `behaviour_artefacts`. Generated evals now use the rubric group `starter_behaviour`,
  and the Makefile cleanup target is `clean-artefacts`.
- **M9 added to the roadmap: agent intake and authoring.** Planning only, no code. A person raises an
  `AgentRequest` issue and an intake agent asks them plain-language questions, adds the agent to the division's
  agent repo, writes its code and evals, and opens a PR. It never approves or merges. Agents reach other systems
  only through a curated connector library, and a different model family reviews the result. Adds decisions D-13
  to D-15, items I1 to I7 and open questions Q13 to Q16.
- **R6, ADK adapters hardened.** Each AI role returns a checked, structured reply. A bad reply is retried once,
  then escalated. One runner is reused per role. Residency fails closed (AI Studio keys only for local use).
  The planner and reviewer get read-only, size-capped, scanned repo context. Skills load only from a pinned,
  fingerprinted version. Four golden tasks added.
- **S3, new-capability detectors.** The gate now spots new models, hosts, regions, data stores, dependencies
  and tool or protocol links in a diff, and adds approvers. Nine golden tasks added.
- **S4, Copilot environment in the template.** Generated repos get a Copilot setup workflow, a custom agent
  profile and a generated firewall-allowlist note. Checked against GitHub's docs.

## 2026-11-18

- **A1 to A3, starter agent.** The generated example agent is read-only, has redacted tool diagnostics and one
  pinned, guidance-only skill. The booking tool was removed. The runbook explains each.
- **M8, pilot readiness and the first part of E3.** A two-case starter eval set ships and survives generation.
  Live evals, an accepted baseline and CI gating are still to do.
- **H1, Python versions.** CI now tests Python 3.11, 3.12 and 3.13.
- **S1, security scanning.** Gitleaks (checked by SHA-256), CodeQL, dependency review and zizmor in CI.
  The harness's own secret patterns were removed in favour of Gitleaks.
- **R2 found blocked.** GitHub's Copilot assignment API needs a token type the harness rule does not allow.
  No client code was added that would look finished but fail. Needs a security team decision.
- **M0 complete, the gate is trustworthy.** Added the repo guide (H0) and the gate hardening G1 to G7:
  fail closed on missing checks, control files in tier 3, tamper detection, rule-based plan approval,
  case-insensitive path rules and rename handling, least-privilege CI with pinned actions, and strict
  policy validation.

## 2026-11-17

- **Roadmap created.** Twelve decisions (D-01 to D-12), eight milestones and twelve open questions (Q1 to Q12),
  from a gap analysis of the first working version.

## Before that

- **First working version.** The golden workflow and RACI as data, a merge gate, an issue-to-merge loop, the
  bootstrap CLI, the template, the dry-run evals, and the Sunglasses input guard with adversarial evals.
  Later changes tightened the risk tiers and added shadow mode.

### Design choices behind the first working version

Moved here from a former "alignment" note, which was removed so the docs stay generic.

- **Spine.** The eight-stage golden workflow and the adaptable example RACI are policy data in `policy/`,
  validated in tests. The issue-to-merge loop covers the Build and Verify stages only.
- **Merge gate.** Auto-merge is phase-flagged and off in phase 1. The gate returns the required approvers,
  derived from changed paths (`*.tf` to `platform_team`, privileged YAML to `security`, production paths to
  `product_owner` and `architecture`), on top of `app_team` and `ai_governance`.
- **Required checks.** `lint`, `tests`, `evals_no_regression` and `secret_scan`. A failing check feeds back
  into the build loop.
- **Builder.** GitHub Copilot through `GitHubPort` is the default. A Cloud Run sandbox builder is kept as an option.
- **Residency and review.** A guard on the Vertex location, with allowed regions in `policy/residency.yaml`.
  The reviewer applies the review checklist.
- **Bootstrap CLI.** Three stages: `new`, `check` and `plan`.
- **Deploy target.** `agent_runtime`, set in `agent-template/agents-cli-manifest.yaml`. The ADK 2.0 notes still
  mention graph-workflow friction on that target ([ADK port notes](tech/ADK_PORT.md)).
- **Removed.** Vendored skills (now a pinned skills repository through `HARNESS_SKILLS_DIR`); a Gemini CLI or
  Antigravity coding agent as the default; a Pub/Sub trigger assumption and its stub workflow; and the
  `infra/**` rule (replaced by the `*.tf` rule).
- **Dependencies.** Already minimal: `pyyaml` and `pydantic`, with ADK optional.

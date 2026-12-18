# Agent Control Plane

**A governance control plane for AI agents on Gemini Enterprise Agent Platform.**

Teams are building more and more AI agents, in many different ways. Someone has to say what each agent may do,
prove it was checked, and notice when what is live differs from what was approved. Gemini Enterprise Agent
Platform provides the enforcement: an identity for each agent (Agent Identity), a register of what it may reach
(Agent Registry), and a gateway that enforces it (Agent Gateway). Agent Control Plane is the control plane on
top. It **declares** the rules as code, **decides** with plain code, **records** the evidence, and **reconciles**
what is live against what was approved. Its three pillars are **governance**, **observability** and
**auditability and accountability**. See [`docs/tech/CONTROL_PLANE.md`](docs/tech/CONTROL_PLANE.md).

Agents reach production through one **golden workflow** of eight stages, and the control plane applies those four
steps at every stage. A **reference implementation** shows one governed way to build an agent. Agents built
elsewhere, such as in Gemini Enterprise or with Antigravity, are discovered through Agent Registry and onboarded
into the inventory. People stay accountable: plain code decides what needs a person, and people make the call.
(The repo name, `agentic-harness-demo`, is the project's earlier name.)

The repo has three layers: the Google platform, the control plane and the reference implementation. The **control plane** is `policy/` (policy and role assignments as adaptable data), the
deterministic merge gate and its detectors, and the checks that prove the controls work. The **reference
implementation** is one governed way to build an agent: an issue-to-merge loop for the Build and Verify stages, a staged
bootstrap CLI and the agent template. The golden workflow (eight stages, from idea to an agent running live) is the
journey people take, and the control plane governs each stage of it. Evals gate changes to both. Humans stay accountable; `policy/raci.yaml` is an illustrative, adaptable starting point for
roles and responsibilities.

**Status.** The split into three layers and the platform-first approach are **proposed** (D-20 to D-23), and the code
split (CP1) is built. Built: the policy files and their validation, and the bootstrap CLI. The merge gate is against fakes
(logic built and tested; enforced once R1 lands), as are the input guard and the issue-to-merge workflow. The evidence ledger is built against fakes (CP2; the BigQuery store is not applied). Proposed: the agent inventory, the stage-gate engine, the
reconciler, platform evidence ingestion and generated platform policy (the CP items in
[`docs/ROADMAP.md`](docs/ROADMAP.md)). See [`docs/CHANGELOG.md`](docs/CHANGELOG.md) for what changed and
[`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md) for what is still open.

```ascii
frame ▸ register ▸ provision ▸ connect ▸ build ▸ verify ▸ release ▸ operate     (policy/golden_workflow.yaml)
                                          └─ issue ▸ route ▸ triage ▸ plan(+HITL) ▸ Copilot build loop
                                             ▸ review checklist ▸ merge gate ▸ required approvers
```

The merge gate is one cell of a stage × DDRR matrix (Declare, Decide, Record, Reconcile for each stage). DDRR
complements the golden workflow and does not replace it. See the
[stage × DDRR matrix](docs/tech/CONTROL_PLANE.md#stage--ddrr-matrix).

## Documentation

Start at the [documentation index](docs/README.md): [Vision](docs/VISION.md), [Control plane](docs/tech/CONTROL_PLANE.md),
[Architecture](docs/ARCHITECTURE.md),
[Examples](docs/EXAMPLES.md), [Glossary](docs/GLOSSARY.md), [Getting started](docs/GETTING_STARTED.md),
[Contributing](docs/CONTRIBUTING.md), [Security](docs/SECURITY.md), [Decisions](docs/DECISIONS.md),
[Open questions](docs/OPEN_QUESTIONS.md), [FAQ](docs/FAQ.md) and [Changelog](docs/CHANGELOG.md).
A visual overview lives in [`site/`](site) and deploys to GitHub Pages; see [Project site](docs/tech/SITE.md).

## Layout

Layer is where the path sits in the proposed split into three layers ([Control plane](docs/tech/CONTROL_PLANE.md#where-todays-code-sits)).
The code is split into `app/harness/control_plane/` and `app/harness/factory/` (the reference implementation), with
`app/harness/models.py`, `app/harness/ports.py` and `app/harness/evidence.py` as the contract. `app/harness/factory/workflow.py` and the other
implementation files call the control plane through those ports. Import-boundary tests enforce that the control plane
never depends on the reference implementation ([Boundaries](docs/ARCHITECTURE.md#boundaries)).

| Path | Layer | What it is | Status |
| --- | --- | --- | --- |
| `policy/` | Control plane | `golden_workflow`, `raci`, `risk_tiers` (phases, approvers, required checks), `routing`, `residency`, `review_checklist`, `capabilities` (allowlists for new-capability detectors), `automations` (scheduled and alert-triggered issues) | built; confirm TODOs |
| `app/harness/control_plane/golden.py` | Control plane | Loads and validates stages and RACI (13 steps covered, one A per row) | built |
| `app/harness/factory/workflow.py` | Reference implementation | Build/Verify graph; trace events carry the stage id | against fakes (runs end to end against scripted GitHub and builder stand-ins) |
| `app/harness/control_plane/nodes/merge_gate.py` | Control plane | Deterministic; phase-flagged auto-merge, path-derived approvers, required checks | against fakes (logic built and tested; enforced once R1 lands) |
| `app/harness/factory/automations.py`, `policy/automations.yaml`, `policy/automations/`, `.github/workflows/automations.yml` | Reference implementation | Automations: a schedule or an alert opens one GitHub issue with an `agent:*` label and an `automation:<name>` label, and nothing more; the rest of the loop is unchanged ([Automations](docs/tech/AUTOMATIONS.md)) | against fakes; dry-run only until R2; two disabled examples |
| `app/harness/control_plane/scorers.py`, `evals/scorers/` | Control plane | Advisory scorers: sampled, rubric-based LLM graders of finished runs. A score never changes a decision or the gate ([Scorers](docs/tech/SCORERS.md)) | against fakes (a fake model; no live run) |
| `app/harness/control_plane/nodes/capability_check.py` | Control plane | Deterministic detectors for new models, hosts, regions, data stores, dependencies and tool/protocol integrations; they add approvers, never approve or block | against fakes (part of the merge gate; enforced once R1 lands) |
| `app/harness/factory/adapters/model_armor_scanner.py`, `composite_scanner.py` | Reference implementation (adapters behind the control plane's `InputScanner` port) | Model Armor (primary) and Sunglasses scanners behind the input guard; blocked if either blocks | against fakes (a recorded fixture; not run live) |
| `app/harness/control_plane/residency.py` | Control plane | Fails closed on `global` or non-Australian locations | built |
| `app/harness/factory/bootstrap/` | Reference implementation | `agentic-bootstrap new / check / plan` (template, policy checks in `security_harness.py`, Terraform PR plan) | built (`plan` lists the PRs; it does not write Terraform) |
| `app/harness/factory/bootstrap/agent_request.py`, `.github/ISSUE_TEMPLATE/agent-request.yml` | Reference implementation | The `AgentRequest` issue form and an offline parser that makes an untrusted draft; it grants nothing | against fakes (works offline; the hosted access lookup is I7) |
| `app/harness/factory/adapters/copilot_builder.py` | Reference implementation | Default builder over a `GitHubPort` | against fakes (logic tested; the real GitHub client is R2) |
| `app/harness/factory/adapters/adk_agents.py` | Reference implementation | ADK + Gemini triage/plan/review: Pydantic `output_schema`, one retry then escalate, reused runner, residency fail-closed | against fakes (a live run needs Gemini Enterprise Agent Platform) |
| `app/harness/factory/repo_context.py`, `app/harness/control_plane/skills.py` | Control plane and reference implementation (`repo_context.py` is reference implementation, `skills.py` is control plane) | Read-only, capped, guard-scanned repo context; skills only from a pinned revision (`policy/skills.lock.yaml`) | against fakes (part of the issue-to-merge workflow) |
| `app/harness/factory/adapters/sandbox_builder.py`, `sandbox/` | Reference implementation | Optional Cloud Run Job builder | proposed: a stub in the code, not the default |
| `agent-template/` | Reference implementation | Source for stage 1 and what each agent repo receives | built (a starter) |
| `evals/` | Control plane and reference implementation | Golden tasks and an adversarial set, the runner, and metrics (decision, tier and approver accuracy, injection detection, adversarial auto-merge). `--scorers off\|scripted\|live` adds advisory scorer results to the report; they never fail the run | against fakes (dry run; live scorers not run) |
| `site/` | Not code | Static project site for GitHub Pages (no build step); published by `.github/workflows/pages.yml` | built |

## Prerequisites

Required for this repo and for generated agent repos (their `lint` check and `AGENTS.md` commands call `agents-cli`; `evals_no_regression` will once it is wired, E3):

| Tool | Why | Install |
| --- | --- | --- |
| Python 3.11+ | this repo and agents | python.org |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | runs/installs `agents-cli` | Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| Node.js | needed by `agents-cli` setup | nodejs.org |
| [`agents-cli`](https://github.com/google/agents-cli) (`google-agents-cli` on PyPI) | lint, evals, scaffold, deploy | `uvx --python 3.13 google-agents-cli setup` |

`uvx` runs the CLI without putting `agents-cli` on your PATH. To get the bare `agents-cli` command used throughout this repo, open a new terminal after `setup` and run `agents-cli --version`; if it is still not found, run `uv tool install --python 3.13 google-agents-cli` (check with `agents-cli info`). **Python pin:** this repo and generated agents ship a `.python-version` (3.13) and `requires-python <3.14`, so `uv sync` / `agents-cli install` use 3.13 instead of the newest installed Python.

**Windows note:** pin Python to 3.13 as above (3.12 also works). With a very new Python (e.g. 3.15) uv may have no prebuilt PyYAML wheel, tries to compile it, and fails with "Microsoft Visual C++ 14.0 or greater is required".

Local runs and evals can use an AI Studio key; deployment and cloud features need Google Cloud auth (`agents-cli login`).

## Run it

1. Copy `spec.yaml.example` to `spec.yaml` first: `cp spec.yaml.example spec.yaml`
2. Edit the fields: name, division, owner, sponsor, classification, description, and optionally location (default `australia-southeast2`), environments, egress_hosts (exact hostnames).
3. Then run the scripts below:

```bash
uv sync --extra dev
uv run ruff check .
uv run ruff format --check .
uv run codespell
uv run ty check
uv run pytest -q                         # policy, gate, workflow, golden, bootstrap, builder, docs links, site
uv run python evals/run_evals.py --out .m0-eval-report.json   # dry-run evals + metrics
uv run agentic-bootstrap plan spec.yaml             # illustrative workload-infrastructure plan
uv run agentic-bootstrap new spec.yaml ./my-agent   # render agent repo from agent-template/
uv run agentic-bootstrap check ./my-agent           # policy checks for the generated repo (exit 1 on findings)
```

`agentic-bootstrap check` validates policy-specific framework, residency, and required-file rules; it does not
detect secrets. CI runs Gitleaks for secret detection. CodeQL and pull-request dependency review run
on public repositories or when `GHAS_ENABLED=true` is set after enabling GitHub Code Security.
Dependency review also requires the dependency graph to be enabled. Gitleaks CLI
v8.30.1 is installed from its official release using a verified SHA-256 digest; GitHub secret scanning and push protection remain an open licensing question (GHAS, Q11).

> NOTE: The generated agent has its own environment. Run `deactivate` (or open a new terminal) after `agentic-bootstrap`, then `cd my-agent` for the `agents-cli` commands. Staying in this repo's venv causes uv's harmless "`VIRTUAL_ENV` does not match the project environment path" warning.

## Next steps

The full backlog, decisions and per-task Claude Code prompts live in [`docs/ROADMAP.md`](docs/ROADMAP.md).
The list below is the short version. The control plane milestone (CP0 to CP9) is the new top milestone. CP1, CP2
and CP3 are P0, with CP0 (the demo environment) beside CP1. Everything in it is **proposed** until the owners sign off on D-20 to D-23.

1. **CP1:** split the code into a control plane package and a reference implementation package, with the shared types
   and ports as the contract and import-boundary tests. The merge gate's decisions must not change. See
   [`docs/tech/CONTROL_PLANE.md`](docs/tech/CONTROL_PLANE.md).
2. **CP2 (built against fakes):** the `evidence/v1` schema and an insert-only ledger: a JSONL fake, and a BigQuery adapter that has not been applied. One record per gate decision and per advisory score.
3. **CP3:** the agent inventory, with an accountable owner for every agent. Who owns the inventory is open (Q38).
4. Walk `policy/` with the security and platform teams; resolve the `TODO`s (privileged YAML paths, role-to-team mappings).
5. Resolve the R2 auth blocker with security team: GitHub's Copilot issue-assignment API requires a user token (a personal access token or a GitHub App user-to-server token), and its agent-tasks API refuses installation tokens, which this harness requires. Then implement the `GitHubPort`; see [`docs/ROADMAP.md`](docs/ROADMAP.md#r2--real-githubport-on-the-github-app-copilot-aware).
6. Install `.[adk]`, set `GOOGLE_GENAI_USE_ENTERPRISE=TRUE` (the old `GOOGLE_GENAI_USE_VERTEXAI` is still accepted), `GOOGLE_CLOUD_LOCATION=australia-southeast2`, `HARNESS_MODEL_DEFAULT`, `HARNESS_SKILLS_DIR` (pinned skills repository); exercise the adapters in `adk web`.
7. Wire `agents-cli eval run` and the existing `eval_gate.py` comparator into the `evals_no_regression` job of `agent-template/.github/workflows/agent-checks.yml` (E3); replace golden tasks with closed PRs from representative repositories.
8. Stage 3: generate HCL from designs against the Google platform module. Port to an ADK 2.0 Workflow (`docs/tech/ADK_PORT.md`).

## Ground rules

- The merge gate never calls an LLM.
- Automations only open issues. They never bypass routing, approvals or the gate (D-18).
- Scorers are advisory. They never feed the merge gate (D-19).
- Every prompt, model, skill or policy change goes through `evals/` before merge.
- Every change is a PR; no console changes. No personal tokens: GitHub App + Workload Identity Federation only.
- Google ADK is the only agent framework.
- The control plane governs an agent whatever tool built it, and it never depends on the reference implementation (D-20, proposed; CP1 added the tests that enforce it).
- Use Google's controls and configure them as reviewed code; do not rebuild them or add a second console (D-21, proposed).
- DDRR complements the golden workflow. It does not replace it, and it adds no LLM to a decision.

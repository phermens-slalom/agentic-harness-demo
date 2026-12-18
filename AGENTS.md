# Repository guide

## Commands

- Install/sync: `uv sync --extra dev`
- Lint: `uv run ruff check .`
- Type-check: `uv run ty check`
- Format check: `uv run ruff format --check .` (apply with `uv run ruff format .`)
- Tests: `uv run pytest -q` (this also checks that every docs link and heading anchor resolves)
- Spelling: `uv run codespell` (settings are in `pyproject.toml`)
- Offline policy/evaluation scenarios: `uv run python evals/run_evals.py --out .m0-eval-report.json` (add `--scorers scripted` to exercise the advisory scorers)
- End-to-end bootstrap (Windows PowerShell): `$env:PYTHONIOENCODING = "utf-8"; uv run python scripts/e2e.py`

## Layout

- `app/harness/`: `control_plane/` (policy loading and validation, the merge gate and detectors in `nodes/`, residency, skills, the advisory scorers, the evidence ledger in `evidence/`, and the answers to `DecisionPort` and `PolicyPort`), `factory/` (the reference implementation: workflow, adapters, bootstrap CLI, automations), and the contract in `models.py`, `ports.py` and `evidence.py`. The control plane never imports `factory/`; tests enforce it (see `docs/ARCHITECTURE.md`, Boundaries).
- `policy/`: risk tiers, routing, RACI, residency, input-guard configuration, and automations (`automations.yaml` plus `automations/<name>.md`; an automation only opens an issue).
- `evals/`: golden/adversarial tasks and the offline runner.
- `tests/`: mirrors the repository: the tests for `app/harness/control_plane/nodes/tamper_check.py` are in `tests/app/harness/control_plane/nodes/test_tamper_check.py`. A module with many tests gets a folder named after it (`tests/app/harness/control_plane/scorers/`). `tests/docs/`, `tests/site/` and `tests/agent_template/` check those trees.
- `agent-template/`: generated agent repository.
- `deployment/terraform/`: cloud platform provisioning notes and platform contracts.
- `docs/`: project docs (vision, architecture, decisions, roadmap). `docs/tech/`: how individual parts are built and operated.
- `docs/ROADMAP.md`: backlog, decisions and acceptance criteria. `docs/WORKLOG.md`: the append-only work log (newest first).
- `site/`: static GitHub Pages project site; see `docs/tech/SITE.md`. Keep it consistent with `docs/`, keep it free of third-party requests, and update the gate replay in `site/assets/js/main.js` if gate outputs change.

## Invariants

- Use Australian English spelling in repository prose, comments and project-owned identifiers. Preserve externally defined names and wire formats.
- The merge gate is deterministic and never calls an LLM. Use Google ADK only; do not add another agent framework.
- Put each new test file where `tests/test_layout.py` expects it: mirror the source path, keep files under 350 lines (split into a folder of themed files, with shared code in `helpers.py`), and give every test folder an `__init__.py`. A test enforces this.
- Never weaken a gate, approval, threshold, baseline, or golden task to make a test pass.
- Keep every table in `docs/GLOSSARY.md` and `site/glossary.html` in alphabetical order by its first column (ignoring case, bold marks, backticks and leading punctuation). Insert a new term in its sorted place, in both files. A test enforces this.
- Changes under `policy/` or `app/harness/control_plane/nodes/` require a new or updated adversarial/golden eval.
- Prompts and skills are behaviour-changing inputs: preserve approved provenance and revisions, review changes, and add behaviour evals. Prompts are not authorisation; enforce tool permissions and side-effect checks in code/platform IAM.
- Observation is not action. Reading state (a status, a log, a finding, a ledger row) does not authorise changing anything. A commit, a push, a merge, a dispatch, an approval or an answer to an escalation each needs its own instruction from the person.
- Do not place secrets, credentials, full issue bodies, or sensitive tool payloads in source, traces, or audit records. Use the GitHub App and Workload Identity Federation, never personal tokens.
- Every change is a reviewed PR; do not assume console-only changes. Keep residency and egress restrictions intact.
- If a `TODO(<owner>)` blocks a decision, do not invent the owner's answer. Record the dependency and ask the appropriate role or owner.
- Record completion in the PR that does the work. In that same PR set the roadmap item to `done`, tick its "Done when" boxes, and add the work-log and changelog entries. A merged PR is the approval, so the work is done at merge: do not open a follow-up PR just to mark earlier work done. If part of the work is unfinished, leave the item `doing` or `blocked` and say what is left.
- Update directly related docs and run the commands above. Keep generated agents' instructions in `agent-template/AGENTS.md`, not here.

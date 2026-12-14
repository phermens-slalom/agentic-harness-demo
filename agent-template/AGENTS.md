# Agent guide for __AGENT_NAME__ (__DIVISION__)

Read by the coding agent (Copilot) on every task. Keep it short and accurate. Each rule says why it exists, so you
can tell when a task is really asking for something the rule is there to prevent.

## Commands
- Install: `agents-cli install`
- Lint: `agents-cli lint`
- Test (local, no cloud credentials): `uv run pytest`
- Evals: follow [the eval guide](evals/README.md) for the approved live run; do not regress against the accepted baseline. The required checks compare against that baseline, so a regression fails the PR.

## Conventions
- Google ADK is the only agent framework. Do not add another. The platform's checks, evals and approvals are built on ADK.
- Keep PRs under ~150 changed lines; split otherwise. The harness policy (`max_lines_for_tier_1`) moves larger PRs out of the light review route, and reviewers read small PRs more carefully.
- Every bug fix includes a regression test; behaviour changes include an eval case. Tests stop the same bug returning, and evals are how behaviour is checked.
- Never edit: generated code, `evals/baseline/`. Generated code is overwritten on the next generation, and the baseline is what regressions are measured against, so AI Governance approves it.

## Boundaries
- Do not change `.github/` (workflows, CODEOWNERS), `*.tf`, `*.tfvars`, or IAM/access-management files unless the issue explicitly asks. They control the checks and who can approve, so a change needs governance approval.
- Do not add egress hosts, models, regions or data stores; those need AI governance team and Security approval. They decide where data goes and which systems can see it.
- Use only policy-approved regions; never a `global` endpoint. Residency rules require data to stay in approved locations.
- Never loosen Model Armor settings. They screen what the model reads and writes, and only the platform team may relax them.
- Do not add dependencies without saying so in the PR description. Reviewers and the supply-chain checks need to see them.

## Layout
- `agent/`: ADK agent. Tools in `tools.py` must be typed, documented and unit-tested, because ADK builds each tool's interface from them.
- `evals/`: golden set and thresholds. Add a case for every behaviour change.
- `docs/`: update `runbook.md` when behaviour or dependencies change. The runbook is what operators rely on after go-live.

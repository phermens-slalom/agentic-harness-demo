# Harness engineering and this harness

How the practices in OpenAI's "harness engineering" post line up with the parts of this harness. It is a reading aid, not
a claim that we follow the post. The post describes one team's internal product, built with no hand-written code. This
repository is a governed harness for agent-built changes, so the overlap is in ideas about repository structure and
feedback loops, and the differences are mostly about who approves and who is accountable. For OpenAI's orchestrator, see
[Symphony](SYMPHONY.md).

**Sources and limits.** Read on 14 December 2026 from a PDF print, saved by the project owner, of the OpenAI post
[Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/)
(11 February 2026, by Ryan Lopopolo). The whole text and its diagrams were read. The pages the post links to (its example
design docs, execution plans and architecture notes) were not. The post's figures (about a million lines of code, about
1,500 pull requests, three engineers growing to seven, 3.5 pull requests per engineer per day, an estimated tenth of the
time) are OpenAI's own and are not checked here. It describes one internal product over five months. It says itself that
the end-to-end autonomy it reports depends heavily on that repository's structure and tooling and should not be assumed
to generalise. A later revision may change any of this, so re-check this page if the post is updated. Anything about
the post that is not named here has not been checked.

## Mapping

Status: **Done** (built and tested), **Partly** (built in part, or with fakes), **Planned** (a roadmap item lists it
under "Done when"), **Different** (we chose another design on purpose), **Not planned**.

| Concept | In the post | In this harness | Status | Notes |
|---|---|---|---|---|
| No hand-written code | The team's rule: every line, including tests, CI and docs, is written by the agent. Humans never contribute code directly | No such rule. People write and review this repository, and every change is a reviewed pull request (AGENTS.md). What the harness governs is agent-built changes in generated agent repositories ([golden workflow](../../../policy/golden_workflow.yaml), build and verify stages) | Different | A constraint chosen to force the tooling to improve. We have no reason to forbid human code, and a human in the loop is the point of the approvers |
| Humans steer, agents execute | People prioritise work, turn feedback into acceptance criteria and check outcomes. The agent does the rest | The planner writes acceptance criteria, and a person approves the plan in phases 1 and 2 (D-04, `plan_approval: always` in [`risk_tiers.yaml`](../../../policy/risk_tiers.yaml)). Named approvers (`base_approvers`: `app_team` and `ai_governance`) approve the change | Partly | The human step is a port with a fake. A durable pause is R3, a GitHub-native gate is W5 |
| Short `AGENTS.md` as a map | A roughly 100-line file that points to deeper docs. A single large file failed: it crowds out the task, rots, and cannot be checked | [`AGENTS.md`](../../../AGENTS.md) is 39 lines of commands, layout and invariants. The generated agent's [`AGENTS.md`](../../../agent-template/AGENTS.md) is 28 lines, each rule with a reason. H0 set a limit of 120 lines | Done | No test pins the length. Agent steering files are tier 3, so a change needs AI governance and security approval |
| Docs as the system of record | A structured `docs/` folder is the record. What the agent cannot see in the repository does not exist for it, so chat and document decisions are pushed into the repo | [`docs/`](../../README.md) holds the vision, decisions, roadmap (the source of truth), open questions and work log. Policy is in `policy/`. Open questions name an owner and what they block | Partly | Answers still arrive from stakeholders outside the repository, and many `TODO(owner)` items wait on them |
| Plans as versioned artefacts | Light plans for small changes. Larger work has an execution plan, with progress and decision logs, checked in as active or completed | Roadmap items are the plans: status, "Done when" boxes and a prompt, with an append-only [work log](../../WORKLOG.md) and numbered decisions. A task's own plan (steps, files, acceptance criteria) is a `Plan` object held in memory and shown for approval | Partly | A runtime plan is not stored as a repository artefact. Durable sessions (R3) and audit rows (O1) would keep it |
| Progressive disclosure | A small entry point, with the agent taught where to look next | `AGENTS.md`, then the [documentation index](../../README.md) with reading paths, then [`docs/tech/`](../README.md). The planner and reviewer get `AGENTS.md`, the file tree and at most five named files, size-capped and scanned ([`repo_context.py`](../../../app/harness/factory/repo_context.py), [`routing.yaml`](../../../policy/routing.yaml)) | Partly | Nothing checks that every page is listed. The documentation index's technical table does not list the Scorers or Prompts pages. H7 plans an index check |
| Mechanical doc freshness | Linters and CI jobs check that the knowledge base is current, cross-linked and structured | [`tests/docs/test_links.py`](../../../tests/docs/test_links.py) checks that every relative link and heading anchor resolves in `docs/**/*.md`, `README.md` and `AGENTS.md`. [`test_glossary.py`](../../../tests/docs/test_glossary.py) checks that the glossary exists in the docs and on the site, in alphabetical order | Partly | These catch broken links and drift between two copies, not a page that no longer matches the code. H7 plans two more checks |
| Doc-gardening agent | A recurring agent scans for stale docs and opens fix-up pull requests | None yet. The automation machinery exists: a schedule opens an issue and nothing more (R8, D-18), dry-run until R2, with two disabled examples | Planned | [H5](../../ROADMAP.md#h5--doc-gardening-automation-a-weekly-issue-for-stale-docs). It opens an issue, not a pull request |
| Boring technology and agent legibility | Favour dependencies an agent can model and reason about in the repository. Sometimes re-implement a small helper rather than depend on opaque upstream behaviour | Python, pytest, ruff and `ty`, with a locked `uv.lock`. Google ADK is the only agent framework (AGENTS.md). A new dependency, model, host, region or data store is detected and adds approvers ([`capability_check.py`](../../../app/harness/control_plane/nodes/capability_check.py), S3), and dependency manifests are tier 2 | Partly | Our reasons are supply chain and governance, not legibility. There is no stance on re-implementing helpers |
| Invariants over implementations | Require what must hold (for example, parse data at the boundary) without prescribing how | AGENTS.md invariants and the policy files say what must hold: tiers, approvers, caps, residency, no tampering. The builder is told the goal and acceptance criteria, and may depart from the suggested steps if it explains why in the PR (H4) | Done | H4 and the G-series items |
| Layered architecture with structural tests | A fixed set of layers per domain, forward-only dependencies, cross-cutting concerns through one interface, all enforced by custom linters and structural tests | Ports and adapters: the workflow depends on [`ports.py`](../../../app/harness/ports.py), and adapters are swapped in. [`test_isolation.py`](../../../tests/app/harness/control_plane/scorers/test_isolation.py) checks that the workflow and the nodes do not import the scorers. [`test_layout.py`](../../../tests/test_layout.py) shapes the tests folder (test files mirror source files, and none is over 350 lines) | Partly | Nothing checks that `nodes/` avoids the adapters or a model SDK. By inspection on 14 December 2026 it does. [H6](../../ROADMAP.md#h6--architecture-tests-with-remediation-messages) plans the check |
| Lint messages that say how to fix | Because the lints are custom, their error messages carry remediation instructions into the agent's context | Some do. The layout test says to name shared test code `helpers.py` and to split a long file into a folder of themed files. A gate reason says what is needed ("split the task", "approvals needed from ..."). The link test names the broken target but not the fix | Partly | H6 plans to audit the messages and write the boundary messages this way |
| Taste invariants | A small set enforced statically: structured logging, naming for schemas and types, file size limits, reliability requirements | `ruff` and `ty`, `codespell`, the 350-line limit on test files, strict policy schemas that reject unknown keys, and the glossary order test. Australian English is a written rule | Partly | No check was found that enforces the choice of spelling variant, and no structured-logging rule was found |
| App legibility | The app boots per git worktree, the agent drives it through browser tooling, and logs, metrics and traces are queryable in a throwaway local stack | Not built. The builder is Copilot in GitHub's environment. Closest are A2 (a generated agent's redacted diagnostics, done) and H2 (a generated-project preflight, to do). Neither lets the builder see a running application | Not planned | The harness builds agent repositories, not user-interface applications. Revisit if the pilot shows builders failing for lack of runtime feedback |
| Agent-to-agent review loops | The agent reviews its own change, requests further agent reviews and iterates until every agent reviewer is satisfied. Humans may review but need not | A reviewer agent with a different identity and a different model from the planner (a warning is traced if they match), and a reviewer lockout in the gate. Findings feed back to the builder, at most 4 attempts ([`workflow.py`](../../../app/harness/factory/workflow.py)). A person is required at phase 1 | Partly | Until R7 the reviewer sees file names and repository context, not the diff. The reviewer's approval alone merges nothing. Optional human review is a deliberate difference |
| Agents merging their own PRs | Agents often squash and merge their own pull requests | The agent never merges. The gate returns a decision. At phases 1 and 2 `auto_merge_tiers` is empty, and phases 3 and 4 allow tier 1 only ([`risk_tiers.yaml`](../../../policy/risk_tiers.yaml)). The repository runs at phase 1 | Different | No harness code merges anything: `GitHubPort` has no merge call. Enforcement is GitHub's, through a required check and ruleset (D-03, R1) |
| Minimal gates and flaky reruns | Few blocking merge gates, short-lived pull requests, flaky tests handled by follow-up runs | The opposite. Six required checks, fail-closed on missing evidence (G1), tamper and new-capability detection, size limits (150 lines for tier 1, 400 for any PR), tiers and named approvers. A failing check escalates and is not retried | Different | The main difference. See below |
| Entropy clean-up | "Golden principles" kept in the repository, with recurring background tasks that scan for deviations and open small refactoring pull requests, most reviewed in a minute and auto-merged | None. Regression is caught by evals against a baseline and thresholds, not by a drift scan | Planned | H5, for documentation only. Code clean-up and auto-merging clean-up PRs are not planned: a change to application code is at least tier 2 (the default) |
| Quality grades | A quality document grades each product domain and architectural layer and tracks gaps over time | None. The advisory scorers (O4) grade finished runs against a rubric, which is a different thing, and they never feed the gate (D-19) | Not planned | A grade that nothing relies on would need the calibration step that O4 has not done (Q30) |
| Autonomy levels | The repository reached a point where one prompt can drive a feature from reproduction to merge, escalating when judgement is needed. The post says this should not be assumed to generalise | Autonomy is policy: phases 1 to 4 in [`risk_tiers.yaml`](../../../policy/risk_tiers.yaml) (D-11). Phase 1 is set. Raising a phase waits on evidence (O3, planned) | Partly | The phases and what each allows are tested. The criteria for moving up are not agreed (Q10) |

## Deliberate differences

- **Thin gates and self-merge.** The post runs with few blocking gates and lets agents merge their own pull requests. It
  gives the reason itself: where agent throughput far exceeds human attention, "corrections are cheap, and waiting is
  expensive". It also says the same practice would be irresponsible in a low-throughput environment. The team it
  describes is small (three engineers, later seven) and works on one internal product. This harness is for governed
  delivery, where named people approve a change and stay accountable for it (VISION: humans stay accountable). It
  has no evidence yet of the throughput the post's reasoning depends on, since it has not run against real work (E1 is
  blocked). So the gate is deterministic and fails closed, and a person approving is the default. At phases 1 and 2
  nothing auto-merges, and from phase 3 only tier 1 can. Autonomy goes up by a phase change that needs evidence (D-11,
  O3), not by removing gates.
- **People are required, not optional.** The post pushes review towards agent-to-agent and says humans may review but need
  not. Here the AI governance team reviews every agent pull request at phase 1, and the files that control the gate are
  tier 3 (D-02). A reviewer agent's opinion is advisory: the merge gate and the approvers decide.
- **No hand-written-code rule.** See the first row. The constraint is the post's way of forcing the tooling to get good.
  It does not fit a setting where a person approving the change is part of the control.
- **Constraints are policy, not only code structure.** The post enforces architecture with linters and structural tests
  inside one repository. We also keep the rules that govern the agent (tiers, approvers, residency, input scanning) in
  `policy/` files that are themselves tier 3, so an agent cannot edit the grader that judges it.
- **Quality grades and drift scans stay advisory.** Anything that grades work is advisory and never feeds the gate (D-19).

## Not taken from the post

- **Zero hand-written code, and agent-only review.** See the differences above.
- **Auto-merging clean-up pull requests.** Phase 1 auto-merges nothing, and H5 opens an issue only.
- **A flaky-test policy of follow-up runs.** A failing required check stays failing.
- **Per-worktree app boot, browser automation and a local observability stack.** See the app-legibility row.
- **Quality grades for domains and layers.** See the quality-grades row.
- **Re-implementing small helpers instead of depending on libraries.** Dependency changes are reviewed as a supply-chain
  risk, and the post's example (a concurrency helper) has no equivalent need here.

Three ideas are taken as roadmap items: a weekly docs-drift automation
([H5](../../ROADMAP.md#h5--doc-gardening-automation-a-weekly-issue-for-stale-docs)), architecture tests with remediation
messages ([H6](../../ROADMAP.md#h6--architecture-tests-with-remediation-messages)) and light doc-freshness checks
([H7](../../ROADMAP.md#h7--light-doc-freshness-checks)). The runtime ideas from Symphony are "Consider" notes, covered on the
[Symphony page](SYMPHONY.md).

## Related

[Symphony](SYMPHONY.md) · [Open Factory Spec](OPEN_FACTORY_SPEC.md) · [Prompts and agent signals](../PROMPTS.md) · [Roadmap H0](../../ROADMAP.md#h0--root-agentsmd--claudemd-for-the-harness-repo) · [Roadmap H4](../../ROADMAP.md#h4--unhobble-prompts-and-agent-signals) · [Decisions in the roadmap](../../ROADMAP.md#decisions)

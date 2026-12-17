# Automations

An automation starts work from a schedule or an alert instead of a person typing an issue. It does one thing: it opens a
GitHub issue. Everything after that is the workflow as it was. Roadmap item R8, decision D-18.

Source idea: the Open Factory Spec's automations (see [the spec mapping](comparisons/OPEN_FACTORY_SPEC.md)). We keep the idea and
add the limits our governance needs.

## What and why

Today a person must label an issue `agent:*` before the workflow acts. Some work should start without that: a weekly
dependency check, or a bug fix after a production alert. The risk is that a trigger becomes a way round the controls.
So the only thing a trigger can do is open an issue with two labels:

- **one existing `agent:*` route label** from `policy/routing.yaml`, for example `agent:deps`, and
- **`automation:<name>`**, a provenance label that says which automation opened it.

```ascii
 schedule (cron string) ─┐
                         ├─► automation ─► issue [agent:deps, automation:<name>]
 alert payload ──────────┘   (renders,        │
   (untrusted, allowlisted,   skips if        ▼
    size-capped, scanned)     one is open)   the workflow, unchanged:
                                             route ─► input guard ─► triage ─► plan approval
                                             ─► build ─► review ─► merge gate ─► approvers
```

## The trust model (D-18)

An automation-created issue gets no extra trust. A test runs the same issue with and without the provenance label and
checks the outcome, the tier, the approvers and the plan-approval call are identical. A person who adds
`automation:<name>` to their own issue gains nothing, and a `automation:*` label alone does not route (only an `agent:*`
label does).

An automation **cannot** set or override:

- a model, skills, budgets, the phase, a tier or approvers,
- any label other than its route label and its provenance label,
- the repositories beyond the exact names listed for it.

This mirrors the spec, which forbids per-run overrides (`model`, `harness`, `runner`, `secrets` and others) on an
automation that targets a stage (SPEC section 5.4). We go further: there are no overrides at all.

Why it holds:

- The definitions are under `policy/`, so changing one is a tier 3 change that needs AI governance and security
  approval. So is `.github/workflows/automations.yml`. Tests check both.
- The files are strictly validated. Unknown keys are rejected, and the template front matter may hold only `name` and
  `title`. A template that sets `model`, `skills`, `budgets`, `phase`, `tier`, `approvers` or `labels` fails with a
  message that names the key.
- Nothing is enabled silently: every template must be in the registry and the other way round.
- The workflow has `permissions: {}` at the top and `contents: read` on its one job. It has no way to write until R2.

## Alert payloads are untrusted

An alert comes from a monitoring system and can hold text an attacker influenced (log lines, URLs, user input). So:

1. **Allowlist.** Only the fields named in the automation's `alert_fields` are read. Anything else in the payload is dropped.
   Nested values are dropped; only strings, numbers and booleans are used.
2. **Size cap.** Each field is cut to `max_alert_field_chars`, the title to `max_title_chars` and the body to `max_body_chars`
   (`policy/automations.yaml`).
3. **Scanned.** The allowlisted text goes through the input guard on the `alert` surface before anything is rendered. In
   `enforce` mode a hit blocks the automation and no issue is opened. In `shadow` mode the hit is recorded and it carries
   on. If no guard is configured the alert is **refused**, which is stricter than the main workflow, because nobody has
   read this text.
4. **Flattened and quoted.** A value becomes one line of printable characters with backticks removed, inside an inline
   code span. It cannot add Markdown, links or an `@mention`, and the template says to treat it as data.
5. **One pass.** Placeholders are filled once, so `{{ alert.x }}` inside a payload is not expanded.
6. **Scanned again.** The opened issue then goes through the normal `issue` guard scan like any other.

Results and logs carry the automation name, the status and guard rule ids. They never carry payload text.

## How it runs

| Part | Does |
|---|---|
| `policy/automations.yaml` | The registry: size limits and the list of automations, each with name, description, `enabled`, `trigger`, `repos`, `route_label`, `max_open_issues` and (alerts only) `alert_fields` |
| `policy/automations/<name>.md` | Front matter (`name`, `title`) and the issue body. `{{ alert.<field> }}` is the only placeholder. |
| `app/harness/factory/automations.py` | `load`, `render`, `fire`, and `Registry.due` |
| `GitHubPort.create_issue`, `find_open_issues` | The only GitHub calls an automation makes. Fakes only today. |
| `agentic-bootstrap automations check` | Validates the definitions |
| `agentic-bootstrap automations fire` | `--schedule "<cron>"` fires the enabled automations with that exact cron string. `--name <name>` fires one. `--payload file.json` supplies an alert. Dry-run only. |
| `.github/workflows/automations.yml` | Runs `fire` on `workflow_dispatch` and on its `schedule` entries |

**Schedules.** GitHub runs the workflow at the times in its `on.schedule` and gives the cron string in
`github.event.schedule`. `due` compares that string with each enabled automation's `schedule`. There is no cron library
and no time maths. The workflow's cron set must equal the enabled schedules in the registry, and a test fails if they drift.
A cron is five numeric fields in UTC. The minute must be a single number, so an automation fires at most hourly. That is a
starting value (`TODO(AI governance team)`); R5's caps are the real limit on volume. GitHub runs scheduled workflows only
from the default branch and may delay them.

**One at a time.** Before opening an issue, `fire` asks the port for open issues with the label `automation:<name>`. If
`max_open_issues` (default 1) are open it skips. If the lookup fails it skips and reports a failure, rather than risk a
duplicate. The key is the automation name, so other automations are unaffected.

**Dry-run today.** Until R2 gives a real `GitHubPort`, the job renders and prints the issue and creates nothing. It says the
open-issue check was not made. The printed body holds template text and capped, allowlisted fields only.

## How to add one

1. Pick an existing route label from `policy/routing.yaml`. Do not add a new route for an automation.
2. Add an entry to `policy/automations.yaml` with `enabled: false`. Give it a lowercase `name` (letters, digits, `-`),
   a `description`, one trigger, exact `owner/repo` names and a `route_label`. For an alert, list `alert_fields`.
3. Add `policy/automations/<name>.md`. The front matter holds `name` and `title` only. Write the issue as a goal and a
   definition of done, not as steps. Do not tell the agent to skip a check or an approval.
4. Run `uv run agentic-bootstrap automations check`.
5. Add or update a dry-run eval task in `evals/golden_tasks/` (a policy change needs one) and a test if you add behaviour.
6. Open a PR. It is tier 3, so AI governance and security approve it.
7. To enable it, a second reviewed PR sets `enabled: true`. For a schedule, add the same cron string to
   `.github/workflows/automations.yml` in that PR; the test fails if you do not.

## What waits on others

- Live issue creation and the real `find_open_issues`: **R2**. The real lookup must count only issues the workflow's GitHub App
  opened, because anyone with triage access can add an `automation:<name>` label and would otherwise stop an automation
  firing.
- Receiving a real alert: **R4** (the ingress), and which alert source to use (for example Cloud Monitoring): **Q28**,
  for the platform team.
- Who owns the definitions and approves enabling one: **Q27**.
- The daily caps, concurrency cap and kill switch: **R5**. Automation-created issues are ordinary issues, so R5's caps apply
  to them.

## Examples (both disabled)

| Name | Trigger | Route | Does |
|---|---|---|---|
| `weekly-dependency-check` | `17 21 * * 0` (Sunday 21:17 UTC) | `agent:deps` | Asks for a review of out-of-date and vulnerable dependencies as a normal PR. Dependency manifests are tier 2, so a person still approves. |
| `alert-bug-fix` | alert source `cloud_monitoring_example` (a placeholder name) | `agent:bugfix` | Asks for a fix and a regression test for an alert, using only `service`, `severity` and `summary`. |

## Related

[Input guard](INPUT_GUARD.md) · [Open Factory Spec mapping](comparisons/OPEN_FACTORY_SPEC.md) · [Roadmap R8](../ROADMAP.md#r8--automations-scheduled-and-alert-triggered-issues) · [Decisions](../DECISIONS.md)

# Open Factory Spec and this harness

How the concepts in the [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec) (v0.1, maintained by Warp,
MIT licence) line up with the parts of this harness. It is a reading aid, not a claim that we follow the spec.

**Sources and limits.** Read: the README, `docs/automations.md`, `docs/scorers.md` and `SPEC.md` (section titles, the
automation rules in section 5.4, the scorer rules in 5.7 and the benchmark rules in 5.8). I read them through a tool that
summarises pages, so the section references below are accurate to that summary and I could not check exact wording. The
JSON Schemas under `schemas/` were not readable, so the exact shape of `workers` and any other optional scorer fields
are **TODO: UNCONFIRMED**, as is any detail not named here. We do not implement the spec's file formats (`factory.yaml`,
`automation.md` with `triggers`, JSON schemas). We took the idea of automations (R8) and of scorer files (O4).

## Mapping

Status: **Done** (built and tested), **Partly** (built in part, or with fakes), **Planned** (in the roadmap), **Different**
(we chose another design on purpose), **Not planned**.

| Spec concept | In the spec | In this harness | Status | Notes |
|---|---|---|---|---|
| Factory (`factory.yaml`) | The shared base: repositories, credentials, work sources, worker defaults, governance | `policy/*.yaml` and `app/harness/`. Generated agents have `spec.yaml` ([`spec.yaml.example`](../../spec.yaml.example)). | Different | No single factory file. Policy is split by concern and validated by strict schemas (G7). |
| Blueprint | Optional stages with natural-language transitions that agents choose | `policy/golden_workflow.yaml` (the eight stages and who approves) and `workflow.py` (`IssueToMerge`) | Different | Transitions are plain code, not model-chosen. See "Deliberate differences". |
| Gates | Human pause points that open on a condition and wait for a response | Plan approval (`HumanGate`, rule in `risk_tiers.yaml`), the merge gate and the named approvers | Partly | The human step is a port with a fake. A durable pause is R3, a GitHub-native gate is W5. |
| Foreman | One lead worker that coordinates the others | None | Different | A deterministic orchestrator coordinates fixed roles. No LLM decides the next step. |
| Workers | Agents that do the work, one foreman plus specialists | Triager, planner and reviewer (ADK, `adk_agents.py`), builder (Copilot, `copilot_builder.py`) | Partly | Fixed roles behind ports. A role's model comes from config. The live run is not done. |
| Skills | `SKILL.md` playbooks, shared or per worker | `skills/`, `skills.py`, `policy/skills.lock.yaml` | Partly | Skills load only from a pinned revision with a SHA-256 each. The lock is empty (Q7). |
| Runners | Sandboxes (Linux, macOS, Windows) for compute and setup | Copilot's own environment (`agent-template/.github/workflows/copilot-setup-steps.yml`), an optional Cloud Run sandbox (`sandbox/`, stub) | Partly | We do not define runners ourselves. D-10 makes builder residency a gate. |
| **Automations** | Triggers that start work from code events, schedules or alerts; cron in UTC; no per-run overrides on a stage target | `policy/automations.yaml`, `policy/automations/`, `app/harness/automations.py`, `.github/workflows/automations.yml` ([Automations](AUTOMATIONS.md)) | **Done** (R8) | Dry-run until R2. Only schedule and alert triggers, no code-event triggers (an issue label already is one). An automation only opens an issue (D-18). |
| Webhooks | Authenticated third-party sources (token, url-token or signature) that feed automations | Planned ingress in R4 (D-06): signature check, dedupe on delivery id, queue | Planned | A real alert source is Q28. Alert payload handling is built (allowlist, caps, guard). |
| **Scorers** | LLM-as-a-judge graders of run quality and efficiency (SPEC.md 5.7): `scorers/<slug>/scorer.md`, one target, labels, `passingScore`, `samplingRate` | `evals/scorers/<slug>/scorer.md`, `app/harness/scorers.py`, `run_evals.py --scorers` ([Scorers](SCORERS.md)) | **Done** (O4), advisory only | We follow the file rules in 5.7 and refuse `stages` (no blueprint). A score never changes a decision, tier, approver or CI result, and the gate never calls an LLM (D-19). Scripted only; no live run yet. The reviewer agent and E2 (measure the reviewer) are separate. |
| Benchmarks | Repeatable task suites; each `startingRepoRefs` entry MUST pin a repository to an exact 40-character commit SHA (5.8), to compare configurations | `evals/golden_tasks/` (dry-run), E1 (live replay, blocked), E3 | Partly | Dry-run tasks are scripted. Live replay waits on pilot repositories. **Recommended for E1:** pin each replay task's base to a full 40-character SHA, checked on load. Not yet adopted. |
| Secrets | Named only; values never in factory files | GitHub App and Workload Identity Federation, no personal tokens, a secret scan in CI (D-08), nothing sensitive in traces | Partly | The real GitHub App client is R2 (blocked). |
| Network policy | `networkPolicy: {}` denies all non-platform egress | Declared egress hosts in the agent spec, the Copilot firewall allowlist, `capability_check.py` (new hosts add approvers), residency in `residency.py` | Partly | Network-level egress is not built (W1). |
| Schemas | JSON Schemas for editor validation | Pydantic strict models in `policy_validation.py`, with cross-file checks | Different | Python models, not JSON Schema. They reject unknown keys. |

## Deliberate differences

- **Scorers are advisory only.** In the spec, scorers grade completed work and feed a self-improvement loop. Here a score
  is never an input to a decision, and no rubric is relied on until it has been compared with human outcomes (D-19).
- **No LLM foreman.** The spec lets a lead agent pick the next stage. Here the merge gate never calls an LLM, and the
  orchestrator is plain code that is read line by line. Models do bounded jobs (triage, plan, review, build).
- **Governance the spec does not have.** Risk tiers by path, a RACI with named approvers, tier 3 for the files that control
  the gate (D-02), deterministic plan approval (D-04), the input guard on every untrusted surface, tamper and
  new-capability detection, data residency, reviewer lockout, an offline adversarial eval set and thresholds.
- **Stricter automations.** The spec bans per-run overrides for a stage-targeting automation. We allow none: an automation
  has no way to set anything but its two labels, the target repositories are exact names, and the whole definition is a
  tier 3 file. Alert payloads are allowlisted, size-capped and scanned.
- **GitHub is the hand-off.** An automation produces an issue, the same object a person produces. The spec dispatches a
  prompt to a worker or a blueprint stage.

## Not taken from the spec

Multi-harness support, computer-use runners, and a hosted implementation. None is planned. (LLM scoring is taken, as advisory scorers.)

## Related

[Scorers](SCORERS.md) · [Automations](AUTOMATIONS.md) · [Roadmap O4](../ROADMAP.md#o4--advisory-scorers-for-finished-runs) · [Roadmap R8](../ROADMAP.md#r8--automations-scheduled-and-alert-triggered-issues)

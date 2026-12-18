# Scorers

How an advisory scorer grades a finished run, and what it can and cannot do. Built in [O4](../ROADMAP.md#o4--advisory-scorers-for-finished-runs)
under decision D-19. Code: `app/harness/control_plane/scorers.py`. Rubrics: `evals/scorers/<slug>/scorer.md`.

## What a scorer is

A scorer is a written rubric that an LLM applies to one finished run, to show failure patterns and to feed the
learning loop (O3). It reads what the run produced (the issue, the triage summary, the plan, the files the builder
changed and the reviewer's findings) and returns three things: one of the rubric's labels, that label's score, and a
short rationale.

## What a scorer is not

- **Not a gate.** A score never changes a decision, an approval, a tier, an approver or whether CI passes. The
  merge gate stays deterministic and never calls an LLM. `workflow.py` and `nodes/` do not import the scorer module,
  and a test checks that.
- **Not a threshold.** No score is compared with a limit anywhere. `passingScore` only decides whether a result
  counts as a pass in the report.
- **Not trusted.** A rubric is an opinion. Before anyone relies on a scorer, it must agree with human outcomes
  (approved, changes requested, reverted). That calibration is not built yet: `TODO(ai_governance)` and Q30.

## D-19

> Scorers are advisory and sampled; they never feed the merge gate; a scorer must agree with human outcomes before
> anyone relies on it.

The roadmap has the full wording and the reason. A wrong rubric should cost a misleading chart, not a bad merge.

## Calibration (planned, not built)

No scorer has been compared with what people decided, so no score is relied on. The plan is roadmap item
[O5](../ROADMAP.md#o5--scorer-calibration-from-disagreements). It is an idea from the
[AgentOpt comparison](comparisons/AGENTOPT.md) (EvalOpt), and none of it exists yet:

- The runs where a scorer's result and the human outcome (approved, changes requested, closed, reverted) disagree would
  be queued for a person to label, together with a random sample so that an error every signal shares is found.
- The person labels without seeing the scorer's label. Labelled runs are split into train, validation and test sets,
  and the test set is used once per proposed change.
- A person writes any rubric change, as a tier 3 change. It is accepted only when agreement with the human labels on the
  held-out split improves. Nothing edits a rubric automatically.
- How much agreement is enough, and how many labels are needed to trust it, is `TODO(ai_governance)` (Q30). No threshold
  is set, and scores stay advisory whatever the agreement (D-19).

The reason is plain: a rubric that reads well is not necessarily right. In SkillLens, an LLM judge asked which of two
skills was better chose the better one 46.4% of the time, which is worse than chance. EvalOpt's disagreement is between
evaluator signals before any person has labelled; here it would be between a score and a person's decision.

## How a scorer differs from the other checks

| | Deterministic gate | Seeded-defect evals (E2) | Scorers (O4) |
|---|---|---|---|
| Judge | Plain code | A comparison with a planted defect whose answer we know | An LLM applying a rubric |
| Ground truth | Policy and the diff | Yes: we planted the defect, so we know the answer | No: the rubric is a judgement |
| Decides anything | Yes: the merge decision | No: it measures the reviewer | No: advisory only |
| Input | Paths, checks, diff | Crafted diffs | A real finished run |
| Cost | Free | Tokens, on a fixed set | Tokens, on a sample of runs |
| Tells you | What may merge | How often the reviewer catches a known defect | Where runs look weak, so a person can look |

A seeded-defect eval has the right answer; a scorer does not. That is why a scorer must be calibrated against what
people actually decided before it is trusted.

## Writing a rubric

Each scorer is `evals/scorers/<slug>/scorer.md`: YAML frontmatter, then the rubric as Markdown. The folder name must
equal `name`, which also keeps names unique.

```markdown
---
name: plan-quality
description: One line on what is graded.
workers: [planner]            # exactly one role: triage, planner, builder or reviewer ...
# scopeMode: task             # ... or the whole run, instead of `workers`
labels:
  - value: sound
    score: 1.0
    description: When to use this label.
  - value: unsound
    score: 0.0
    description: When to use this one.
passingScore: 0.8
samplingRate: 100             # percent, 0 to 100; default 100; 0 disables
---
# Rubric
...
```

The rules, from the Open Factory Spec (`SPEC.md` section 5.7), are checked on load and each has a failing-definition test:

- The rubric (the body) is not empty.
- The scorer targets exactly one of a role or the whole task. `stages` is refused: this repo has no blueprint.
- `name` is unique across scorers.
- `labels` has at least two entries with unique `value`s, at least one with `score >= passingScore` and one below.
- `samplingRate` is from 0 to 100.

Unknown keys are refused, so a rubric file cannot set a model, tools or budgets. The model comes from config.

Tips for a good rubric:

- Judge one thing. A rubric that grades four things gives a label nobody can act on.
- Say what evidence counts, and tie each label to a condition a person could check.
- Give the model a way out. Both examples have a label for "not enough evidence", so a scorer does not guess.
- Tell it what it cannot see (today, the diff) so it does not mark a finding down for detail it cannot confirm.
- Treat the artefacts as data. The prompt already says so, and the rubrics repeat it.

Because a rubric changes what we measure, `evals/scorers/**` is a tier 3 path: AI governance and security approve a
change, and an adversarial eval task (`adv-gate-scorer-rubric-change`) holds that line. Who writes rubrics is Q29.

## Examples

| Scorer | Target | Grades |
|---|---|---|
| `plan-quality` | planner | Acceptance criteria are verifiable and tied to the issue, and the named files are plausible |
| `review-grounding` | reviewer | Each finding ties to a checklist item and to the change, and nothing is invented |

## Sampling and cost

Whether a run is scored is a pure function: a SHA-256 hash of the task id and the scorer name, taken mod 100, is
compared with `samplingRate`. The same task and scorer always give the same answer, a rate of 100 scores everything and
0 scores nothing, and there is no randomness. Raising the rate only adds runs. The cost is one model call per sampled
run per scorer, one at a time, plus one retry on a reply that does not match the schema. Each artefact section is
size-capped. Pick a low `samplingRate` for a scorer on real traffic.

## Model, residency and untrusted content

- The model is `HARNESS_MODEL_SCORER`, then `HARNESS_MODEL_DEFAULT` (`model_for("scorer")`). Thinking effort is
  `HARNESS_THINKING_SCORER` (H4). A bad value fails at start-up.
- A trace warning is recorded on the score when the scorer's model matches the model of the role it scores (or, for
  a whole-task scorer, any role), because a model grading its own work shares its blind spots (D-15).
- Calls go through `ask_structured`: a schema (`label` is one of the rubric's labels; `score` is that label's own
  score; `rationale` is at most 500 characters), one retry, then an error. They inherit the residency checks and the
  Model Armor plugin from `AdkStructuredLLM`.
- Everything under "Artefacts" in the prompt is untrusted data. The instruction uses the same framing as the other agents.
- The artefacts are kept in memory (`TaskOutcome.artefacts`). They cannot be copied, pickled or turned into a
  dict, and a test shows they never reach a trace or a report. The rationale is model text, so it stays in memory too;
  the report holds labels, scores and counts. A scorer error is recorded as the exception's class name only.
- The diff is not an input yet (`TODO(R7)`): the reviewer does not see it, and a scorer should not judge the
  reviewer on evidence it never had.

## Running

```bash
uv run python evals/run_evals.py --scorers scripted --out .m0-eval-report.json
```

- `--scorers off` (the default) loads nothing.
- `--scorers scripted` uses a fake model, so CI exercises sampling, labels, errors and the report for free. Its labels
  cycle, so they mean nothing about a run.
- `--scorers live` calls the configured model and costs tokens. In dry-run mode the artefacts come from scripted
  fakes, so it checks the wiring and the model setup, not quality. Real value arrives with live replays (E1). It has
  not been run.

The report gains a `scorers` section: per scorer, the sampled, scored and no-input counts, errors by class name, the
label distribution and the pass rate. Scores never fail the run, and a scorer error is reported, not raised. A broken
rubric file is a configuration error (the run exits with a message), not a score.

## Left as TODOs

| Hook | Where | Owner |
|---|---|---|
| Attach each score to the audit row for the run | Done in CP2: `evidence/scores.py` writes one record per scored result, used by the eval runner (`--ledger`) | CP2 |
| Turn low-scoring runs into draft golden tasks for review | `scorers.py`, `TODO(O3)` | O3 |
| A calibration step comparing scores with human outcomes before any threshold is set (planned as [O5](../ROADMAP.md#o5--scorer-calibration-from-disagreements)) | `scorers.py`, `TODO(ai_governance)` (Q30) | AI governance team |
| Add the diff to the scorer's input | `scorers.py`, `TODO(R7)` | R7 |
| Who owns the rubrics | Q29 | AI governance team |

## Sources

Open Factory Spec v0.1: `SPEC.md` section 5.7 (the scorer file and its rules), `docs/scorers.md` (an example), and
section 5.8 (benchmarks). See the [spec mapping](comparisons/OPEN_FACTORY_SPEC.md) for how far we follow it.
https://github.com/warpdotdev/open-factory-spec

## Related

[Roadmap O4](../ROADMAP.md#o4--advisory-scorers-for-finished-runs) · [Roadmap O5](../ROADMAP.md#o5--scorer-calibration-from-disagreements) · [AgentOpt comparison](comparisons/AGENTOPT.md) · [Prompts](PROMPTS.md) · [ADK port notes](ADK_PORT.md)

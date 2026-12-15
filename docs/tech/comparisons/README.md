# Comparisons

How outside specifications and practices line up with this harness. Each page is a reading aid, not a claim that we
follow the source: it says what was read and when, maps each concept to the part of this repository it touches, and
records where we chose a different design and why.

| Page | Source | What it covers |
|---|---|---|
| [Open Factory Spec](OPEN_FACTORY_SPEC.md) | Warp's Open Factory Spec v0.1 | Factory, blueprints, gates, workers, automations, scorers and benchmarks, with the narrowings we chose |
| [Symphony](SYMPHONY.md) | OpenAI's Symphony orchestrator post and its `SPEC.md` | The tracker as control plane, dispatch and retries, workspaces, hand-off to review, and what Symphony leaves to each implementation |
| [Harness engineering](HARNESS_ENGINEERING.md) | OpenAI's "harness engineering" post | Short `AGENTS.md` files, docs as the record, architecture tests, doc-gardening, thin merge gates and autonomy |
| [AgentOpt](AGENTOPT.md) | Microsoft Research's AgentOpt series: Freehand, SkillOpt, SkillLens, Resource2Skill, EvalOpt and EnvOpt, plus Vertex AI's prompt optimiser | A minimal builder harness, evidence before a skill, prompt or rubric changes, calibrating a judge against people, and why nothing is adopted as a package |
| [Internal factory](INTERNAL_FACTORY.md) | A private, spec-driven software factory, read in anonymous mode | A spec compiled to a graph, a verdict that names its definition of verified, a findings ledger with recurrence counts, observation versus action, and an immutable evidence bundle |

## Rules for a comparison page

- Open with **Sources and limits**: what was read, when, from which copy, and what was not read. Name the revision
  where there is one. Paraphrase the source, with at most one short quote.
- Use one mapping table (concept, what the source says, what this harness has with file links, status, notes). Check
  every "in this harness" cell against the code and the docs, not against another summary.
- Statuses are **Done** (built and tested), **Partly**, **Planned** (a roadmap item lists it under "Done when"),
  **Different** (chosen on purpose) and **Not planned**. Never mark something built that is only planned.
- Then list **Deliberate differences** and **Not taken**, each with its reason.
- Add a page here, and a row to the table above and to [`docs/tech/README.md`](../README.md), in the same pull request.

# Technical docs

How individual parts of the control plane and this repo are built and operated. For the project as a whole (vision, architecture,
decisions, roadmap), see the [documentation index](../README.md).

| Document | What it covers |
|---|---|
| [Control plane](CONTROL_PLANE.md) | The canonical description of the pivot to a governance control plane on Gemini Enterprise: the three layers and their contract, DDRR, the stage × DDRR matrix, the metaphor, an evidence schema sketch, and what the Google platform provides versus what we build |
| [Input guard](INPUT_GUARD.md) | How untrusted text is scanned before a model reads it: Model Armor, Sunglasses, the composite scanner, shadow mode, the guarded surfaces and the adversarial evals |
| [ADK port notes](ADK_PORT.md) | How the LLM adapters work today (structured output, runners, residency, repo context, skills), and notes for porting to an ADK 2.0 Workflow |
| [Automations](AUTOMATIONS.md) | How a schedule or an alert opens a GitHub issue (and nothing more): the trust model, alert payload handling, the dry-run workflow and how to add one |
| [Scorers](SCORERS.md) | Advisory, sampled LLM graders of finished runs: what they are and are not (D-19), how to write a rubric, sampling and cost, and how they differ from the gate and from seeded-defect evals |
| [Comparisons](comparisons/README.md) | How outside specifications and practices map onto this repo, with status and the deliberate differences. Not claims that we follow them |
| [Open Factory Spec](comparisons/OPEN_FACTORY_SPEC.md) | How the spec's concepts map onto this repo: automations, scorers, gates, workers and benchmarks |
| [Symphony](comparisons/SYMPHONY.md) | How OpenAI's Symphony orchestrator maps onto this repo: the tracker as control plane, dispatch, retries, workspaces, hand-off to review and trust posture |
| [Harness engineering](comparisons/HARNESS_ENGINEERING.md) | How OpenAI's harness-engineering practices map onto this repo: `AGENTS.md` as a map, docs as the record, architecture tests, doc-gardening, thin merge gates and autonomy |
| [AgentOpt](comparisons/AGENTOPT.md) | How Microsoft Research's AgentOpt series maps onto this repo: a minimal harness (Freehand), skills (SkillOpt, SkillLens, Resource2Skill), evaluators (EvalOpt) and training environments (EnvOpt), and the two ideas taken as roadmap items |
| [Internal factory](comparisons/INTERNAL_FACTORY.md) | How a private, spec-driven software factory maps onto this repo (anonymous): a graph of work, pinned criteria, a findings ledger, observation versus action, evidence bundles, and the ideas taken as roadmap items |
| [Prompts and agent signals](PROMPTS.md) | The principles behind the agents' instructions (goal, reasons, limits, problem reports, effort as config), where each lives in the code, and what a problem report can and cannot do |
| [Project site](SITE.md) | The static GitHub Pages site: what it holds, how to deploy and update it, and its sources |

## What goes here

- A document goes here when it explains how one component or part is built, wired or operated, and a
  reader would only need it when working on that part.
- A document stays in [`docs/`](../README.md) when it is about the project as a whole: what it is for, how it is
  organised, what was decided, what is open, and how to use or contribute to it.
- Keep the same rules as the other docs: plain English, facts only, and **TODO: UNCONFIRMED** for anything the repo
  does not confirm. Link to the roadmap rather than copying it.
- A comparison with an outside specification or practice goes in [`comparisons/`](comparisons/README.md), not directly here.

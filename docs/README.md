# Documentation index

Start here. Pick the path that matches why you are reading.

This repo is becoming a governance control plane for AI agents on Gemini Enterprise Agent Platform, built with ADK. Its three pillars
are governance, observability, and auditability and accountability. The split into three layers (the Google platform, the control plane and the
reference implementation) is **proposed** (D-20 to D-23), and the code split (CP1) is built. The canonical description is
[Control plane](tech/CONTROL_PLANE.md). The other docs summarise it and link back to it.

## Reading paths

| You are... | Read in this order |
|---|---|
| New and want the big picture | [Vision](VISION.md) → [Control plane](tech/CONTROL_PLANE.md) → [Delivery process](DELIVERY.md) → [Examples](EXAMPLES.md) → [Glossary](GLOSSARY.md) |
| A developer who wants to run it | [Getting started](GETTING_STARTED.md) → [Architecture](ARCHITECTURE.md) → [Contributing](CONTRIBUTING.md) |
| Wants to know how governance, evidence and Google's platform fit together | [Control plane](tech/CONTROL_PLANE.md) → [Architecture](ARCHITECTURE.md) → [Decisions](DECISIONS.md) (D-20 to D-23) |
| A reviewer or approver | [Vision](VISION.md) → [Personas](PERSONAS.md) → [Security](SECURITY.md) → [Decisions](DECISIONS.md) → [Open questions](OPEN_QUESTIONS.md) |
| Looking for what is done and what is next | [Roadmap](ROADMAP.md) → [Changelog](CHANGELOG.md) → [Open questions](OPEN_QUESTIONS.md) |
| Stuck | [FAQ](FAQ.md) |
| Publishing or updating the project site, or changing the adapters or the input guard | [Technical docs](tech/README.md) |

## Project docs

Broad documents about the project as a whole. They live in this folder.

| Document | What it is |
|---|---|
| [Vision](VISION.md) | The short summary: the control plane idea, the three layers, the stage × DDRR matrix, what the repo is for and what each folder holds |
| [Delivery process](DELIVERY.md) | The proposed lanes from idea to production (the human journey that the control plane governs), their exit requirements and what enforces them, a proposed lane-aware RACI, reliability and standards |
| [Personas](PERSONAS.md) | Who works in which lane, how they come in, and what they raise or approve |
| [Architecture](ARCHITECTURE.md) | The three layers and the contract between them, then a technical breakdown in three levels (context, containers, components) |
| [Examples](EXAMPLES.md) | Worked examples using a document-processing agent |
| [Glossary](GLOSSARY.md) | Acronyms, roles, terms and roadmap codes in plain English |
| [Getting started](GETTING_STARTED.md) | Install, run, test and try the bootstrap |
| [Contributing](CONTRIBUTING.md) | How to change this repo safely, and how work is recorded as done |
| [Security](SECURITY.md) | The controls in place, what they do not cover, and known gaps |
| [Decisions](DECISIONS.md) | The design decisions in plain English, with their status |
| [Open questions](OPEN_QUESTIONS.md) | What is blocked or unknown, and who owns the answer |
| [FAQ](FAQ.md) | Common questions and fixes |
| [Changelog](CHANGELOG.md) | What changed, by date, and the design choices behind the first version |
| [Roadmap](ROADMAP.md) | The full backlog, decisions and acceptance criteria (the source of truth), including the control plane milestone (CP0 to CP9) |
| [Work log](WORKLOG.md) | The append-only log of what each PR changed and what was learned |

## Technical docs

How individual parts are built and operated. They live in [`tech/`](tech/README.md).

| Document | What it is |
|---|---|
| [Control plane](tech/CONTROL_PLANE.md) | The canonical description of the control plane pivot: three layers, DDRR, the stage × DDRR matrix, the metaphor and what Google's platform provides |
| [Input guard](tech/INPUT_GUARD.md) | How untrusted text is scanned: Model Armor, Sunglasses, the composite, shadow mode and the adversarial evals |
| [Automations](tech/AUTOMATIONS.md) | How a schedule or an alert opens a GitHub issue and nothing more, and the Open Factory Spec [mapping](tech/comparisons/OPEN_FACTORY_SPEC.md) |
| [ADK port notes](tech/ADK_PORT.md) | How the LLM adapters work today, and notes for the ADK 2.0 port |
| [Comparisons](tech/comparisons/README.md) | How outside specifications and practices map onto this repo. These are reading aids, not claims that we follow them: the Open Factory Spec [mapping](tech/comparisons/OPEN_FACTORY_SPEC.md), [Symphony](tech/comparisons/SYMPHONY.md), [harness engineering](tech/comparisons/HARNESS_ENGINEERING.md), [AgentOpt](tech/comparisons/AGENTOPT.md) and an [internal factory](tech/comparisons/INTERNAL_FACTORY.md) |
| [Project site](tech/SITE.md) | The static GitHub Pages site: what it holds, how to deploy and update it, sources, image prompts |

## Rules for these docs

- Plain, short English. Facts only. Nothing here describes a feature that is not in the repo or the roadmap.
- Anything the repo does not confirm is marked **TODO: UNCONFIRMED**.
- The [Roadmap](ROADMAP.md) wins if a document here disagrees with it. Fix the document.
- Update the directly related document in the same PR as a behaviour change.
- Project docs stay in this folder. Documents about how one part is built or operated go in `tech/`.

## Licence

TODO: UNCONFIRMED. No licence file is in the repo. Do not assume one.

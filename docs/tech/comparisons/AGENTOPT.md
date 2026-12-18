# AgentOpt and this harness

How Microsoft Research's AgentOpt series lines up with the parts of this harness. It is a reading aid, not a claim that
we follow the series, and nothing in it is adopted as a package. The series is six open-source research projects, each
making one part of an agent system something that can be learned or left to the model: the harness around the model,
its skills, the evaluator that judges it and the environments it trains in. We train no models, so the overlap is in two
ideas: a change to a skill, a prompt or a rubric should be accepted on held-out evidence, and a stronger model can be left
more decisions. Both are taken as roadmap items ([E4](../../ROADMAP.md#e4--evidence-for-skill-and-prompt-changes) and
[O5](../../ROADMAP.md#o5--scorer-calibration-from-disagreements)). For other outside practice, see
[Harness engineering](HARNESS_ENGINEERING.md) and [Symphony](SYMPHONY.md).

**Sources and limits.** Read on 15 December 2026. The figures below are the authors' own measurements. None was
reproduced here, and the papers are preprints unless a source says otherwise.

- **`microsoft.github.io` and `arxiv.org` could not be reached** from the cloud session that wrote this page (the hosts
  are outside its network allowlist). So no paper was read, and no deployed project page was read. Where a project page
  is named, the page was read from its source in the project's repository instead; whether the deployed copy matches has
  not been checked. Re-read the originals once those hosts are allowed.
- **The series page**, [AgentOpt](https://microsoft.github.io/SkillOpt/agentopt/), from `agentopt/index.html` in the
  [SkillOpt repository](https://github.com/microsoft/SkillOpt/tree/002710aaaaa7ba86391c615ea4d40b06b45c551a) (commit
  `002710a`, 14 December 2026). Its project cards are the source of the figures for Resource2Skill and EnvOpt, whose own
  READMEs give none.
- **SkillOpt:** the README and `docs/sleep/README.md` (SkillOpt-Sleep, a preview) at the same commit, and the Microsoft Research post
  [SkillOpt: agent skills as trainable parameters](https://www.microsoft.com/en-us/research/blog/skillopt-agent-skills-as-trainable-parameters/)
  (30 June 2026). The post was read through a fetch tool that returns a summary, not the page text, so only what a second
  query confirmed word for word is relied on: the names of the baselines, the validation gate and the rejected-edit
  buffer. Its other figures are not quoted.
- **SkillLens:** its README and project page, from `docs/index.html` in the
  [repository](https://github.com/microsoft/SkillLens/tree/471e833f4d507caf62f3ae00ac88ce335057bd49) (commit `471e833`).
- **Resource2Skill:** its [README](https://github.com/microsoft/Resource2Skill/tree/1d562f932f65a7fe7ecfc40f946ad97b4b4dc866)
  (commit `1d562f9`). The project page was not read.
- **EnvOpt:** its [README](https://github.com/microsoft/EnvOpt/tree/e9d3d0b3463cb5deaf0c367f36b2079c9195dc26) (commit
  `e9d3d0b`) and the series page. The paper was not read. An earlier reference to it gave arXiv 2611.07372. The series
  page and the repository both give 2611.41901, so check which is right before citing the paper.
- **EvalOpt:** the README, and its technical page `site/tech.html`, from the
  [repository](https://github.com/microsoft/EvalOpt/tree/ac8d3a01a4f5647304075e2bf349c92ad1189621) (commit `ac8d3a0`).
  That page summarises the paper and refers to its tables.
- **Freehand:** the [README](https://github.com/microsoft/FreeHand/tree/a5e3ebefb17393649549ff855551e4fd74bccadc) and
  `docs/security.md` (commit `a5e3ebe`, 13 December 2026), and `docs/benchmarks.md`. The paper (arXiv 2612.02442) was not
  read. The README says the project is alpha.
- **Vertex AI prompt optimiser:** the Google Cloud pages
  [prompt optimiser](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/prompts/prompt-optimizer) (the old
  `cloud.google.com` address redirects there) and
  [data-driven optimiser](https://docs.cloud.google.com/gemini/platform/models/prompts/data-driven-optimizer). Both were
  read through the same summarising fetch tool, with a second query for the wording of the model and region statements.
  Neither page shows a date.
- **Not read:** the baselines SkillOpt compares against, and anything in the repositories beyond the files above.
- **The "5 to 10%" claim.** A secondary summary says skills can reduce performance by 5 to 10%. No primary source I could
  read says that. SkillLens's own project page says skills help in 75% of extractor-and-target pairs and cause negative
  transfer in the other 25%. That is the figure used below.

A later revision of any source may change what is written here, so re-check this page when one moves. Anything about the
series that is not named here has not been checked.

## Mapping

Status: **Done** (built and tested), **Partly** (built in part, or with fakes), **Planned** (a roadmap item lists it
under "Done when"), **Different** (we chose another design on purpose), **Not planned**.

| Concept | In the series | In this harness | Status | Notes |
|---|---|---|---|---|
| **Harness** | | | | |
| A minimal harness | Freehand: a runtime description of about 200 words, one `bash` tool whose timeouts the model sets, and no preset workflow. It is alpha | The builder is GitHub Copilot ([`copilot_builder.py`](../../../app/harness/factory/adapters/copilot_builder.py)), told the goal, the acceptance criteria and a suggested plan ([Prompts](../PROMPTS.md)). The fallback, a Cloud Run sandbox builder, is a stub that raises `NotImplementedError` ([`sandbox_builder.py`](../../../app/harness/factory/adapters/sandbox_builder.py), [D1](../../ROADMAP.md#d1--builder-residency-check-copilot-first-keep-a-fallback-ready), D-10) | Different | We do not write the builder's prompt or tools. Freehand is a possible candidate for D1's fallback, and only inside a sandbox. It is not adopted: it is alpha, it has no sandbox or approval prompt, it is aimed at frontier models, and it would need a model endpoint in an allowed region. Whether it joins D1's test drive is Q34 |
| A meter for context, cost and time | After each turn the model sees its context size, tokens (with the cached share), cost and elapsed time | A feedback message says "Attempt n of N" and how many remain ([`workflow.py`](../../../app/harness/factory/workflow.py), H4). Thinking effort is config. [R5](../../ROADMAP.md#r5--operational-controls-kill-switch-allowlist-concurrency-time-and-budget-caps) plans time and premium-request caps. The Copilot builder reports 0 tokens | Partly | Only the attempt count is shown to the builder. The caps in R5 are enforced by the harness, not shown to the agent |
| The model manages its own context | Context is pruned by the model, not by a fixed threshold. Automatic compaction is optional and off by default | The harness's own agents make short structured calls with capped repository context ([`repo_context.py`](../../../app/harness/factory/repo_context.py), Q26). The builder's context is Copilot's | Different | Freehand's choice suits a long open-ended session. Ours are short and bounded, so there is little context to manage |
| No sandbox, no approval prompt | The user draws the boundary around the tool and every decision inside it is the model's. Its security note says to use a container or VM for code you do not trust | Permissions, egress, residency and merge rights are enforced in code, GitHub settings and IAM, never by a prompt ([AGENTS.md](../../../AGENTS.md), [Prompts](../PROMPTS.md)). The input guard scans untrusted text ([Input guard](../INPUT_GUARD.md)) | Different | This is the opposite trust posture. Any use of Freehand here would sit inside the sandbox and the checks above |
| Stronger models need less built in | The harness that decides least scored best with frontier models. With lower-tier models the first-party harnesses did better again, for example Claude Code with Claude Sonnet 5.5 on Terminal-Bench 4 (41.6% against 34.9%) | [H4](../../ROADMAP.md#h4--unhobble-prompts-and-agent-signals) gives agents the goal and the reasons instead of a script and lets them report a problem. The workflow, tiers, approvers and gate stay fixed | Partly | H4 changed prompt wording only, and its live before/after comparison has not run (E1 is blocked). Which decisions to leave to a stronger model is a question for held-out evidence (E4). The gate is not a candidate |
| **Skills** | | | | |
| Skills that an optimiser edits | SkillOpt: a separate optimiser model turns scored runs into bounded add, delete and replace edits to one skill file, with the target model frozen | Skills are written by people. [`skills.py`](../../../app/harness/control_plane/skills.py) loads only a skill that is named in routing and pinned in [`skills.lock.yaml`](../../../policy/skills.lock.yaml) | Not planned | E4 explicitly adds no automatic editing. A person proposes a change and the report is the evidence |
| A gate on every change | A candidate edit is kept only if it strictly improves a score on held-out validation tasks. The series page states the lesson as "accept a change only when held-out data or human judgments support it" | A skill or prompt change is tier 3, so AI governance and security approve it, and it needs a behaviour eval ([`skills.lock.yaml`](../../../policy/skills.lock.yaml) header, [D-02](../../ROADMAP.md#decisions)). Nothing compares the current and the candidate version | Planned | [E4](../../ROADMAP.md#e4--evidence-for-skill-and-prompt-changes). The dry-run golden tasks are scripted, so they prove the plumbing, not the wording. The holdout set is a written design with no runner and no reviewed isolation ([holdout README](../../../agent-template/evals/holdout/README.md), E3, Q18) |
| A record of rejected edits | A rejected-edit buffer feeds later optimiser calls, so the loop remembers why a change failed | None. A rejected change is a closed pull request | Planned | E4's report is written for every candidate, rejected ones included, and is kept with the pull request |
| Skills can hurt | SkillLens: skills help in 75% of extractor-and-target pairs and cause negative transfer in 25%. The same skill helps one target and hurts another. See "Sources and limits" for the 5 to 10% claim | The template's [garage-summary skill](../../../agent-template/agent/skills/garage-summary/SKILL.md) has a rubric eval ([`garage-skill.json`](../../../agent-template/evals/garage-skill.json)) that runs with the skill and never without it | Planned | E4 adds a run without the skill and a rerun when the model changes. The SkillLens result is for skills a model wrote and several target models. It is evidence that a skill must be measured, not that ours is harmful |
| Skills transfer between models and harnesses | SkillOpt's README says optimised skills transfer across model scales and between Codex and Claude Code | A skill is a plain `SKILL.md`, guidance only (`instructions` is the one capability the loader accepts), pinned by SHA-256 ([`skills.py`](../../../app/harness/control_plane/skills.py)). The template pins its own skill in [`prompts.py`](../../../agent-template/agent/prompts.py) | Partly | The loader and the pin are built and tested, but `skills.lock.yaml` is empty (Q7), so no harness skill is live. The transfer is the authors' result and was not tested here, which is why E4 reruns evals when the model changes |
| Skills made from documents | Resource2Skill turns tutorial videos, articles, code and reference artefacts into a skill wiki with executable assets that agents browse and compose. It reports +11.9 points over no skills in seven authoring domains (series page) | None. Q7 asks what the approved source and provenance for new skills are | Not planned | Its skills include executable assets. Ours are guidance text that cannot grant tools or egress. Turning runbooks into skills would be a behaviour-changing input needing provenance, and no roadmap item asks for it |
| A platform tool for prompts (the Curate rung) | Not part of the series. Vertex AI's prompt optimiser rewrites system instructions for a target model. The zero-shot optimiser is model-independent and works for "most Google models". The data-driven optimiser supports generally available Gemini models and custom models, and needs 5 to 100 labelled sample prompts and a metric | None | Not planned | D-08 prefers an existing tool to building one, so this is the option to check if automatic prompt rewriting is ever wanted. Neither page lists a region, and the data-driven page's examples are `us-central1` and `europe-central2`. Whether it runs in `australia-southeast1` or `australia-southeast2` is unknown (Q33). Its output would still be a tier 3 change |
| Offline learning from usage | SkillOpt-Sleep (preview) harvests past agent sessions, replays recurring tasks and stages validated skill changes behind a held-out gate for a person to adopt | None. The nearest is O3's plan to turn disagreements into draft golden tasks | Not planned | A note on O3 says a skill change proposed from production traces would arrive only as an issue opened by an automation, for a human to decide. Not planned yet |
| **Evaluators** | | | | |
| An evaluator is judged against people | EvalOpt: across 19 domains, agreement with held-out human preferences rose from 61.5% to 69.6%. That is 8.0 points above its seed evaluator and 5.5 above GEPA, the strongest baseline | Advisory scorers grade finished runs ([`scorers.py`](../../../app/harness/control_plane/scorers.py), [Scorers](../SCORERS.md), O4). D-19 says a scorer must agree with human outcomes before anyone relies on it. That check is not built (`TODO(ai_governance)`, Q30), and no agreement figure exists | Planned | [O5](../../ROADMAP.md#o5--scorer-calibration-from-disagreements). SkillLens found an LLM judge picked the better of two skills 46.4% of the time, worse than chance, which is the case for measuring a judge before relying on it |
| Ask people where the signals disagree | EvalOpt ranks candidate pairs by how many quality dimensions distinct signals disagree on, adds a random anchor (80 ranked and 20 random pairs at a 100-pair budget) and sends only those to people. It reports 324 decisive labels against 236 for random selection | None. O3 plans to capture human outcomes, and a low-scoring run can become a draft golden task | Planned | O5 queues the runs where a scorer and the human outcome disagree. That is a different disagreement: EvalOpt compares evaluator signals before any human label, and O5 compares a score with what the person decided. The random sample is kept for the same reason as the anchor |
| An evaluator that evolves | An agent revises the evaluator's prompts and scoring rules, searching on a train split, selecting on a validation split and testing once | Rubrics are written by people and are tier 3 files ([`evals/scorers/`](../../../evals/scorers), Q29) | Not planned | O5 would accept a person's rubric change only when held-out agreement improves. It would not write the rubric |
| **Training environments** | | | | |
| Environments built for a policy | EnvOpt maps what a policy gets wrong, builds environments that target it and trains with reinforcement learning. The series page reports +16.2 points on average for Qwen3-4B across three benchmarks | None | Not planned | We use models and do not train them. The README says it needs GPUs and the `codex` CLI |

## Deliberate differences

- **A person edits skills, prompts and rubrics.** Both SkillOpt and EvalOpt use a model to propose edits. Here a
  behaviour-changing input is a tier 3 change with named approvers (D-02), and E4 and O5 only supply evidence for the
  person who decides. An optimiser's edit would still be a pull request, and an optimiser must not be able to edit what
  grades it.
- **No automatic acceptance.** SkillOpt's gate accepts a change by itself when a held-out score rises. E4's report is
  attached to the pull request, and a person and the gate still decide. Its rule is looser: "no worse on held-out cases",
  where SkillOpt requires a strict improvement, because many changes are wording or safety fixes that should not move a
  score. What counts as "no worse" when model runs are noisy is `TODO(ai_governance)`, and none is invented.
- **The merge gate never calls an LLM.** E4 and O5 produce advisory evidence. A report is not an input to the gate, and
  a score stays advisory (D-19).
- **Freehand leaves the boundary to the user, and we do not.** Its security note says so itself. Here the boundary is
  code, GitHub settings and IAM, outside anything the model decides.
- **Skills are guidance, not executables.** Resource2Skill's skills carry runnable assets. A skill here has one
  capability, `instructions`, and cannot grant a tool, a permission or egress.
- **Held-out means hidden from the builder.** The holdout README keeps the cases where the coding agent cannot read or
  choose them, and says a reviewed isolation design is still needed. E4 uses the holdout set only once E3 provides it, and
  its report holds scores and case IDs, never the prompts or answers.

## Not taken from the series

- **Any package.** No SkillOpt, SkillLens, EvalOpt, Resource2Skill, EnvOpt or Freehand dependency. A new dependency adds
  approvers (S3), and none is needed to do E4 or O5.
- **Freehand as the builder.** Only a candidate for D1's fallback inside a sandbox, and only if Q34 says so.
- **EnvOpt and any model training.** Not planned.
- **Automatic skill, prompt and rubric editing.** See the differences above. The baselines SkillOpt compares against,
  GEPA, TextGrad, Trace2Skill and EvoSkill, are named and not evaluated here. EvalOpt also names Meta-Harness as a
  baseline.
- **SkillOpt-Sleep and skills from documents.** Not planned. A note on [O3](../../ROADMAP.md#o3--shadow-the-gate-at-the-next-phase-capture-human-decisions-set-promotion-criteria)
  says how such a change would have to arrive.
- **Vertex AI's prompt optimiser.** Not planned, and its region is unknown (Q33).

Two ideas are taken as roadmap items: evidence for skill and prompt changes
([E4](../../ROADMAP.md#e4--evidence-for-skill-and-prompt-changes)) and scorer calibration from disagreements
([O5](../../ROADMAP.md#o5--scorer-calibration-from-disagreements)). Their lessons are written into
[Prompts](../PROMPTS.md), [Scorers](../SCORERS.md) and the [skills guide](../../../skills/README.md). Both items are `todo`.

## Related

[Harness engineering](HARNESS_ENGINEERING.md) · [Symphony](SYMPHONY.md) · [Open Factory Spec](OPEN_FACTORY_SPEC.md) · [Prompts and agent signals](../PROMPTS.md) · [Scorers](../SCORERS.md) · [Roadmap D1](../../ROADMAP.md#d1--builder-residency-check-copilot-first-keep-a-fallback-ready) · [Roadmap H4](../../ROADMAP.md#h4--unhobble-prompts-and-agent-signals) · [Roadmap E4](../../ROADMAP.md#e4--evidence-for-skill-and-prompt-changes) · [Roadmap O5](../../ROADMAP.md#o5--scorer-calibration-from-disagreements)

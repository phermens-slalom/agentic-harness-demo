Skills come from the project's pinned skills repository, not from a vendored third-party repo.

    export HARNESS_SKILLS_DIR=/path/to/skills-repository-checkout   # pin to a commit

List the skill names to load per role in `policy/routing.yaml` (`skills.planner`,
`skills.reviewer`); `app/harness/control_plane/skills.py` loads `$HARNESS_SKILLS_DIR/<name>/SKILL.md` only if the skill is pinned in
`policy/skills.lock.yaml` (full commit and SHA-256 of the file); an unpinned skill is refused.
Review upstream diffs before bumping the pin: these files change agent behaviour.

A skill can make an agent worse as well as better, so a skill's eval includes a run without it. The comparison step is
planned as roadmap item [E4](../docs/ROADMAP.md#e4--evidence-for-skill-and-prompt-changes) and is not built, so until
it is, the author of a skill change attaches the with-and-without result to the pull request. Re-run the eval when the
model changes.

Skills stay plain `SKILL.md` files, guidance only, because a plain text file moves between models and harnesses (the
SkillOpt authors report that optimised skills transfer; we have not tested it). See the
[AgentOpt comparison](../docs/tech/comparisons/AGENTOPT.md) and [Prompts](../docs/tech/PROMPTS.md#changing-a-prompt-or-a-skill).

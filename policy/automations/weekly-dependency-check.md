---
name: weekly-dependency-check
title: Weekly dependency check
---
Review this repository's dependencies for versions that are out of date or have published security advisories.

Done when:

- Each change is a normal pull request that goes through the usual checks and approvals. Dependency manifests are
  a higher-risk change, so a person approves them.
- Any dependency you decide not to update has a one-line reason in the pull request.

This issue was opened by the `weekly-dependency-check` automation. It has no extra permissions: the plan and the
pull request are reviewed in the same way as for an issue a person raised.

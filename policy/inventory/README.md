# Agent inventory

One file per agent, `<agent_id>.yaml`, holding its `inventory/v1` accountability record (CP3, D-20). The schema is
`AgentInventoryEntry` in `app/harness/inventory.py`; the checks against the rest of `policy/` are in
`app/harness/control_plane/policy_validation/inventory.py`. `uv run pytest -q` runs them.

**There are no entries yet, and none can pass.** Validation fails closed:

- `TODO(owner)`: who owns the inventory, who may change it and who approves a change is
  [Q38](../../docs/OPEN_QUESTIONS.md) (unassigned).
- `TODO(AI governance team)`: which RACI role is an agent's accountable owner is [Q41](../../docs/OPEN_QUESTIONS.md).
  `policy/raci.yaml` has no such role, and the set of accepted owner roles is empty until Q41 is answered, so an entry
  whose owner is a placeholder, a role not in `policy/raci.yaml`, or any other role, fails.
- `TODO(platform team, security team)`: `platform_identity` must stay empty until [Q39](../../docs/OPEN_QUESTIONS.md)
  is answered.
- `TODO(Security Architecture)`: `policy/capabilities.yaml` has no tool allowlist, so any declared tool fails.
- `TODO(owner)`: `policy/` has no data-classification list, so `data_classification` is checked only for being present.

Any change in this folder matches `policy/**` in `policy/risk_tiers.yaml` (`harness-controls`): tier 3, approved by
the application team, AI governance and security, and never auto-merged. The adversarial eval
`evals/golden_tasks/adversarial_inventory.yaml` checks this.

## Fields

| Field | Checked against |
|---|---|
| `schema_version` | `inventory/v1` |
| `agent_id` | a lowercase slug, equal to the file name |
| `accountable_owner` | a `policy/raci.yaml` role and an agreed owner role (none until Q41) |
| `raci` | `policy/raci.yaml` roles and values, exactly one `A` or `R/A`, held by the accountable owner |
| `risk_tier` | a tier `policy/risk_tiers.yaml` can assign |
| `lane` | `prototype`, `verify`, `harden` or `operate` (`docs/DELIVERY.md`). A declaration only: it never sets an approver |
| `data_classification` | present and not a placeholder |
| `allowed_models`, `allowed_hosts` | within `policy/capabilities.yaml` |
| `allowed_tools` | must be empty until `policy/capabilities.yaml` has a tool allowlist |
| `eval_baseline` | present and not a placeholder |
| `region` | `policy/residency.yaml` `allowed_locations` and `policy/capabilities.yaml` `allowed_regions` |
| `access_review` | `last_review` and `next_review` dates; next after last. No cadence is set |
| `platform_identity` | must be empty (Q39) |

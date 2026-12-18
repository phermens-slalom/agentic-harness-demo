"""Validate `policy/inventory/<agent_id>.yaml` against its schema and the rest of `policy/` (CP3).

Cross-file checks in the style of the other policy checks (G7): the owner and RACI roles exist in `policy/raci.yaml`,
the tier is a known tier, the region is allowed by `policy/residency.yaml` and `policy/capabilities.yaml`, and the
models, hosts and tools are within `policy/capabilities.yaml`.

Validation fails closed. An entry fails when its owner is a `TODO(...)` placeholder, is not a RACI role, or is not one
of `ACCOUNTABLE_OWNER_ROLES`. That set is empty until Q41 says which RACI role is an agent's accountable owner, so
today no inventory entry can pass. This module does not pick a role.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from harness.inventory import AgentInventoryEntry

from .schemas import RACI_VALUES

INVENTORY_DIRNAME = "inventory"

# TODO(AI governance team): Q41, which RACI role is each agent's accountable owner. Empty on purpose: until Q41 is
# answered every inventory entry fails validation. Do not add a role here, or to policy/raci.yaml, without that answer.
ACCOUNTABLE_OWNER_ROLES: frozenset[str] = frozenset()

_PLACEHOLDER = re.compile(r"TODO\s*\(", re.IGNORECASE)


def _is_placeholder(value: str) -> bool:
    return not value.strip() or bool(_PLACEHOLDER.search(value))


def known_tiers(risk_tiers: dict[str, Any]) -> set[int]:
    """The tiers `policy/risk_tiers.yaml` can assign: its default tier and every rule's tier."""
    return {risk_tiers["default_tier"], *(rule["tier"] for rule in risk_tiers["rules"])}


def load_inventory_entry(path: Path) -> AgentInventoryEntry:
    """Load one entry and check its shape only. Raises ValueError naming the file."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"{path}: expected a YAML mapping")
    if data.get("platform_identity") is not None:
        raise ValueError(
            f"{path}: platform_identity must stay empty until Q39 is answered (agent identity and registration)"
        )
    try:
        entry = AgentInventoryEntry.model_validate(data)
    except ValidationError as exc:
        raise ValueError(f"{path}: invalid inventory entry: {exc}") from exc
    if entry.agent_id != path.stem:
        raise ValueError(f"{path}: agent_id {entry.agent_id!r} must match the file name {path.stem!r}")
    return entry


def check_inventory_entry(
    entry: AgentInventoryEntry,
    files: dict[str, dict[str, Any]],
    *,
    accountable_roles: Iterable[str] = ACCOUNTABLE_OWNER_ROLES,
    where: str = "",
) -> None:
    """Check one entry against the other policy files. Raises ValueError on the first problem."""
    where = where or f"inventory {entry.agent_id}"
    roles = set(files["raci.yaml"]["roles"])
    accepted = frozenset(accountable_roles)
    owner = entry.accountable_owner

    if _is_placeholder(owner):
        raise ValueError(
            f"{where}: accountable_owner is a placeholder ({owner!r}); an agent needs an accountable owner. "
            "Who owns the inventory is Q38 and which RACI role is the owner is Q41"
        )
    if owner not in roles:
        raise ValueError(f"{where}: policy references unknown RACI role(s): {owner}")
    if owner not in accepted:
        raise ValueError(
            f"{where}: accountable_owner {owner!r} is not an agreed accountable-owner role. "
            "Which RACI role holds that responsibility is Q41 and is not answered"
        )

    unknown = sorted(set(entry.raci) - roles)
    if unknown:
        raise ValueError(f"{where}: policy references unknown RACI role(s): {', '.join(unknown)}")
    invalid = sorted({v for v in entry.raci.values() if v not in RACI_VALUES})
    if invalid:
        raise ValueError(f"{where}: invalid RACI value(s) {invalid}")
    accountable = sorted(role for role, value in entry.raci.items() if value in ("A", "R/A"))
    if len(accountable) != 1:
        raise ValueError(f"{where}: raci needs exactly one A, has {len(accountable)}")
    if accountable[0] != owner:
        raise ValueError(
            f"{where}: raci accountable role {accountable[0]!r} is not the accountable_owner {owner!r}"
        )

    tiers = known_tiers(files["risk_tiers.yaml"])
    if entry.risk_tier not in tiers:
        raise ValueError(
            f"{where}: risk_tier {entry.risk_tier} is not a tier in risk_tiers.yaml {sorted(tiers)}"
        )

    if _is_placeholder(entry.data_classification):
        raise ValueError(f"{where}: data_classification is a placeholder")
    if _is_placeholder(entry.eval_baseline):
        raise ValueError(f"{where}: eval_baseline is a placeholder")

    if entry.region not in files["residency.yaml"]["allowed_locations"]:
        raise ValueError(f"{where}: region {entry.region!r} is not in residency.yaml allowed_locations")
    if entry.region not in files["capabilities.yaml"]["allowed_regions"]:
        raise ValueError(f"{where}: region {entry.region!r} is not in capabilities.yaml allowed_regions")

    caps = files["capabilities.yaml"]
    for field, allowed in (
        ("allowed_models", caps["allowed_models"]),
        ("allowed_hosts", caps["allowed_hosts"]),
    ):
        outside = sorted(set(getattr(entry, field)) - set(allowed))
        if outside:
            raise ValueError(f"{where}: {field} not in capabilities.yaml {field}: {', '.join(outside)}")
    # TODO(Security Architecture): policy/capabilities.yaml has no tool allowlist, so no declared tool can be shown
    # to be within it. Fail closed until one exists.
    if entry.allowed_tools:
        raise ValueError(
            f"{where}: allowed_tools not in capabilities.yaml (it has no tool allowlist): "
            + ", ".join(sorted(entry.allowed_tools))
        )

    review = entry.access_review
    if review.next_review <= review.last_review:
        raise ValueError(f"{where}: access_review next_review must be after last_review")


def validate_inventory(
    policy_dir: Path,
    files: dict[str, dict[str, Any]],
    *,
    accountable_roles: Iterable[str] = ACCOUNTABLE_OWNER_ROLES,
) -> dict[str, AgentInventoryEntry]:
    """Validate every `policy/inventory/*.yaml` entry. An empty or missing directory is valid (no entries)."""
    entries: dict[str, AgentInventoryEntry] = {}
    # Materialise once: an iterator would be used up by the first entry and fail every later one.
    accepted = frozenset(accountable_roles)
    inventory_dir = policy_dir / INVENTORY_DIRNAME
    if not inventory_dir.is_dir():
        return entries
    for path in sorted(inventory_dir.iterdir()):
        if path.suffix == ".yml":
            raise ValueError(f"{path}: inventory entries use the .yaml extension")
        if path.suffix != ".yaml":
            continue
        entry = load_inventory_entry(path)
        check_inventory_entry(entry, files, accountable_roles=accepted, where=str(path))
        entries[entry.agent_id] = entry
    return entries

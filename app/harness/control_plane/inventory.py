"""The control plane's answers to `InventoryPort` (CP3): the loader over `policy/inventory/`, and an in-memory fake.

Both are read-only. `LocalInventory` validates every entry when it is built and raises on the first invalid one: it
fails closed and never skips a bad entry. Until Q41 is answered no entry passes (see
`policy_validation.inventory.ACCOUNTABLE_OWNER_ROLES`), so over this repository's `policy/` it holds no agents.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

from ..inventory import AgentInventoryEntry
from .policy import POLICY_DIR
from .policy_validation import ACCOUNTABLE_OWNER_ROLES, SCHEMAS, load_policy_file, validate_inventory

# The policy files the inventory's cross-file checks read.
INVENTORY_REFERENCES = ("raci.yaml", "risk_tiers.yaml", "residency.yaml", "capabilities.yaml")


def _copy(entry: AgentInventoryEntry | None) -> AgentInventoryEntry | None:
    """A deep copy, so changing a returned list or mapping never changes what the next read returns."""
    return entry.model_copy(deep=True) if entry is not None else None


class LocalInventory:
    """Implements `harness.ports.InventoryPort` over a policy directory's `inventory/` folder."""

    def __init__(
        self, directory: Path = POLICY_DIR, *, accountable_roles: Iterable[str] = ACCOUNTABLE_OWNER_ROLES
    ) -> None:
        files = {name: load_policy_file(directory / name, SCHEMAS[name]) for name in INVENTORY_REFERENCES}
        self._entries = validate_inventory(directory, files, accountable_roles=accountable_roles)

    def get(self, agent_id: str) -> AgentInventoryEntry | None:
        return _copy(self._entries.get(agent_id))

    def list_ids(self) -> list[str]:
        return sorted(self._entries)


class InMemoryInventory:
    """A fake `InventoryPort` for tests and for the stage gates and reconciler (CP4, CP5) before they read files.

    It does not validate: build it from entries a test has already checked. It deep-copies the entries it is given and
    the ones it returns, so a caller cannot change what a later read returns.
    """

    def __init__(
        self, entries: Mapping[str, AgentInventoryEntry] | Iterable[AgentInventoryEntry] = ()
    ) -> None:
        items = entries.values() if isinstance(entries, Mapping) else entries
        self._entries = {entry.agent_id: entry.model_copy(deep=True) for entry in items}

    def get(self, agent_id: str) -> AgentInventoryEntry | None:
        return _copy(self._entries.get(agent_id))

    def list_ids(self) -> list[str]:
        return sorted(self._entries)

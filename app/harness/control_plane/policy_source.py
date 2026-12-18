"""The control plane's answer to `PolicyPort`: the policy directory in the working tree."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..models import PolicySource
from .policy import POLICY_DIR
from .policy_validation import SCHEMAS, load_policy_file


class LocalPolicy:
    """Implements `harness.ports.PolicyPort` over a policy directory. Read-only."""

    def __init__(self, directory: Path = POLICY_DIR) -> None:
        self._directory = directory

    def source(self) -> PolicySource:
        return PolicySource(directory=str(self._directory))

    def document(self, name: str) -> dict[str, Any]:
        if name not in SCHEMAS:
            raise KeyError(f"unknown policy file {name!r}; known: {', '.join(sorted(SCHEMAS))}")
        return load_policy_file(self._directory / name, SCHEMAS[name])

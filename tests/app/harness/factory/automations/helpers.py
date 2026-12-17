import asyncio
import dataclasses
import shutil
import tempfile
from pathlib import Path

import yaml
from harness.factory import automations

from tests.helpers import ROOT

WORKFLOW = ROOT / ".github" / "workflows" / "automations.yml"


CHECKS = {k: True for k in ("lint", "tests", "evals_no_regression", "secret_scan", "coverage", "quality")}


def run(coro):
    return asyncio.run(coro)


class PolicyCopy:
    """A throwaway copy of policy/ that a test can edit."""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        shutil.copytree(ROOT / "policy", self.root / "policy")
        shutil.copytree(ROOT / "agent-template", self.root / "agent-template")
        self.dir = self.root / "policy"

    def registry(self) -> dict:
        return yaml.safe_load((self.dir / "automations.yaml").read_text())

    def write_registry(self, data: dict) -> None:
        (self.dir / "automations.yaml").write_text(yaml.safe_dump(data, sort_keys=False))

    def edit_first(self, **changes) -> None:
        data = self.registry()
        data["automations"][0].update(changes)
        self.write_registry(data)

    def cleanup(self):
        self._tmp.cleanup()


def enabled(reg: automations.Registry, name: str) -> automations.AutomationDef:
    found = reg.get(name)
    assert found is not None
    return dataclasses.replace(found, enabled=True)

"""Loads the demo agent's modules by path. They sit in `deployment/demo_agent/` and use flat imports,
because Agent Runtime unpacks them at the container root, so they cannot be imported as a package."""

from __future__ import annotations

import importlib.util
import sys
from functools import cache
from types import ModuleType

from tests.helpers import ROOT

DEMO_AGENT = ROOT / "deployment" / "demo_agent"


@cache
def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"demo_agent_{name}", DEMO_AGENT / f"{name}.py")
    assert spec is not None and spec.loader is not None
    if name in ("tools", "server"):
        load("processing")  # tools.py imports it by its flat name, as in the container
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look the module up here
    if name == "processing":
        sys.modules["processing"] = module  # tools.py imports it by its flat name, as in the container
    spec.loader.exec_module(module)
    return module

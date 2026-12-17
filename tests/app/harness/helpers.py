"""Shared import-boundary checks (D-20). The rules are written once in docs/ARCHITECTURE.md ("Boundaries").

A static check reads source with `ast`, so it sees absolute, relative, lazy (inside a function) and
`importlib.import_module("...")` imports. A runtime check imports a module in a fresh interpreter and reads
`sys.modules`, so it sees what a chain of imports loads. Each returns messages that name the file and the import
and say how to fix it. An empty list means no violation; the callers also assert they scanned something.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import textwrap
from collections.abc import Iterable
from pathlib import Path

from tests.helpers import ROOT

SRC = ROOT / "app"

# Model SDKs and clients that call a model. A deterministic node never imports one. `google` as a whole is
# banned in nodes: every Google client the harness uses (ADK, GenAI, Model Armor) sits behind a port in an adapter.
MODEL_SDKS = (
    "google",
    "vertexai",
    "anthropic",
    "openai",
    "litellm",
    "langchain",
    "langgraph",
    "llama_index",
    "crewai",
    "autogen",
    "ollama",
    "mistralai",
    "cohere",
    "transformers",
)


def module_name(path: Path, src_root: Path) -> str:
    parts = list(path.relative_to(src_root).with_suffix("").parts)
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _loader_names(tree: ast.AST) -> set[str]:
    """Names a call can load a module by: `import_module`, `__import__`, and any alias of them."""
    names = {"import_module", "__import__"}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "importlib":
            names |= {a.asname for a in node.names if a.name in names and a.asname}
    return names


def _resolve(target: str, package: list[str]) -> str:
    """A relative dynamic import such as `"...factory.workflow"` is resolved against the file's package."""
    dots = len(target) - len(target.lstrip("."))
    if not dots:
        return target
    base = package[: len(package) - (dots - 1)]
    return ".".join([*base, target.lstrip(".")]).rstrip(".")


def _package_arg(call: ast.Call) -> list[str] | None:
    """The package a relative `import_module` target is anchored to, when it is a string constant."""
    arg = (
        call.args[1]
        if len(call.args) > 1
        else next((k.value for k in call.keywords if k.arg == "package"), None)
    )
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
        return arg.value.split(".")
    return None  # `__package__` and the like: the file's own package


def imports_of(path: Path, src_root: Path) -> list[tuple[int, str]]:
    """Every (line, dotted target) the file imports. For `from a import b` both `a` and `a.b` are targets, since
    `b` may be a module. Relative imports are resolved against the file's own package."""
    name = module_name(path, src_root)
    package = name.split(".") if path.name == "__init__.py" else name.split(".")[:-1]
    found: list[tuple[int, str]] = []
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    loaders = _loader_names(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(node.lineno, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - (node.level - 1)] if node.level else []
            target = ".".join([*base, *([node.module] if node.module else [])])
            found.append((node.lineno, target))
            found += [(node.lineno, f"{target}.{a.name}") for a in node.names if a.name != "*"]
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            func = node.func
            called = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            value = node.args[0].value
            if called in loaders and isinstance(value, str):
                found.append((node.lineno, _resolve(value, _package_arg(node) or package)))
    return found


def _hits(target: str, prefix: str) -> bool:
    return target == prefix or target.startswith(prefix + ".")


def plane_rule(pkg: str) -> list[tuple[str, str]]:
    return [
        (
            f"{pkg}.factory",
            (
                "The control plane never imports the reference implementation (D-20). Depend on a port in "
                f"`{pkg}/ports.py`, take it as a parameter, and build the adapter where the workflow is wired "
                f"(`{pkg}/factory/workflow.py`)."
            ),
        )
    ]


def node_rule(pkg: str) -> list[tuple[str, str]]:
    sdk = (
        "a model SDK. A node never calls a model: put the call in an adapter under "
        f"`{pkg}/factory/adapters/` behind a port in `{pkg}/ports.py`."
    )
    adapter = (
        f"A node depends on a port in `{pkg}/ports.py`, not an adapter: take the dependency as a parameter "
        "typed by the port and build the adapter where the workflow is wired."
    )
    return [(f"{pkg}.factory", adapter), *((s, sdk) for s in MODEL_SDKS)]


def contract_rule(pkg: str) -> list[tuple[str, str]]:
    return [
        (
            f"{pkg}.{plane}",
            (
                "The contract (`models.py`, `ports.py`) sits under both planes and imports neither. "
                f"Move the shared type into `{pkg}/models.py` or `{pkg}/ports.py`."
            ),
        )
        for plane in ("control_plane", "factory")
    ]


def violations(files: Iterable[Path], src_root: Path, rules: list[tuple[str, str]]) -> list[str]:
    """One message per offending line, naming the most specific import on it."""
    out = []
    for path in sorted(files):
        worst: dict[int, tuple[str, str]] = {}
        for line, target in imports_of(path, src_root):
            for prefix, advice in rules:
                if _hits(target, prefix) and len(target) >= len(worst.get(line, ("", ""))[0]):
                    worst[line] = (target, advice)
                    break
        rel = path.relative_to(src_root).as_posix()
        out += [f"{rel}:{n} imports `{t}`. {a}" for n, (t, a) in worst.items()]
    return sorted(out)


def python_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*.py") if "__pycache__" not in p.parts)


def fresh_import_offenders(
    modules: Iterable[str], prefixes: Iterable[str], pythonpath: Path = SRC
) -> dict[str, list[str]]:
    """Import `modules` in a fresh interpreter. Returns {prefix: [loaded module, ...]} for every prefix found."""
    code = textwrap.dedent(
        """
        import importlib, json, sys
        for m in json.loads(sys.argv[1]):
            importlib.import_module(m)
        prefixes = json.loads(sys.argv[2])
        loaded = sorted(m for m in sys.modules if any(m == p or m.startswith(p + ".") for p in prefixes))
        print(json.dumps(loaded))
        """
    )
    proc = subprocess.run(
        [sys.executable, "-c", code, json.dumps(list(modules)), json.dumps(list(prefixes))],
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(pythonpath)},
    )
    if proc.returncode != 0:
        raise AssertionError(f"could not import {list(modules)} in a fresh interpreter:\n{proc.stderr}")
    loaded = json.loads(proc.stdout.strip().splitlines()[-1])
    prefixes = list(prefixes)
    return {p: [m for m in loaded if _hits(m, p)] for p in prefixes if any(_hits(m, p) for m in loaded)}


def chain_messages(modules: str | list[str], offenders: dict[str, list[str]]) -> list[str]:
    module = modules if isinstance(modules, str) else ", ".join(modules)  # a valid `import a, b` to replay
    return [
        f"Importing `{module}` loaded `{name}` (banned: `{prefix}`). Something it imports, directly or through a "
        f"chain, reaches it. Find the chain with `python -X importtime -c 'import {module}'`, then replace that "
        "import with a port in `harness/ports.py` and build the real object where the workflow is wired."
        for prefix, names in offenders.items()
        for name in names[:3]
    ]


FIXTURES = {
    "__init__.py": "",
    "control_plane/__init__.py": "",
    "control_plane/bad_plane.py": "from ..factory.workflow import Flow\n",
    "control_plane/helper.py": "from fx.factory.adapters import bad\n",
    "control_plane/nodes/__init__.py": "",
    "control_plane/nodes/good.py": "from fx.models import Thing\n",
    "control_plane/nodes/bad_absolute.py": "from fx.factory.adapters import fakes\n",
    "control_plane/nodes/bad_relative.py": "from ...factory import workflow\n",
    "control_plane/nodes/bad_sdk.py": "from google import genai\n",
    "control_plane/nodes/bad_dynamic.py": 'import importlib\nimportlib.import_module("google.adk")\n',
    "control_plane/nodes/bad_lazy.py": "def f():\n    import anthropic\n    return anthropic\n",
    "control_plane/nodes/bad_lazy_relative.py": (
        'def f():\n    import importlib\n    return importlib.import_module("...factory.workflow", __package__)\n'
    ),
    "control_plane/nodes/bad_package_arg.py": (
        'import importlib\nimportlib.import_module(".workflow", package="fx.factory")\n'
    ),
    "control_plane/nodes/bad_alias.py": 'from importlib import import_module as load\nload("google.adk")\n',
    "control_plane/nodes/merge_gate.py": "from ..helper import bad\n",
    "factory/__init__.py": "",
    "factory/workflow.py": "Flow = 1\n",
    "factory/adapters/__init__.py": "",
    "factory/adapters/bad.py": "LOADED = True\n",
    "factory/adapters/fakes.py": "",
    "models.py": "from fx.control_plane import helper\n",
}


def write_fixture(root: Path) -> Path:
    """A throwaway package `fx` whose files break the rules, so a check that scans nothing cannot pass."""
    for rel, text in FIXTURES.items():
        target = root / "fx" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return root / "fx"

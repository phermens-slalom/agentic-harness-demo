"""Keeps `tests/` shaped like the repository, so every test file sits next to a source file you can find.

The rules (also in AGENTS.md):

- A test for `app/harness/control_plane/nodes/tamper_check.py` is `tests/app/harness/control_plane/nodes/test_tamper_check.py`.
- A module with many tests gets a folder named after it, `tests/app/harness/control_plane/scorers/`, holding themed files.
- `docs/`, `site/` and `agent-template/` hold no importable modules, so their test files only need to sit under the
  matching folder (`tests/agent_template/`: Python names cannot have a hyphen, and pytest skips `.github`).
- Every test folder is a package (`__init__.py`). Shared helpers are `helpers.py`. No test file is over 350 lines.
"""

import unittest

from tests.helpers import ROOT

TESTS = ROOT / "tests"
FREE_TREES = {"docs": "docs", "site": "site", "agent_template": "agent-template"}
SUPPORT_FILES = {"__init__.py", "helpers.py", "conftest.py"}
MAX_LINES = 350


def _python_files():
    return sorted(
        p for p in TESTS.rglob("*.py") if "__pycache__" not in p.parts and "fixtures" not in p.parts
    )


def _has_source(parts: tuple[str, ...]) -> bool:
    """True when `tests/<parts>` has a source file or folder to mirror."""
    *folders, name = parts
    source = ROOT.joinpath(*folders)
    module = name.removeprefix("test_").removesuffix(".py")
    if (source / f"{module}.py").is_file() or (source / module).is_dir():
        return True  # tests/a/b/test_c.py mirrors a/b/c.py (or the package a/b/c/)
    return (
        bool(folders) and ROOT.joinpath(*folders[:-1], f"{folders[-1]}.py").is_file()
    )  # tests/a/b/c/test_*.py


class TestLayoutTests(unittest.TestCase):
    def test_every_test_file_mirrors_a_source_file(self) -> None:
        orphans = []
        for path in _python_files():
            rel = path.relative_to(TESTS).parts
            if path.name in SUPPORT_FILES or rel == ("test_layout.py",):
                continue
            if rel[0] in FREE_TREES:
                if not (ROOT / FREE_TREES[rel[0]]).is_dir():
                    orphans.append(path)
            elif not path.name.startswith("test_") or not _has_source(rel):
                orphans.append(path)
        self.assertEqual(
            orphans,
            [],
            "test files with no matching source file. Fix: move or rename each so it mirrors a source file "
            "(tests/a/b/test_c.py mirrors a/b/c.py, or a test folder named after a module), or add the source "
            "file. Do not loosen this test; the rules are in the docstring of tests/test_layout.py",
        )

    def test_test_folders_are_packages_and_files_are_not_huge(self) -> None:
        folders = {p.parent for p in _python_files()}
        self.assertEqual(
            [f for f in sorted(folders) if not (f / "__init__.py").is_file()],
            [],
            "test folders with no __init__.py. Fix: add an empty __init__.py to each folder listed",
        )
        too_long = [p for p in _python_files() if len(p.read_text(encoding="utf-8").splitlines()) > MAX_LINES]
        self.assertEqual(
            too_long,
            [],
            f"over {MAX_LINES} lines. Fix: split each into a folder named after the module, holding themed "
            "test files, with shared code in helpers.py",
        )

    def test_shared_names_are_the_only_non_test_files(self) -> None:
        other = [p for p in _python_files() if not p.name.startswith("test_") and p.name not in SUPPORT_FILES]
        self.assertEqual(
            other,
            [],
            "files that are not test_*.py, helpers.py, conftest.py or __init__.py. Fix: rename shared test code to helpers.py, or "
            "give the tests a test_ name",
        )

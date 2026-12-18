"""No gate node imports an adapter or a model SDK, directly or by a chain of imports (D-20, H6)."""

import tempfile
import unittest
from pathlib import Path

from tests.app.harness.helpers import (
    SRC,
    chain_messages,
    fresh_import_offenders,
    node_rule,
    python_files,
    violations,
    write_fixture,
)

NODES = SRC / "harness" / "control_plane" / "nodes"
BANNED = [prefix for prefix, _ in node_rule("harness")]  # one list for the static and the runtime check


class NodesStayDeterministic(unittest.TestCase):
    def test_no_node_imports_an_adapter_or_a_model_sdk(self):
        files = python_files(NODES)
        self.assertIn("merge_gate.py", {f.name for f in files}, "scanned nothing: was nodes/ moved?")
        self.assertGreaterEqual(len(files), 5)
        self.assertEqual(violations(files, SRC, node_rule("harness")), [])

    def test_importing_the_merge_gate_in_a_fresh_interpreter_loads_no_adapter_or_sdk(self):
        nodes = sorted(f.stem for f in python_files(NODES) if f.name != "__init__.py")
        self.assertIn("merge_gate", nodes)
        modules = [f"harness.control_plane.nodes.{n}" for n in nodes]
        offenders = fresh_import_offenders(modules, BANNED)
        self.assertEqual(chain_messages(modules, offenders), [])


class FixturesProveTheChecksCanFail(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.fx = write_fixture(self.root)
        self.found = {
            m.split(":")[0]: m
            for m in violations(python_files(self.fx / "control_plane" / "nodes"), self.root, node_rule("fx"))
        }

    def test_each_way_of_importing_an_adapter_or_sdk_is_caught(self):
        self.assertEqual(
            set(self.found),
            {
                "fx/control_plane/nodes/bad_absolute.py",
                "fx/control_plane/nodes/bad_relative.py",
                "fx/control_plane/nodes/bad_sdk.py",
                "fx/control_plane/nodes/bad_dynamic.py",
                "fx/control_plane/nodes/bad_lazy.py",
                "fx/control_plane/nodes/bad_lazy_relative.py",
                "fx/control_plane/nodes/bad_alias.py",
                "fx/control_plane/nodes/bad_package_arg.py",
            },
        )

    def test_messages_say_which_rule_and_how_to_fix_it(self):
        adapter = self.found["fx/control_plane/nodes/bad_absolute.py"]
        self.assertIn("imports `fx.factory.adapters.fakes`", adapter)
        self.assertIn("A node depends on a port in `fx/ports.py`, not an adapter", adapter)
        for name, target in (
            ("bad_sdk", "google.genai"),
            ("bad_dynamic", "google.adk"),
            ("bad_lazy", "anthropic"),
            ("bad_alias", "google.adk"),
        ):
            msg = self.found[f"fx/control_plane/nodes/{name}.py"]
            self.assertIn(f"imports `{target}`", msg)
            self.assertIn("a model SDK. A node never calls a model", msg)
        relative = self.found["fx/control_plane/nodes/bad_lazy_relative.py"]
        self.assertIn(
            "imports `fx.factory.workflow`", relative
        )  # the relative call is resolved, not recorded as-is
        self.assertNotIn("good.py", " ".join(self.found))

    def test_a_chain_of_imports_that_reaches_an_adapter_is_caught_at_runtime(self):
        # merge_gate.py itself looks clean to the static scan; it reaches an adapter through helper.py.
        merge_gate = self.fx / "control_plane" / "nodes" / "merge_gate.py"
        self.assertEqual(violations([merge_gate], self.root, node_rule("fx")), [])
        offenders = fresh_import_offenders(
            ["fx.control_plane.nodes.merge_gate"], ["fx.factory"], pythonpath=self.root
        )
        (message, *_) = chain_messages("fx.control_plane.nodes.merge_gate", offenders)
        self.assertIn("loaded `fx.factory`", message)
        self.assertIn("python -X importtime", message)
        self.assertIn("fx.factory.adapters.bad", offenders["fx.factory"])

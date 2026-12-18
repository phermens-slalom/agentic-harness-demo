"""The control plane never imports the reference implementation (D-20). Rules: docs/ARCHITECTURE.md, Boundaries."""

import pkgutil
import tempfile
import unittest
from pathlib import Path

from harness import control_plane

from tests.app.harness.helpers import (
    SRC,
    chain_messages,
    fresh_import_offenders,
    plane_rule,
    python_files,
    violations,
    write_fixture,
)

PLANE = SRC / "harness" / "control_plane"


class ControlPlaneImports(unittest.TestCase):
    def test_no_control_plane_module_imports_the_reference_implementation(self):
        files = python_files(PLANE)
        self.assertIn("merge_gate.py", {f.name for f in files}, "scanned nothing: was control_plane/ moved?")
        self.assertGreater(len(files), 15)
        self.assertEqual(violations(files, SRC, plane_rule("harness")), [])

    def test_importing_every_control_plane_module_loads_nothing_from_the_reference_implementation(self):
        names = [m.name for m in pkgutil.walk_packages(control_plane.__path__, "harness.control_plane.")]
        self.assertIn("harness.control_plane.nodes.merge_gate", names)
        offenders = fresh_import_offenders(names, ["harness.factory"])
        self.assertEqual(chain_messages(names, offenders), [])


class FixturesProveTheChecksCanFail(unittest.TestCase):
    """Each rule is run on files that break it. A check that scanned nothing would find nothing and fail here."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.fx = write_fixture(self.root)

    def test_absolute_relative_and_two_level_relative_imports_are_all_caught(self):
        found = violations(python_files(self.fx / "control_plane"), self.root, plane_rule("fx"))
        flagged = {m.split(":")[0] for m in found}
        self.assertEqual(
            flagged,
            {
                "fx/control_plane/bad_plane.py",
                "fx/control_plane/helper.py",
                "fx/control_plane/nodes/bad_absolute.py",
                "fx/control_plane/nodes/bad_relative.py",
                "fx/control_plane/nodes/bad_lazy_relative.py",
                "fx/control_plane/nodes/bad_package_arg.py",
            },
        )
        by_file = {m.split(":")[0]: m for m in found}
        self.assertIn("`fx.factory.workflow.Flow`", by_file["fx/control_plane/bad_plane.py"])
        self.assertIn("`fx.factory.adapters.fakes`", by_file["fx/control_plane/nodes/bad_absolute.py"])
        self.assertIn("`fx.factory.workflow`", by_file["fx/control_plane/nodes/bad_relative.py"])

    def test_the_message_names_the_file_the_import_and_the_fix(self):
        (msg,) = [
            m
            for m in violations(python_files(self.fx / "control_plane"), self.root, plane_rule("fx"))
            if "bad_plane" in m
        ][:1]
        self.assertTrue(msg.startswith("fx/control_plane/bad_plane.py:1 imports "))
        self.assertIn("never imports the reference implementation", msg)
        self.assertIn("port in `fx/ports.py`", msg)

    def test_a_clean_module_passes(self):
        self.assertEqual(
            violations([self.fx / "control_plane/nodes/good.py"], self.root, plane_rule("fx")), []
        )

    def test_the_fresh_interpreter_check_names_a_module_loaded_through_a_chain(self):
        offenders = fresh_import_offenders(["fx.control_plane.helper"], ["fx.factory"], pythonpath=self.root)
        self.assertEqual(
            offenders, {"fx.factory": ["fx.factory", "fx.factory.adapters", "fx.factory.adapters.bad"]}
        )
        (first, *_) = chain_messages("fx.control_plane.helper", offenders)
        self.assertIn("`fx.factory.adapters.bad`" if "adapters.bad" in first else "`fx.factory`", first)
        self.assertIn("python -X importtime", first)

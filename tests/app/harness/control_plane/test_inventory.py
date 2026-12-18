"""CP3: the `InventoryPort` answers are read-only, and the lane never reaches the gate (D-16 stays DP8)."""

import ast
import shutil
import tempfile
import unittest
from pathlib import Path

from harness.control_plane.inventory import InMemoryInventory, LocalInventory
from harness.control_plane.policy_validation import load_inventory_entry
from harness.ports import InventoryPort

from tests.helpers import ROOT

SHAPE = ROOT / "tests" / "fixtures" / "inventory_shape" / "example-agent.yaml"
SRC = ROOT / "app" / "harness"


def _port(p: InventoryPort) -> InventoryPort:
    return p


class InventoryPortTests(unittest.TestCase):
    def test_local_inventory_over_the_repository_policy_is_empty(self):
        inventory = _port(LocalInventory())
        self.assertEqual(inventory.list_ids(), [])
        self.assertIsNone(inventory.get("anything"))

    def test_local_inventory_fails_closed_on_an_entry_while_q41_is_open(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = Path(temp) / "policy"
            shutil.copytree(ROOT / "policy", policy)
            (policy / "inventory").mkdir(exist_ok=True)
            shutil.copy(SHAPE, policy / "inventory" / "example-agent.yaml")
            with self.assertRaisesRegex(ValueError, "Q41"):
                LocalInventory(policy)

    def test_local_inventory_reads_entries_when_roles_are_injected(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = Path(temp) / "policy"
            shutil.copytree(ROOT / "policy", policy)
            (policy / "inventory").mkdir(exist_ok=True)
            shutil.copy(SHAPE, policy / "inventory" / "example-agent.yaml")
            inventory = LocalInventory(policy, accountable_roles={"app_team"})
            self.assertEqual(inventory.list_ids(), ["example-agent"])
            entry = inventory.get("example-agent")
            assert entry is not None
            self.assertEqual(entry.lane, "prototype")
            self.assertIsNone(entry.platform_identity)

    def test_fake_returns_entries_and_has_no_write_method(self):
        entry = load_inventory_entry(SHAPE)
        fake = _port(InMemoryInventory([entry]))
        self.assertEqual(fake.list_ids(), ["example-agent"])
        self.assertEqual(fake.get("example-agent"), entry)
        self.assertIsNone(fake.get("missing"))
        for name in ("put", "add", "set", "write", "delete", "update"):
            self.assertFalse(hasattr(fake, name))

    def test_changing_a_returned_entry_does_not_change_the_next_read(self):
        original = load_inventory_entry(SHAPE)
        fake = InMemoryInventory([original])
        got = fake.get("example-agent")
        assert got is not None
        got.allowed_hosts.append("evil.example.invalid")
        got.raci["security"] = "A"
        again = fake.get("example-agent")
        self.assertEqual(again, original)
        original.allowed_hosts.append("evil.example.invalid")
        self.assertEqual(fake.get("example-agent"), load_inventory_entry(SHAPE))

    def test_local_inventory_returns_copies(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = Path(temp) / "policy"
            shutil.copytree(ROOT / "policy", policy)
            (policy / "inventory").mkdir(exist_ok=True)
            shutil.copy(SHAPE, policy / "inventory" / "example-agent.yaml")
            inventory = LocalInventory(policy, accountable_roles={"app_team"})
            got = inventory.get("example-agent")
            assert got is not None
            got.allowed_hosts.append("evil.example.invalid")
            again = inventory.get("example-agent")
            assert again is not None
            self.assertEqual(again.allowed_hosts, ["example.com"])

    def test_entries_are_immutable(self):
        entry = load_inventory_entry(SHAPE)
        with self.assertRaises(Exception):  # noqa: B017 (pydantic ValidationError on a frozen model)
            entry.lane = "operate"  # ty: ignore[invalid-assignment]


class LaneNeverSetsAnApproverTests(unittest.TestCase):
    def test_the_gate_and_decision_modules_do_not_import_the_inventory(self):
        files = [
            SRC / "control_plane" / "decisions.py",
            *sorted((SRC / "control_plane" / "nodes").glob("*.py")),
            SRC / "control_plane" / "policy.py",
        ]
        self.assertTrue(files)
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or "", *(a.name for a in node.names)]
                for name in names:
                    self.assertNotIn(
                        "inventory", name, f"{path.name} must not read the inventory or its lane"
                    )

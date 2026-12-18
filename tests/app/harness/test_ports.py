"""The contract (`models.py`, `ports.py`, `evidence.py`, `inventory.py`) imports neither plane, so both can depend on it (D-20)."""

import tempfile
import unittest
from pathlib import Path

from tests.app.harness.helpers import SRC, contract_rule, violations, write_fixture


class ContractImports(unittest.TestCase):
    def test_models_and_ports_import_neither_plane(self):
        files = [SRC / "harness" / n for n in ("models.py", "ports.py", "evidence.py", "inventory.py")]
        self.assertTrue(all(f.is_file() for f in files), "scanned nothing: were a contract module moved?")
        self.assertEqual(violations(files, SRC, contract_rule("harness")), [])

    def test_a_contract_module_that_imports_a_plane_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fx = write_fixture(root)
            (found,) = violations([fx / "models.py"], root, contract_rule("fx"))
        self.assertIn("fx/models.py:1 imports `fx.control_plane", found)
        self.assertIn("Move the shared type into `fx/models.py` or `fx/ports.py`", found)

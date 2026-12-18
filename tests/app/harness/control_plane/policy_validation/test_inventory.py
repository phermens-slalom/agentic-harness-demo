"""CP3: the inventory schema and its cross-file checks fail closed. No real inventory entry exists yet (Q38, Q41)."""

import shutil
import tempfile
import unittest
from pathlib import Path

import yaml
from harness.control_plane.policy_validation import (
    ACCOUNTABLE_OWNER_ROLES,
    SCHEMAS,
    load_inventory_entry,
    load_policy_file,
    validate_inventory,
    validate_policy_directory,
)

from tests.helpers import ROOT

BAD = ROOT / "tests" / "fixtures" / "inventory_bad"
SHAPE = ROOT / "tests" / "fixtures" / "inventory_shape" / "example-agent.yaml"
REFERENCES = ("raci.yaml", "risk_tiers.yaml", "residency.yaml", "capabilities.yaml")
# Injected only so a fixture reaches the check it is about. The real set is empty until Q41 is answered.
ASSUMED_OWNER_ROLES = {"app_team"}

EXPECTED = {
    "placeholder-owner": "placeholder",
    "owner-not-a-raci-role": "unknown RACI role",
    "unknown-key": "Extra inputs are not permitted",
    "unknown-tier": "risk_tier 9",
    "region-outside-residency": "residency.yaml allowed_locations",
    "model-not-allowlisted": "allowed_models not in capabilities.yaml",
    "host-not-allowlisted": "allowed_hosts not in capabilities.yaml",
    "tool-declared": "no tool allowlist",
    "platform-identity-set": "Q39",
    "two-accountable": "exactly one A",
    "accountable-not-owner": "is not the accountable_owner",
    "review-dates-reversed": "next_review must be after last_review",
    "missing-classification": "data_classification",
    "filename-mismatch": "must match the file name",
}


def _files() -> dict:
    policy = ROOT / "policy"
    return {n: load_policy_file(policy / n, SCHEMAS[n]) for n in REFERENCES}


def _policy_copy(temp: str) -> Path:
    root = Path(temp)
    shutil.copytree(ROOT / "policy", root / "policy")
    shutil.copytree(ROOT / "agent-template", root / "agent-template")
    return root / "policy"


class InventoryValidationTests(unittest.TestCase):
    def test_repository_has_no_inventory_entry_and_validates(self):
        entries = [p for p in (ROOT / "policy" / "inventory").glob("*.y*ml")]
        self.assertEqual(entries, [], "CP3 lands no real entry until Q38 and Q41 are answered")
        validate_policy_directory()

    def test_accepted_owner_roles_are_empty_until_q41_is_answered(self):
        self.assertEqual(ACCOUNTABLE_OWNER_ROLES, frozenset())

    def test_every_bad_fixture_is_covered_and_fails(self):
        self.assertEqual({p.stem for p in BAD.glob("*.yaml")}, set(EXPECTED))
        for name, pattern in EXPECTED.items():
            with self.subTest(fixture=name), self.assertRaisesRegex(ValueError, pattern):
                path = BAD / f"{name}.yaml"
                entry = load_inventory_entry(path)
                from harness.control_plane.policy_validation import check_inventory_entry

                check_inventory_entry(entry, _files(), accountable_roles=ASSUMED_OWNER_ROLES, where=str(path))

    def test_shape_valid_entry_fails_closed_with_the_real_owner_role_set(self):
        entry = load_inventory_entry(SHAPE)
        from harness.control_plane.policy_validation import check_inventory_entry

        with self.assertRaisesRegex(ValueError, "Q41"):
            check_inventory_entry(entry, _files())

    def test_shape_valid_entry_passes_only_with_an_injected_owner_role(self):
        from harness.control_plane.policy_validation import check_inventory_entry

        check_inventory_entry(load_inventory_entry(SHAPE), _files(), accountable_roles=ASSUMED_OWNER_ROLES)

    def test_a_file_in_the_policy_inventory_folder_fails_validation_today(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = _policy_copy(temp)
            (policy / "inventory").mkdir(exist_ok=True)
            shutil.copy(SHAPE, policy / "inventory" / "example-agent.yaml")
            with self.assertRaisesRegex(ValueError, "Q41"):
                validate_policy_directory(policy)

    def test_a_placeholder_owner_in_the_policy_folder_fails_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = _policy_copy(temp)
            (policy / "inventory").mkdir(exist_ok=True)
            shutil.copy(BAD / "placeholder-owner.yaml", policy / "inventory" / "placeholder-owner.yaml")
            with self.assertRaisesRegex(ValueError, "placeholder"):
                validate_policy_directory(policy)

    def test_validation_does_not_add_a_role_to_raci(self):
        raci = yaml.safe_load((ROOT / "policy" / "raci.yaml").read_text(encoding="utf-8"))
        self.assertEqual(
            raci["roles"],
            ["app_team", "ai_governance", "platform_team", "security", "product_owner", "architecture"],
        )

    def test_yml_extension_is_rejected_so_an_entry_cannot_hide_from_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = _policy_copy(temp)
            (policy / "inventory").mkdir(exist_ok=True)
            shutil.copy(SHAPE, policy / "inventory" / "example-agent.yml")
            with self.assertRaisesRegex(ValueError, r"\.yaml extension"):
                validate_policy_directory(policy)

    def test_an_iterator_of_roles_is_used_for_every_entry(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = _policy_copy(temp)
            (policy / "inventory").mkdir(exist_ok=True)
            for name in ("example-agent", "second-agent"):
                text = SHAPE.read_text().replace("example-agent", name)
                (policy / "inventory" / f"{name}.yaml").write_text(text)
            entries = validate_inventory(policy, _files(), accountable_roles=iter(["app_team"]))
            self.assertEqual(sorted(entries), ["example-agent", "second-agent"])

    def test_validate_inventory_returns_entries_when_roles_are_injected(self):
        with tempfile.TemporaryDirectory() as temp:
            policy = _policy_copy(temp)
            (policy / "inventory").mkdir(exist_ok=True)
            shutil.copy(SHAPE, policy / "inventory" / "example-agent.yaml")
            entries = validate_inventory(policy, _files(), accountable_roles=ASSUMED_OWNER_ROLES)
            self.assertEqual(list(entries), ["example-agent"])

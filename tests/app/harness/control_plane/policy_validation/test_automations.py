import re
import shutil
import unittest

from harness.control_plane.policy import RiskPolicy
from harness.control_plane.policy_validation import validate_policy_directory
from harness.factory import automations

from tests.app.harness.factory.automations.helpers import PolicyCopy


class DefinitionTests(unittest.TestCase):
    def setUp(self):
        self.p = PolicyCopy()
        self.addCleanup(self.p.cleanup)

    def rejects(self, pattern: str) -> None:
        with self.assertRaisesRegex(ValueError, pattern):
            automations.load(self.p.dir)

    def test_shipped_definitions_are_valid_and_both_examples_are_disabled(self):
        validate_policy_directory()
        reg = automations.load()
        self.assertEqual({a.name for a in reg.automations}, {"weekly-dependency-check", "alert-bug-fix"})
        self.assertFalse(any(a.enabled for a in reg.automations))
        by = {a.name: a for a in reg.automations}
        self.assertEqual(by["weekly-dependency-check"].route_label, "agent:deps")
        self.assertEqual(by["alert-bug-fix"].route_label, "agent:bugfix")

    def test_unknown_route_label_is_rejected(self):
        self.p.edit_first(route_label="agent:nonsense")
        with self.assertRaisesRegex(ValueError, "not in routing.yaml"):
            automations.load(self.p.dir)

    def test_route_label_cannot_be_a_provenance_label(self):
        self.p.edit_first(route_label="automation:x")
        self.rejects("agent:\\* route label")

    def test_two_triggers_or_none_are_rejected(self):
        self.p.edit_first(trigger={"schedule": "17 21 * * 0", "alert": "src"})
        self.rejects("exactly one of schedule or alert")
        self.p.edit_first(trigger={})
        self.rejects("exactly one of schedule or alert")

    def test_overrides_in_the_registry_are_rejected_as_unknown_keys(self):
        for key, value in {
            "model": "x",
            "skills": ["a"],
            "budgets": {},
            "phase": 4,
            "tier": 1,
            "approvers": [],
        }.items():
            with self.subTest(key=key):
                self.p.edit_first(**{key: value})
                self.rejects("Extra inputs|extra_forbidden")
                self.p.edit_first(**{key: None})  # reset below
                data = self.p.registry()
                del data["automations"][0][key]
                self.p.write_registry(data)

    def test_overrides_in_a_template_are_rejected_and_named(self):
        path = self.p.dir / "automations" / "weekly-dependency-check.md"
        original = path.read_text()
        for key in ("model", "skills", "budgets", "phase", "tier", "approvers", "labels"):
            with self.subTest(key=key):
                path.write_text(original.replace("title:", f"{key}: x\ntitle:", 1))
                self.rejects(f"cannot set '{key}'")

    def test_unknown_template_key_is_rejected(self):
        path = self.p.dir / "automations" / "weekly-dependency-check.md"
        path.write_text(path.read_text().replace("title:", "extra: 1\ntitle:", 1))
        self.rejects("invalid automation template")

    def test_duplicate_names_are_rejected(self):
        data = self.p.registry()
        data["automations"].append(dict(data["automations"][0]))
        self.p.write_registry(data)
        self.rejects("duplicate automation name")

    def test_a_template_not_in_the_registry_is_rejected(self):
        shutil.copy(self.p.dir / "automations" / "alert-bug-fix.md", self.p.dir / "automations" / "sneaky.md")
        self.rejects("not in automations.yaml")

    def test_missing_template_and_wrong_frontmatter_name_are_rejected(self):
        path = self.p.dir / "automations" / "weekly-dependency-check.md"
        text = path.read_text()
        path.unlink()
        self.rejects("missing template")
        path.write_text(text.replace("name: weekly-dependency-check", "name: other"))
        self.rejects("must equal the file name")

    def test_placeholders_must_be_allowlisted(self):
        path = self.p.dir / "automations" / "alert-bug-fix.md"
        path.write_text(path.read_text() + "\n{{ alert.stacktrace }}\n")
        self.rejects("not in this automation's alert_fields")
        path.write_text(path.read_text().replace("{{ alert.stacktrace }}", "{{ secrets.token }}"))
        self.rejects("unknown placeholder")

    def test_schedule_automations_cannot_use_placeholders_or_alert_fields(self):
        path = self.p.dir / "automations" / "weekly-dependency-check.md"
        path.write_text(path.read_text() + "\n{{ alert.summary }}\n")
        self.rejects("alert_fields")
        path.write_text(path.read_text().replace("{{ alert.summary }}", ""))
        self.p.edit_first(alert_fields=["summary"])
        self.rejects("alert_fields is only for alert triggers")

    def test_alert_triggers_must_list_their_fields(self):
        data = self.p.registry()
        data["automations"][1]["alert_fields"] = []
        self.p.write_registry(data)
        self.rejects("must list the alert_fields")

    def test_bad_crons_are_rejected(self):
        for cron in (
            "17 21 * *",  # four fields
            "17 21 * * 0 *",  # six fields
            "61 21 * * 0",  # out of range
            "17 25 * * 0",
            "17 21 * * MON",  # names
            "* 21 * * 0",  # minute must be one number
            "*/5 * * * *",
            "0,30 21 * * 0",
            "17 21 * * 7",
            "17  21 * * 0",
        ):
            with self.subTest(cron=cron):
                self.p.edit_first(trigger={"schedule": cron})
                self.rejects("schedule|trigger")

    def test_good_crons_are_accepted(self):
        for cron in ("0 0 * * *", "17 21 * * 0", "5 */6 * * 1-5", "30 8 1,15 * *", "0 0 1 1 *"):
            with self.subTest(cron=cron):
                self.p.edit_first(trigger={"schedule": cron})
                automations.load(self.p.dir)

    def test_repos_must_be_exact_names(self):
        for repos in (["example-org/*"], ["example-org"], ["a/b", "a/b"], []):
            with self.subTest(repos=repos):
                self.p.edit_first(repos=repos)
                with self.assertRaises(ValueError):
                    automations.load(self.p.dir)

    def test_bad_names_are_rejected(self):
        for name in ("Upper", "has space", "x" * 41, "-lead", "a:b"):
            with self.subTest(name=name):
                self.p.edit_first(name=name)
                with self.assertRaises(ValueError):
                    automations.load(self.p.dir)

    def test_max_open_issues_must_be_positive(self):
        self.p.edit_first(max_open_issues=0)
        with self.assertRaises(ValueError):
            automations.load(self.p.dir)

    def test_max_open_issues_defaults_to_one(self):
        data = self.p.registry()
        del data["automations"][0]["max_open_issues"]
        self.p.write_registry(data)
        self.assertEqual(automations.load(self.p.dir).automations[0].max_open_issues, 1)

    def test_alert_surface_is_required_in_the_input_guard_policy(self):
        guard = self.p.dir / "input_guard.yaml"
        guard.write_text(re.sub(r"  alert: tool_output\n", "", guard.read_text()))
        with self.assertRaisesRegex(ValueError, "alert"):
            validate_policy_directory(self.p.dir)

    def test_the_definitions_and_the_workflow_are_tier_3(self):
        policy = RiskPolicy.load()
        for path in (
            "policy/automations.yaml",
            "policy/automations/weekly-dependency-check.md",
            "policy/automations/alert-bug-fix.md",
            ".github/workflows/automations.yml",
        ):
            self.assertEqual(policy.tier_for_file(path), 3, path)

import unittest

from harness.control_plane.residency import ResidencyError
from harness.factory.adapters.composite_scanner import CompositeScanner, default_scanner
from harness.factory.adapters.fakes import FakeScanner
from harness.models import AdapterError, ScanVerdict


class CompositeTests(unittest.TestCase):
    def verdict(self, *scanners):
        return CompositeScanner(list(scanners)).scan("some text", "message")

    def test_it_needs_at_least_one_scanner(self):
        with self.assertRaises(ValueError):
            CompositeScanner([])

    def test_clean_when_every_scanner_is_clean(self):
        v = self.verdict(("a", FakeScanner()), ("b", FakeScanner()))
        self.assertTrue(v.clean)

    def test_blocked_when_either_blocks_and_all_rules_are_kept(self):
        a = FakeScanner(trigger=("some",))
        b = FakeScanner(trigger=("nothing here",))
        c = FakeScanner(trigger=("text",))
        v = self.verdict(("a", a), ("b", b), ("c", c))
        self.assertTrue(v.blocked)
        self.assertEqual(v.rule_ids, ["FAKE-1"])  # duplicates collapse
        self.assertEqual(
            (len(a.seen), len(b.seen), len(c.seen)), (1, 1, 1)
        )  # nothing is skipped after a block

    def test_a_scanner_that_raises_blocks_and_is_incomplete(self):
        v = self.verdict(("good", FakeScanner()), ("armor", FakeScanner(raises=True)))
        self.assertEqual((v.blocked, v.complete, v.clean), (True, False, False))
        self.assertEqual(v.rule_ids, ["ERR-armor-RuntimeError"])

    def test_an_incomplete_scan_makes_the_whole_scan_incomplete(self):
        v = self.verdict(("good", FakeScanner()), ("partial", FakeScanner(incomplete=True)))
        self.assertEqual((v.blocked, v.complete), (False, False))

    def test_a_blocking_scanner_wins_over_a_failing_one(self):
        v = self.verdict(("a", FakeScanner(trigger=("some",))), ("b", FakeScanner(raises=True)))
        self.assertTrue(v.blocked and not v.complete)
        self.assertEqual(sorted(v.rule_ids), ["ERR-b-RuntimeError", "FAKE-1"])

    def test_error_text_never_enters_the_verdict(self):
        class Leaky:
            def scan(self, text, channel):
                raise RuntimeError(f"failed on: {text}")

        v = CompositeScanner([("leaky", Leaky())]).scan("secret-token-123", "message")
        self.assertNotIn("secret-token", repr(v))

    def test_verdict_type(self):
        self.assertIsInstance(self.verdict(("a", FakeScanner())), ScanVerdict)


class DefaultScannerTests(unittest.TestCase):
    def test_outside_local_a_template_is_required(self):
        for env in ({}, {"HARNESS_ENV": "prod"}):
            with self.assertRaisesRegex(AdapterError, "Model Armor is required"):
                default_scanner(env)

    def test_locally_sunglasses_alone_is_fine(self):
        self.assertEqual(type(default_scanner({"HARNESS_ENV": "local"})).__name__, "SunglassesScanner")

    def test_a_policy_flag_can_relax_the_requirement(self):
        self.assertEqual(
            type(default_scanner({}, require_model_armor_outside_local=False)).__name__, "SunglassesScanner"
        )

    def test_a_template_in_a_bad_location_is_refused_at_start_up(self):
        env = {"HARNESS_MODEL_ARMOR_PROMPT_TEMPLATE": "projects/p/locations/us-central1/templates/t"}
        with self.assertRaises(ResidencyError):
            default_scanner(env)

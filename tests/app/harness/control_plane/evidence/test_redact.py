import json
import tempfile
import unittest
from pathlib import Path

from harness.control_plane.evidence.gate import GateRecorder
from harness.control_plane.evidence.jsonl import JsonlLedger
from harness.control_plane.evidence.redact import (
    MASK,
    find_leaks,
    redact_identifier,
    redact_text,
    redact_value,
)
from harness.evidence import MAX_TEXT
from harness.models import AuditWriteError, Decision, GateResult, Issue

from tests.app.harness.control_plane.evidence.helpers import BUILD, REVIEW, record

# Built from pieces at run time, so no whole token sits in the source for a secret scanner to find.
_DASHES = "-" * 5
SECRETS = [
    "ghp_" + "Ab3dEf" * 6,
    "github_pat_" + "A1b2C3d4E5" * 3,
    "AKIA" + "ABCDEFGH12345678",
    "AIza" + "Sy" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p",
    "sk-" + "proj1234567890abcdefghij",
    "Bearer " + "abcdef0123456789" + "ABCDEF",
    "pass" + "word = hunter2hunter2",
    ".".join(["ey" + "JhbGciOiJIUzI1NiJ9", "ey" + "JzdWIiOiIxMjM0NTY3ODkw", "c2lnbmF0dXJlYWJjZGVm"]),
    f"{_DASHES}BEGIN RSA PRIVATE KEY{_DASHES}\nMIIEow\n{_DASHES}END RSA PRIVATE KEY{_DASHES}",
]
ISSUE_BODY = (
    "When a customer in Melbourne adds three items the quote total rounds down instead of up, "
    "and the finance team has asked us to treat account 4471-2290 as urgent."
)
TOOL_PAYLOAD = (
    '{"command": "curl -H x-internal-route: ledger-sync https://internal.example/orders/88231/export"}'
)


class RedactText(unittest.TestCase):
    def test_every_secret_shape_is_masked(self):
        for s in SECRETS:
            out = redact_text(f"found {s} in the log")
            self.assertIn(MASK, out)
            self.assertNotIn(s.split()[-1][:12], out, s)

    def test_text_is_capped_and_says_so(self):
        out = redact_text("word " * 1000)
        self.assertLessEqual(len(out), MAX_TEXT)
        self.assertRegex(out, r"\[5000 chars, cut\]$")

    def test_text_copied_from_withheld_content_is_masked(self):
        out = redact_text(f"The reviewer said: {ISSUE_BODY} Looks fine.", withhold=[ISSUE_BODY])
        self.assertNotIn("Melbourne", out)
        self.assertNotIn("4471-2290", out)
        self.assertIn("Looks fine", out)

    def test_ordinary_paths_and_hashes_survive_in_a_finished_record(self):
        r = record(inputs={"path": "app/harness/control_plane/evidence/redact.py", "policy_hash": "a" * 64},
                   policy_sha="b" * 40)  # fmt: skip
        self.assertEqual(find_leaks(r), [])


class NoSecretIssueBodyOrToolPayloadReachesARecord(unittest.TestCase):
    """The CP2 requirement: feed in a secret-looking string, an issue body and a tool payload; none may be stored."""

    def test_through_the_gate_recorder_and_a_real_file(self):
        secret = SECRETS[0]
        issue = Issue("example-org/quotes", 42, "Quote rounding", ISSUE_BODY, ["agent:bugfix"])
        build = BUILD.__class__(
            7, [f"svc/{secret}.py"], 30, True, checks=dict(BUILD.checks), diff="+ " + TOOL_PAYLOAD,
            comments=[ISSUE_BODY],
        )  # fmt: skip
        gate = GateResult(
            Decision.HUMAN_APPROVAL, 2, f"approvals needed. {ISSUE_BODY} token={secret}", ["app_team"]
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.jsonl"
            GateRecorder(JsonlLedger(path), "agent-1").record(issue, build, REVIEW, gate)
            stored = path.read_text()
        for needle in (secret, "Melbourne", "4471-2290", "ledger-sync", "orders/88231", "hunter2"):
            self.assertNotIn(needle, stored)
        self.assertNotIn(ISSUE_BODY[:30], stored)
        self.assertEqual(json.loads(stored)["decision"]["outcome"], "human_approval")

    def test_sensitive_keys_are_withheld_whatever_the_value(self):
        out = redact_value({"issue_body": ISSUE_BODY, "tool_output": TOOL_PAYLOAD, "tier": 2, "ok": "yes"})
        flat = json.dumps(out)
        self.assertNotIn("Melbourne", flat)
        self.assertNotIn("ledger-sync", flat)
        self.assertEqual((out["tier"], out["ok"]), (2, "yes"))

    def test_a_record_built_by_hand_with_a_leak_is_refused_by_the_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = JsonlLedger(Path(tmp) / "l.jsonl")
            for bad in (
                record(inputs={"note": f"key {SECRETS[0]}"}),
                record(inputs={"issue_body": ISSUE_BODY}),
                record(decision={"tool_output": TOOL_PAYLOAD}),
            ):
                with self.assertRaises(AuditWriteError):
                    ledger.write(bad)
            self.assertEqual(ledger.read_all(), [])

    def test_the_leak_message_never_repeats_the_value(self):
        (msg,) = find_leaks(record(inputs={"note": SECRETS[0]}))
        self.assertNotIn(SECRETS[0], msg)


class ReviewFollowUps(unittest.TestCase):
    def test_a_short_issue_body_quoted_in_free_text_is_masked(self):
        out = redact_text("The issue says Pay $42 and nothing else.", withhold=["Pay $42"])
        self.assertNotIn("Pay $42", out)

    def test_a_secret_used_as_a_key_is_refused_and_the_message_does_not_repeat_it(self):
        bad = record(inputs={SECRETS[0]: 1})
        (msg,) = find_leaks(bad)
        self.assertNotIn(SECRETS[0], msg)
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(AuditWriteError) as ctx:
            JsonlLedger(Path(tmp) / "l.jsonl").write(bad)
        self.assertNotIn(SECRETS[0], str(ctx.exception))
        self.assertEqual(redact_value({SECRETS[0]: "v"}), {MASK: "v"})

    def test_a_secret_key_in_a_value_that_fails_validation_is_not_echoed(self):
        from pydantic import ValidationError

        with self.assertRaises(ValidationError) as ctx:
            record(inputs={SECRETS[0]: "x" * 501})
        self.assertNotIn(SECRETS[0], str(ctx.exception))

    def test_the_redactors_own_placeholder_is_accepted_but_unmasked_content_is_not(self):
        safe = record(inputs=redact_value({"issue_body": ISSUE_BODY, "tier": 2}))
        self.assertEqual(find_leaks(safe), [])
        self.assertTrue(find_leaks(record(inputs={"issue_body": ISSUE_BODY})))
        self.assertTrue(find_leaks(record(inputs={"issue_body": "[withheld: nothing to see here]"})))

    def test_long_file_and_check_names_with_digits_survive_as_identifiers(self):
        path = "svc/migrations/0042_add_customer_quote_rounding_mode_column.py"
        self.assertEqual(redact_identifier(path), path)
        self.assertIn(MASK, redact_identifier("svc/" + SECRETS[0] + ".py"))
        self.assertIn(MASK, redact_text(path))  # prose keeps the stronger masking


class SecondReviewFollowUps(unittest.TestCase):
    def test_a_withheld_title_cannot_hide_a_secret_from_the_patterns(self):
        secret = "tok" + "en=" + "Zx9" * 8
        out = redact_text(f"note {secret}", withhold=["token title"], cap=500)
        self.assertNotIn("Zx9", out)
        out = redact_text(f"note {secret}", withhold=["token"], cap=500)  # too short to count, and still safe
        self.assertNotIn("Zx9", out)

    def test_an_account_number_from_a_longer_withheld_body_is_masked_alone(self):
        out = redact_text("account 4471-2290 is wrong", withhold=[ISSUE_BODY])
        self.assertNotIn("4471-2290", out)
        self.assertIn("is wrong", out)

    def test_only_a_numeric_size_placeholder_is_trusted_under_a_sensitive_key(self):
        for fake in (f"[withheld: {SECRETS[0]}]", "[withheld: abc]", "[withheld: 5 chars] extra"):
            self.assertTrue(find_leaks(record(inputs={"issue_body": fake})), fake)
        self.assertEqual(find_leaks(record(inputs={"issue_body": "[withheld: 40 chars]"})), [])

    def test_a_secret_key_never_appears_in_a_path_even_when_its_value_also_leaks(self):
        nested = record(inputs={SECRETS[0]: {SECRETS[1]: SECRETS[2], "issue_body": ISSUE_BODY}})
        text = " ".join(find_leaks(nested))
        for s in SECRETS[:3]:
            self.assertNotIn(s, text)

    def test_a_validation_error_does_not_print_the_failing_input(self):
        from pydantic import ValidationError

        with self.assertRaises(ValidationError) as ctx:
            record(agent_id=SECRETS[0] * 20)  # over the length limit: pydantic would normally quote it
        self.assertNotIn(SECRETS[0], str(ctx.exception))


class ThirdReviewFollowUps(unittest.TestCase):
    def test_a_token_next_to_filename_underscores_is_found(self):
        path = "svc/cache_" + SECRETS[0] + "_v2.py"
        self.assertIn(MASK, redact_identifier(path))
        self.assertTrue(find_leaks(record(inputs={"changed_paths": [path]})))
        self.assertIn(MASK, redact_text(f"saw {path} in the diff"))

    def test_credential_aliases_are_sensitive_keys_in_any_spelling(self):
        for key in (
            "api_key",
            "api-key",
            "API_KEY",
            "client_secret",
            "access_token",
            "private_key",
            "cookie",
        ):
            self.assertEqual(redact_value({key: "hunter2"}), {key: "[withheld: 7 chars]"}, key)
            self.assertTrue(find_leaks(record(inputs={key: "hunter2"})), key)

    def test_an_identifier_copied_from_the_issue_is_masked_but_ordinary_ones_are_not(self):
        copied = "quote_total_rounds_down_for_melbourne_accounts"
        body = f"Please look at {copied} soon, it is urgent."
        self.assertIn(MASK, redact_identifier(copied, withhold=[body]))
        self.assertEqual(redact_identifier("evals_no_regression", withhold=[body]), "evals_no_regression")


class FourthReviewFollowUps(unittest.TestCase):
    def test_quoted_credential_assignments_are_masked_and_refused(self):
        for text in (
            '{"password": "demo-value"}',
            "{'api_key': 'demo-value'}",
            '{"client_secret": "a value with spaces"}',
            'accessToken: "demo-value"',
            "token='two words here'",
        ):
            out = redact_text(text)
            self.assertNotIn("demo-value", out, text)
            self.assertNotIn("with spaces", out, text)
            self.assertNotIn("two words", out, text)
            self.assertTrue(find_leaks(record(inputs={"note": text})), text)

    def test_camel_case_and_other_spellings_of_a_credential_key_are_sensitive(self):
        for key in ("accessToken", "clientSecret", "apiKey", "API-KEY", "Private Key", "refresh.token"):
            self.assertEqual(redact_value({key: "demo-value"}), {key: "[withheld: 10 chars]"}, key)
            self.assertTrue(find_leaks(record(inputs={key: "demo-value"})), key)


class FifthReviewFollowUps(unittest.TestCase):
    def test_secret_key_spellings_are_masked_in_free_text(self):
        for text in ("secretKey=demo-value", "secret_key: demo-value", 'secret-key = "demo-value"'):
            self.assertNotIn("demo-value", redact_text(text), text)

    def test_an_escaped_quote_does_not_end_a_quoted_value_early(self):
        out = redact_text(r'{"password": "prefix\"remaining-value"}')
        self.assertNotIn("remaining-value", out)
        self.assertNotIn("prefix", out)

    def test_a_number_followed_by_a_full_stop_is_still_masked_as_copied(self):
        out = redact_text("Account 88231 was charged twice", withhold=["The order is 88231."])
        self.assertNotIn("88231", out)

    def test_work_is_bounded_and_the_cut_is_reported(self):
        out = redact_text(
            "x " * 100_000, withhold=["some withheld issue text that is long enough to shingle"]
        )
        self.assertLessEqual(len(out), MAX_TEXT)
        self.assertIn("chars, cut", out)

    def test_capability_and_approver_values_are_not_masked_against_issue_text(self):
        from tests.app.harness.control_plane.evidence.helpers import GATE, ISSUE

        issue = Issue(ISSUE.repo, 1, "app_team", "Ask app_team and api.example.com", ["agent:bugfix"])
        gate = GateResult(
            Decision.HUMAN_APPROVAL, 2, "r", ["app_team"], new_capabilities=["net:api.example.com"]
        )
        rec = GateRecorder(_Null(), "a").build(issue, BUILD, REVIEW, gate)
        self.assertEqual(rec.decision["required_approvers"], ["app_team"])
        self.assertEqual(rec.decision["new_capabilities"], ["net:api.example.com"])
        del GATE


class _Null:
    def write(self, record, /):
        pass


class SixthReviewFollowUps(unittest.TestCase):
    def test_an_unterminated_quoted_credential_is_masked_to_the_end(self):
        for text in ('password="alpha bravo charlie', "token='alpha bravo\\", 'api_key: "alpha bravo "x'):
            out = redact_text(text)
            self.assertNotIn("bravo", out, text)

    def test_a_quoted_credential_cut_by_the_work_window_is_masked(self):
        text = "x " * 1990 + 'password="alpha bravo charlie delta echo foxtrot'
        self.assertNotIn("bravo", redact_text(text, cap=10_000))

    def test_a_number_copied_from_a_long_source_is_masked(self):
        body = "Background. " * 600 + "The account is 88231 and it is wrong."
        out = redact_text("Account 88231 was charged twice", withhold=[body])
        self.assertNotIn("88231", out)

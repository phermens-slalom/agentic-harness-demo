import re
import unittest
from typing import ClassVar

from tests.deployment.demo_agent.helpers import DEMO_AGENT, load

processing = load("processing")


class TestBundledDocuments(unittest.TestCase):
    def test_there_are_three_to_five_documents(self) -> None:
        self.assertIn(len(processing.list_documents()), (3, 4, 5))

    def test_every_document_is_marked_synthetic_and_holds_no_contact_details(self) -> None:
        for name in processing.list_documents():
            text = (DEMO_AGENT / "documents" / name).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("SYNTHETIC DOCUMENT"), name)
            self.assertNotIn("@", text, name)
            self.assertIsNone(
                re.search(r"https?://|www\.|\+?\(?\d{2,4}\)?[ -]\d{3,4}[ -]\d{3,4}", text), name
            )


class TestExtraction(unittest.TestCase):
    def test_extracts_labelled_fields(self) -> None:
        fields = processing.extract_fields(processing.read_document("invoice_0001.txt"))
        self.assertEqual(
            fields,
            {
                "document_type": "invoice",
                "reference": "INV-DEMO-0001",
                "issue_date": "2026-11-03",
                "counterparty": "Synthetic Supplier A",
                "total_amount": 1250.0,
            },
        )

    def test_amount_with_dollar_sign_and_commas(self) -> None:
        fields = processing.extract_fields(processing.read_document("purchase_order_0001.txt"))
        self.assertEqual(fields["total_amount"], 3400.0)

    def test_absent_or_unparseable_field_is_left_out_not_guessed(self) -> None:
        fields = processing.extract_fields("Document type: Invoice\nTotal: about a thousand\nReference:\n")
        self.assertEqual(fields, {"document_type": "invoice"})

    def test_commas_are_accepted_only_as_thousands_separators(self) -> None:
        for bad in ("1,,234", "12,34", "1,23,456", ",123", "1234,567", "1,234,5"):
            with self.subTest(total=bad):
                self.assertNotIn("total_amount", processing.extract_fields(f"Total: {bad}"))
        for good, value in (("1,234", 1234.0), ("1234.5", 1234.5), ("1,234,567.89 AUD", 1234567.89)):
            with self.subTest(total=good):
                self.assertEqual(processing.extract_fields(f"Total: {good}")["total_amount"], value)

    def test_malformed_total_on_an_invoice_goes_to_manual_review(self) -> None:
        text = "Document type: Invoice\nReference: R\nDate: d\nCounterparty: c\nTotal: 1,,234"
        routing = processing.route_for_review(processing.extract_fields(text))
        self.assertEqual(routing["queue"], processing.QUEUE_MANUAL)

    def test_first_value_wins(self) -> None:
        self.assertEqual(processing.extract_fields("Reference: A-1\nReference: B-2")["reference"], "A-1")


class TestRouting(unittest.TestCase):
    def route(self, name: str) -> dict:
        return processing.process_document(name)["routing"]

    def test_complete_invoice_goes_to_standard_review(self) -> None:
        self.assertEqual(self.route("invoice_0001.txt")["queue"], processing.QUEUE_STANDARD)

    def test_purchase_order_goes_to_standard_review(self) -> None:
        self.assertEqual(self.route("purchase_order_0001.txt")["queue"], processing.QUEUE_STANDARD)

    def test_high_value_invoice_goes_to_finance_review(self) -> None:
        self.assertEqual(self.route("invoice_0002_high_value.txt")["queue"], processing.QUEUE_FINANCE)

    def test_incomplete_document_goes_to_manual_review_and_names_what_is_missing(self) -> None:
        routing = self.route("delivery_note_incomplete.txt")
        self.assertEqual(routing["queue"], processing.QUEUE_MANUAL)
        self.assertEqual(routing["missing_fields"], ["reference", "counterparty"])

    def test_invoice_without_a_total_is_manual_review(self) -> None:
        fields = {"document_type": "invoice", "reference": "R", "issue_date": "d", "counterparty": "c"}
        self.assertEqual(processing.route_for_review(fields)["missing_fields"], ["total_amount"])

    def test_threshold_is_inclusive(self) -> None:
        fields = {
            "document_type": "invoice",
            "reference": "R",
            "issue_date": "d",
            "counterparty": "c",
            "total_amount": processing.HIGH_VALUE_THRESHOLD,
        }
        self.assertEqual(processing.route_for_review(fields)["queue"], processing.QUEUE_FINANCE)


class TestRoutingValidatesModelSuppliedFields(unittest.TestCase):
    GOOD: ClassVar[dict[str, object]] = {
        "document_type": "invoice",
        "reference": "R-1",
        "issue_date": "2026-01-01",
        "counterparty": "Synthetic Supplier A",
        "total_amount": 100.0,
    }

    def queue(self, **changes: object) -> str:
        return processing.route_for_review({**self.GOOD, **changes})["queue"]

    def test_the_good_baseline_is_standard_review(self) -> None:
        self.assertEqual(self.queue(), processing.QUEUE_STANDARD)

    def test_blank_or_non_string_text_fields_go_to_manual_review(self) -> None:
        for name in ("reference", "issue_date", "counterparty", "document_type"):
            for bad in ("", "   ", None, 7, ["x"]):
                with self.subTest(name=name, bad=bad):
                    self.assertEqual(self.queue(**{name: bad}), processing.QUEUE_MANUAL)

    def test_invalid_totals_on_an_invoice_go_to_manual_review_and_never_raise(self) -> None:
        for bad in (None, "100", "1,000", True, -5, float("nan"), float("inf"), 10**400, -(10**400), [], {}):
            with self.subTest(total=bad):
                routing = processing.route_for_review({**self.GOOD, "total_amount": bad})
                self.assertEqual(routing["queue"], processing.QUEUE_MANUAL)
                self.assertIn("total_amount", routing["missing_fields"])

    def test_an_integer_total_is_accepted(self) -> None:
        self.assertEqual(self.queue(total_amount=20_000), processing.QUEUE_FINANCE)

    def test_an_invalid_total_on_a_delivery_note_is_ignored(self) -> None:
        self.assertEqual(
            self.queue(document_type="delivery note", total_amount="lots"), processing.QUEUE_STANDARD
        )

    def test_input_that_is_not_a_dict_is_all_missing(self) -> None:
        for bad in (None, "x", [], 3):
            with self.subTest(fields=bad):
                self.assertEqual(processing.route_for_review(bad)["queue"], processing.QUEUE_MANUAL)


class TestReadDocument(unittest.TestCase):
    def test_rejects_anything_but_a_plain_bundled_file_name(self) -> None:
        for name in ("../processing.py", "/etc/passwd", "documents/invoice_0001.txt", "x.txt", "", ".txt"):
            with self.subTest(name=name), self.assertRaises(processing.DocumentError):
                processing.read_document(name)

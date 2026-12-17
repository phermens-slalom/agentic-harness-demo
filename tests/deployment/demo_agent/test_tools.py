"""Outcomes of the model-facing tools. They are what the agent's prompt tells it to rely on, so these cover the
paths a behaviour eval would: a complete document, an incomplete one and an unavailable one. A model-backed
eval of the prompt itself is not here; see the CP0 item in docs/ROADMAP.md."""

import unittest

from tests.deployment.demo_agent.helpers import load

tools = load("tools")
processing = load("processing")


def run_chain(name: str) -> dict:
    """The sequence the prompt asks for, with the tools' real outputs: read, extract, route."""
    read = tools.read_document(name)
    if "error" in read:
        return {"stopped": read["error"]}
    fields = tools.extract_fields(read["text"])["fields"]
    return {"fields": fields, "routing": tools.route_for_review(fields)}


class TestToolOutcomes(unittest.TestCase):
    def test_complete_document_is_grounded_in_the_text_and_routed(self) -> None:
        result = run_chain("invoice_0001.txt")
        self.assertEqual(result["fields"]["reference"], "INV-DEMO-0001")
        self.assertEqual(result["routing"]["queue"], processing.QUEUE_STANDARD)

    def test_incomplete_document_goes_to_manual_review_without_invented_values(self) -> None:
        result = run_chain("delivery_note_incomplete.txt")
        self.assertNotIn("reference", result["fields"])
        self.assertNotIn("counterparty", result["fields"])
        self.assertEqual(result["routing"]["queue"], processing.QUEUE_MANUAL)

    def test_unavailable_document_returns_an_error_and_the_chain_stops(self) -> None:
        for name in ("missing.txt", "../processing.py", ""):
            with self.subTest(name=name):
                self.assertIn("error", tools.read_document(name))
                self.assertIn("stopped", run_chain(name))

    def test_tools_never_raise_on_bad_arguments(self) -> None:
        self.assertEqual(tools.route_for_review({"total_amount": "x"})["queue"], processing.QUEUE_MANUAL)
        self.assertEqual(tools.extract_fields("")["fields"], {})
        self.assertEqual(tools.list_documents()["documents"], processing.list_documents())

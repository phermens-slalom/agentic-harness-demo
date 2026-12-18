import unittest
import uuid
from datetime import datetime, timedelta, timezone

from harness.evidence import MAX_TEXT, EvidenceV1
from pydantic import ValidationError

from tests.app.harness.control_plane.evidence.helpers import record


class EvidenceV1Schema(unittest.TestCase):
    def test_the_fields_are_exactly_the_sketch(self):
        self.assertEqual(
            list(EvidenceV1.model_fields),
            ["schema_version", "record_id", "recorded_at", "stage", "verb", "agent_id", "subject", "policy_sha",
             "inputs", "decision", "actors", "platform_refs", "supersedes"],
        )  # fmt: skip

    def test_defaults_are_a_uuid_a_utc_time_and_the_version(self):
        r = record()
        uuid.UUID(r.record_id)
        self.assertEqual(r.schema_version, "evidence/v1")
        self.assertEqual(r.recorded_at.utcoffset(), timedelta(0))

    def test_an_unknown_field_is_refused_at_every_level(self):
        for bad in (
            lambda: EvidenceV1.model_validate({**record().model_dump(), "issue_body": "x"}),
            lambda: record(subject={"repository": "a/b", "title": "x"}),
            lambda: record(platform_refs=[{"kind": "cloud_trace", "ref": "t", "extra": 1}]),
        ):
            with self.assertRaises(ValidationError):
                bad()

    def test_a_record_cannot_be_edited(self):
        with self.assertRaises(ValidationError):
            record().__setattr__("agent_id", "other")

    def test_the_version_is_fixed_and_a_stage_or_verb_outside_the_set_is_refused(self):
        with self.assertRaises(ValidationError):
            record(schema_version="evidence/v2")
        with self.assertRaises(ValidationError):
            record(stage="ship_it")
        with self.assertRaises(ValidationError):
            record(verb="delete")

    def test_time_must_be_utc(self):
        with self.assertRaises(ValidationError):
            record(recorded_at=datetime(2026, 1, 1))
        with self.assertRaises(ValidationError):
            record(recorded_at=datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=10))))

    def test_long_text_anywhere_in_a_free_form_field_is_refused(self):
        with self.assertRaises(ValidationError):
            record(inputs={"a": {"b": ["x" * (MAX_TEXT + 1)]}})
        with self.assertRaises(ValidationError):
            record(actors=["x" * (MAX_TEXT + 1)])

    def test_a_correction_points_at_a_record_id_and_nothing_else(self):
        first = record()
        fix = record(supersedes=first.record_id)
        self.assertEqual(fix.supersedes, first.record_id)
        with self.assertRaises(ValidationError):
            record(supersedes="not-a-uuid")

    def test_a_non_json_value_is_refused(self):
        with self.assertRaises(ValidationError):
            record(inputs={"x": object()})


class CanonicalIds(unittest.TestCase):
    def test_every_spelling_of_a_uuid_is_stored_as_one(self):
        raw = str(uuid.uuid4())
        for spelling in (raw.upper(), raw.replace("-", ""), "{" + raw + "}"):
            r = record(record_id=spelling, supersedes=spelling)
            self.assertEqual((r.record_id, r.supersedes), (raw, raw))


class NonFiniteNumbers(unittest.TestCase):
    def test_nan_and_infinity_are_refused_anywhere_in_a_record(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            for field in ({"inputs": {"a": bad}}, {"decision": {"a": [{"b": bad}]}}):
                with self.assertRaises(ValidationError):
                    record(**field)

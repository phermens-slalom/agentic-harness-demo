import tempfile
import unittest
from pathlib import Path

from harness.control_plane.evidence.jsonl import JsonlLedger
from harness.models import AuditWriteError

from tests.app.harness.control_plane.evidence.helpers import record


class JsonlLedgerIsInsertOnly(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "sub" / "ledger.jsonl"
        self.ledger = JsonlLedger(self.path)

    def test_records_are_appended_one_per_line_and_read_back_equal(self):
        a, b = record(), record(agent_id="agent-2")
        self.ledger.write(a)
        self.ledger.write(b)
        self.assertEqual(len(self.path.read_text().splitlines()), 2)
        self.assertEqual(self.ledger.read_all(), [a, b])

    def test_writing_the_same_record_id_again_is_refused_and_changes_nothing(self):
        a = record()
        self.ledger.write(a)
        before = self.path.read_bytes()
        with self.assertRaisesRegex(AuditWriteError, "insert-only"):
            self.ledger.write(record(record_id=a.record_id, inputs={"tier": 3}))
        self.assertEqual(self.path.read_bytes(), before)

    def test_there_is_no_way_to_rewrite_or_delete(self):
        a = record()
        self.ledger.write(a)
        before = self.path.read_bytes()
        with self.assertRaisesRegex(AuditWriteError, "supersedes"):
            self.ledger.update(a.record_id, inputs={})
        with self.assertRaisesRegex(AuditWriteError, "insert-only"):
            self.ledger.delete(a.record_id)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(
            {m for m in dir(self.ledger) if not m.startswith("_")} & {"remove", "clear", "truncate"}, set()
        )

    def test_a_correction_is_a_new_record_and_the_old_one_stays(self):
        a = record()
        fix = record(supersedes=a.record_id, decision={"outcome": "escalated"})
        self.ledger.write(a)
        self.ledger.write(fix)
        self.assertEqual([r.record_id for r in self.ledger.read_all()], [a.record_id, fix.record_id])

    def test_an_unwritable_file_is_a_write_error_that_does_not_name_the_record(self):
        blocker = Path(self.dir.name) / "file"
        blocker.write_text("x")
        with self.assertRaises(AuditWriteError) as ctx:
            JsonlLedger(blocker / "ledger.jsonl").write(record(inputs={"note": "private-detail"}))
        self.assertNotIn("private-detail", str(ctx.exception))

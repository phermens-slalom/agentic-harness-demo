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

    def test_two_ledger_objects_on_one_file_cannot_both_insert_the_same_id(self):
        import threading

        a = record()
        results = []

        def attempt():
            try:
                JsonlLedger(self.path).write(a)  # a new object each time: no shared in-memory lock
                results.append("ok")
            except AuditWriteError:
                results.append("refused")

        threads = [threading.Thread(target=attempt) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(results), ["ok"] + ["refused"] * 7)
        self.assertEqual(len(self.ledger.read_all()), 1)

    def test_a_damaged_or_unreadable_file_is_a_write_error_never_a_crash_or_a_guess(self):
        self.ledger.write(record())
        with self.path.open("a") as f:
            f.write('{"record_id": "trunc')  # a half-written line
        with self.assertRaisesRegex(AuditWriteError, "damaged"):
            self.ledger.write(record())
        self.path.write_text("[1, 2]\n")  # valid JSON, not a record
        with self.assertRaisesRegex(AuditWriteError, "damaged"):
            self.ledger.write(record())

    def test_a_record_changed_after_it_was_built_is_checked_again_at_the_write(self):
        r = record()
        r.inputs["note"] = "x" * 501
        with self.assertRaisesRegex(AuditWriteError, "schema"):
            self.ledger.write(r)
        self.assertFalse(self.path.exists() and self.path.read_text())

    def test_a_stored_line_must_be_a_whole_record_ending_in_a_newline(self):
        a = record()
        self.ledger.write(a)
        good = self.path.read_text()
        for damaged in (
            '{"record_id": "' + a.record_id + '"}\n',
            good.rstrip("\n"),
        ):  # id only; no final newline
            self.path.write_text(damaged)
            with self.assertRaisesRegex(AuditWriteError, "damaged"):
                self.ledger.write(record())
            self.assertEqual(self.path.read_text(), damaged)  # nothing was appended to a bad file

    def test_a_non_canonical_id_added_after_validation_still_collides(self):
        a = record()
        self.ledger.write(a)
        again = a.model_copy(update={"record_id": a.record_id.upper()})  # model_copy skips validation
        with self.assertRaisesRegex(AuditWriteError, "insert-only"):
            self.ledger.write(again)

    def test_two_paths_to_one_file_share_one_lock(self):
        import os

        self.ledger.write(record())
        link = Path(self.dir.name) / "link.jsonl"
        try:
            os.symlink(self.path, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available here")
        via_link = JsonlLedger(link)
        self.assertEqual(via_link.path, self.ledger.path)
        a = self.ledger.read_all()[0]
        with self.assertRaisesRegex(AuditWriteError, "insert-only"):
            via_link.write(a)

    def test_a_unicode_line_separator_inside_a_record_does_not_make_the_file_look_damaged(self):
        self.ledger.write(record(inputs={"note": "before\u2028after"}))
        self.ledger.write(record())  # a second write must still work
        self.assertEqual(len(self.ledger.read_all()), 2)


class HardLinks(unittest.TestCase):
    def test_a_ledger_file_with_two_names_is_refused(self):
        import os
        import tempfile
        from pathlib import Path

        tmp = Path(tempfile.mkdtemp())
        led = JsonlLedger(tmp / "a.jsonl")
        led.write(record())
        os.link(tmp / "a.jsonl", tmp / "b.jsonl")
        with self.assertRaisesRegex(AuditWriteError, "hard link"):
            JsonlLedger(tmp / "b.jsonl").write(record())

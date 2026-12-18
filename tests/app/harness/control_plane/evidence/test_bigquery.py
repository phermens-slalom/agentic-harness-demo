import json
import unittest

from harness.control_plane.evidence import bigquery
from harness.control_plane.evidence.bigquery import TABLE_SCHEMA, BigQueryLedger, to_row
from harness.evidence import EvidenceV1
from harness.models import AuditWriteError

from tests.app.harness.control_plane.evidence.helpers import record

TABLE = "proj.ds.evidence_v1"


class FakeClient:
    """Stands in for google.cloud.bigquery.Client. No network, no Google package."""

    def __init__(self, failed=None, raises=None, location="australia-southeast2"):
        self.calls, self.failed, self.raises, self.location = [], failed or [], raises, location
        self.dataset_lookups = []

    def get_dataset(self, dataset_ref):
        self.dataset_lookups.append(dataset_ref)
        if isinstance(self.location, Exception):
            raise self.location
        return type("Dataset", (), {"location": self.location})()

    def insert_rows_json(self, table, json_rows, row_ids=None):
        if self.raises:
            raise self.raises
        self.calls.append((table, json_rows, row_ids))
        return self.failed


class BigQueryLedgerWithAFakeClient(unittest.TestCase):
    def test_a_record_is_one_insert_with_its_record_id_as_the_dedup_key(self):
        client, r = FakeClient(), record()
        BigQueryLedger(client, TABLE).write(r)
        ((table, rows, row_ids),) = client.calls
        self.assertEqual((table, row_ids), (TABLE, [r.record_id]))
        self.assertEqual([c for c, _ in TABLE_SCHEMA], list(rows[0]))
        self.assertEqual(json.loads(rows[0]["inputs"]), {"tier": 2})
        self.assertEqual(EvidenceV1.model_fields.keys(), {c for c, _ in TABLE_SCHEMA})

    def test_the_adapter_has_no_update_or_delete(self):
        names = {n for n in dir(BigQueryLedger) if not n.startswith("_")}
        self.assertEqual(names, {"write"})

    def test_rejected_rows_and_client_errors_are_write_errors_without_content(self):
        for client in (
            FakeClient(failed=[{"errors": [{"message": "secret-detail"}]}]),
            FakeClient(raises=RuntimeError("secret-detail")),
        ):
            with self.assertRaises(AuditWriteError) as ctx:
                BigQueryLedger(client, TABLE).write(record())
            self.assertNotIn("secret-detail", str(ctx.exception))

    def test_a_record_that_leaks_is_refused_before_any_call(self):
        client = FakeClient()
        with self.assertRaises(AuditWriteError):
            BigQueryLedger(client, TABLE).write(record(inputs={"note": "ghp_" + "a1" * 20}))
        self.assertEqual(client.calls, [])

    def test_the_datasets_real_location_is_checked_not_a_string_the_caller_supplies(self):
        for where in ("US", "us-central1", "australia-southeast3"):
            client = FakeClient(location=where)
            with self.assertRaisesRegex(AuditWriteError, "not in an allowed location"):
                BigQueryLedger(client, TABLE).write(record())
            self.assertEqual(client.calls, [])  # nothing was inserted into a table outside Australia
        client = FakeClient(location=RuntimeError("secret-detail"))
        with self.assertRaisesRegex(AuditWriteError, "location unknown") as ctx:
            BigQueryLedger(client, TABLE).write(record())
        self.assertNotIn("secret-detail", str(ctx.exception))
        self.assertEqual(client.calls, [])

    def test_the_location_is_looked_up_once_and_the_table_name_must_be_full(self):
        client, ledger = FakeClient(), BigQueryLedger(FakeClient(), TABLE)
        ledger = BigQueryLedger(client, TABLE)
        ledger.write(record())
        ledger.write(record())
        self.assertEqual(client.dataset_lookups, ["proj.ds"])
        self.assertEqual(ledger.location, "australia-southeast2")
        with self.assertRaises(ValueError):
            BigQueryLedger(FakeClient(), "ds.table")

    def test_a_client_error_is_not_chained_so_a_traceback_cannot_print_its_message(self):
        with self.assertRaises(AuditWriteError) as ctx:
            BigQueryLedger(FakeClient(raises=RuntimeError("secret-detail")), TABLE).write(record())
        self.assertIsNone(ctx.exception.__cause__)
        self.assertTrue(ctx.exception.__suppress_context__)

    def test_a_record_changed_after_it_was_built_is_checked_again_at_the_write(self):
        r, client = record(), FakeClient()
        r.inputs["note"] = "x" * 501  # frozen does not freeze the nested dict
        with self.assertRaisesRegex(AuditWriteError, "schema"):
            BigQueryLedger(client, TABLE).write(r)
        self.assertEqual(client.calls, [])

    def test_the_module_imports_no_google_package(self):
        import ast
        from pathlib import Path

        tree = ast.parse(Path(bigquery.__file__).read_text(encoding="utf-8"))
        top = [n for n in tree.body if isinstance(n, ast.Import | ast.ImportFrom)]
        self.assertFalse([n for n in top if "google" in ast.dump(n)])

    def test_to_row_matches_the_schema_columns(self):
        self.assertEqual(list(to_row(record())), [c for c, _ in TABLE_SCHEMA])

    def test_the_insert_id_is_the_canonical_one(self):
        client, r = FakeClient(), record()
        BigQueryLedger(client, TABLE).write(r.model_copy(update={"record_id": r.record_id.upper()}))
        ((_, rows, row_ids),) = client.calls
        self.assertEqual(row_ids, [r.record_id])
        self.assertEqual(rows[0]["record_id"], r.record_id)

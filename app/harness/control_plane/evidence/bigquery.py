"""The real ledger: a BigQuery table in `australia-southeast2`, behind the optional `ledger` extra (CP2, D-07).

The client is injected, so no code path here calls Google unless a caller builds a real client and passes it. CI
passes a fake. This module does not import `google.cloud` at all; `make_client` does, lazily, and tests never call it.

Insert-only is enforced by IAM, not by this code: the writer service account gets insert rights on the table, read
access to the dataset's metadata (the location check below needs it) and no read of rows, no update and no delete (see
`deployment/terraform/README.md`). This adapter only ever reads dataset metadata and inserts a row, and it has no method
that could do anything else.

Not verified against a real table: nothing has been applied (`TODO(platform_team)`: dataset, project, service
account). The first apply must confirm that `insert_rows_json` accepts these rows, in particular the JSON columns.
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from ...evidence import EvidenceV1
from ...models import AuditWriteError
from ..residency import ResidencyError, assert_allowed
from .redact import vet

LOCATION = (
    "australia-southeast2"  # where `make_client` runs jobs; the dataset's own location is checked on write
)

# Column name -> BigQuery type. A new schema version is a new table, never an edit of this one.
TABLE_SCHEMA: tuple[tuple[str, str], ...] = (
    ("schema_version", "STRING"),
    ("record_id", "STRING"),
    ("recorded_at", "TIMESTAMP"),
    ("stage", "STRING"),
    ("verb", "STRING"),
    ("agent_id", "STRING"),
    ("subject", "JSON"),
    ("policy_sha", "STRING"),
    ("inputs", "JSON"),
    ("decision", "JSON"),
    ("actors", "JSON"),
    ("platform_refs", "JSON"),
    ("supersedes", "STRING"),
)


class BigQueryClient(Protocol):
    """The two calls this adapter makes. `google.cloud.bigquery.Client` has it; tests pass a fake."""

    def get_dataset(self, dataset_ref: str) -> Any:
        """An object with a `.location` attribute. `google.cloud.bigquery.Client.get_dataset` has it."""
        ...

    def insert_rows_json(
        self, table: str, json_rows: list[dict[str, Any]], row_ids: list[str | None] | None = None
    ) -> list[dict[str, Any]]:
        """Returns the rows that failed; an empty list means every row was stored."""
        ...


def to_row(record: EvidenceV1) -> dict[str, Any]:
    body = record.model_dump(mode="json")
    for column in ("subject", "inputs", "decision", "actors", "platform_refs"):
        body[column] = json.dumps(body[column], separators=(",", ":"), sort_keys=True)
    return body


class BigQueryLedger:
    """Implements `harness.ports.AuditPort`. `table` is `project.dataset.table`: `TODO(platform_team)` names them.

    The first write asks the client where the dataset really is and refuses a location `policy/residency.yaml` does
    not allow, so a table in a non-Australian dataset never receives a record. A failed lookup is a failed write.

    Known limit: a streaming insert's `row_ids` de-duplication is best effort, so BigQuery does not guarantee
    insert-once the way the JSONL fake does. A `record_id` is a fresh UUID per record, so a clash happens only on a
    retry of the same record, and readers must treat `record_id` as the key and drop repeats. A durable guarantee
    needs a different write path (for example a load job into a staging table and a keyed merge): `TODO(platform_team)`.
    """

    def __init__(self, client: BigQueryClient, table: str) -> None:
        if table.count(".") != 2 or not all(table.split(".")):
            raise ValueError("table must be 'project.dataset.table'")
        self._client, self._table = client, table
        self._dataset = table.rsplit(".", 1)[0]
        self.location: str | None = None  # set by the first successful location check

    def _check_location(self) -> None:
        if self.location is not None:
            return
        try:
            found = str(self._client.get_dataset(self._dataset).location)
            assert_allowed(found)
        except ResidencyError:
            raise AuditWriteError("ledger dataset is not in an allowed location") from None
        except Exception as exc:  # noqa: BLE001 - not knowing where the dataset is means not writing
            raise AuditWriteError(f"ledger dataset location unknown ({type(exc).__name__})") from None
        self.location = found

    def write(self, record: EvidenceV1) -> None:
        row = to_row(vet(record))
        self._check_location()
        try:
            failed = self._client.insert_rows_json(self._table, [row], row_ids=[row["record_id"]])
        except Exception as exc:  # noqa: BLE001 - any client failure means the record was not stored
            # `from None`: the client's own message can quote the row, and a chained traceback would print it.
            raise AuditWriteError(f"ledger insert failed ({type(exc).__name__})") from None
        if failed:
            raise AuditWriteError(f"ledger insert rejected {len(failed)} row(s)")  # never the error text


def make_client(project: str) -> BigQueryClient:  # pragma: no cover - needs the extra and credentials
    """Build the real client. Needs `pip install -e ".[ledger]"` and workload identity. CI never calls this."""
    from google.cloud import bigquery

    return bigquery.Client(project=project, location=LOCATION)

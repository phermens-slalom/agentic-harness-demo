"""The real ledger: a BigQuery table in `australia-southeast2`, behind the optional `ledger` extra (CP2, D-07).

The client is injected, so no code path here calls Google unless a caller builds a real client and passes it. CI
passes a fake. This module does not import `google.cloud` at all; `make_client` does, lazily, and tests never call it.

Insert-only is enforced by IAM, not by this code: the writer service account gets insert rights on the table and no
update or delete (see `deployment/terraform/README.md`). This adapter only ever calls an insert, and it has no
method that could do anything else.

Not verified against a real table: nothing has been applied (`TODO(platform_team)`: dataset, project, service
account). The first apply must confirm that `insert_rows_json` accepts these rows, in particular the JSON columns.
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from ...evidence import EvidenceV1
from ...models import AuditWriteError
from ..residency import assert_allowed
from .redact import find_leaks

LOCATION = "australia-southeast2"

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
    """The one call this adapter makes. `google.cloud.bigquery.Client` has it; tests pass a fake."""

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
    """Implements `harness.ports.AuditPort`. `table` is `project.dataset.table`: `TODO(platform_team)` names them."""

    def __init__(self, client: BigQueryClient, table: str, location: str = LOCATION) -> None:
        assert_allowed(
            location
        )  # the dataset's location is set by Terraform; this refuses a non-Australian config
        if table.count(".") != 2 or not all(table.split(".")):
            raise ValueError("table must be 'project.dataset.table'")
        self._client, self._table, self.location = client, table, location

    def write(self, record: EvidenceV1) -> None:
        leaks = find_leaks(record)
        if leaks:
            raise AuditWriteError("record refused: " + "; ".join(leaks))
        try:
            failed = self._client.insert_rows_json(self._table, [to_row(record)], row_ids=[record.record_id])
        except Exception as exc:
            raise AuditWriteError(f"ledger insert failed ({type(exc).__name__})") from exc
        if failed:
            raise AuditWriteError(
                f"ledger insert rejected {len(failed)} row(s)"
            )  # never the error text: it can quote the row


def make_client(project: str) -> BigQueryClient:  # pragma: no cover - needs the extra and credentials
    """Build the real client. Needs `pip install -e ".[ledger]"` and workload identity. CI never calls this."""
    from google.cloud import bigquery

    return bigquery.Client(project=project, location=LOCATION)

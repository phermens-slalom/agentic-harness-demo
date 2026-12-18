"""The local ledger: one JSON object per line in an append-only file. The default, and the only one tests use (D-07).

It is a fake of the real store, so it keeps the real store's rules: a record is inserted once; there is no update
and no delete; a second record with the same `record_id` is refused (that would be a rewrite); and a record that
fails the leak check is refused. It does not make the file tamper-proof. Whoever can write to the file can edit it,
which is why the real ledger is a BigQuery dataset whose writer has insert rights and nothing else.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from ...evidence import EvidenceV1
from ...models import AuditWriteError
from .redact import find_leaks


class JsonlLedger:
    """Implements `harness.ports.AuditPort` over a local file."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self._path

    def write(self, record: EvidenceV1) -> None:
        leaks = find_leaks(record)
        if leaks:
            raise AuditWriteError("record refused: " + "; ".join(leaks))
        line = record.model_dump_json()
        with self._lock:
            if record.record_id in self._ids():
                raise AuditWriteError(f"record {record.record_id} already exists; the ledger is insert-only")
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with self._path.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(line + "\n")
            except OSError as exc:
                raise AuditWriteError(f"ledger file not writable ({type(exc).__name__})") from exc

    def update(self, record_id: str, *_: object, **__: object) -> None:
        raise AuditWriteError(f"cannot rewrite {record_id}: write a new record with `supersedes` instead")

    def delete(self, record_id: str) -> None:
        raise AuditWriteError(f"cannot delete {record_id}: the ledger is insert-only")

    def read_all(self) -> list[EvidenceV1]:
        if not self._path.exists():
            return []
        with self._path.open(encoding="utf-8") as f:
            return [EvidenceV1.model_validate_json(line) for line in f if line.strip()]

    def _ids(self) -> set[str]:
        if not self._path.exists():
            return set()
        with self._path.open(encoding="utf-8") as f:
            return {json.loads(line)["record_id"] for line in f if line.strip()}

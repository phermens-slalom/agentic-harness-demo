"""The local ledger: one JSON object per line in an append-only file. The default, and the only one tests use (D-07).

It is a fake of the real store, so it keeps the real store's rules: a record is inserted once; there is no update
and no delete; a second record with the same `record_id` is refused (that would be a rewrite), including from another process
(an exclusive file lock covers the check and the append); and a record that fails the schema or leak check is refused. It does not make the file tamper-proof. Whoever can write to the file can edit it,
which is why the real ledger is a BigQuery dataset whose writer has insert rights and nothing else.
"""

from __future__ import annotations

import os
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from ...evidence import EvidenceV1
from ...models import AuditWriteError
from .redact import vet


@contextmanager
def _exclusive(lock_path: Path) -> Generator[None]:
    """A lock held across processes and across separate ledger objects on the same file."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as f:
        if os.name == "nt":
            import msvcrt

            f.seek(0)
            msvcrt.locking(
                f.fileno(), msvcrt.LK_LOCK, 1
            )  # retries for about ten seconds, then raises OSError
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


class JsonlLedger:
    """Implements `harness.ports.AuditPort` over a local file."""

    def __init__(self, path: Path) -> None:
        self._path = Path(os.path.realpath(path))  # one lock per real file, however it is reached (symlinks)
        self._lock_path = self._path.with_name(self._path.name + ".lock")

    @property
    def path(self) -> Path:
        return self._path

    def write(self, record: EvidenceV1) -> None:
        vetted = vet(record)  # from here on, only the vetted copy: its IDs are canonical
        line = vetted.model_dump_json()
        try:
            if self._path.exists() and self._path.stat().st_nlink > 1:
                # Two names for one file would take two different locks (the lock is named after the path), so
                # concurrent writes could both pass the duplicate check. Refuse rather than guess.
                raise AuditWriteError(
                    "ledger file has more than one hard link; use a file with a single name"
                )
            with _exclusive(self._lock_path):  # the duplicate check and the append are one step
                if vetted.record_id in self._ids():
                    raise AuditWriteError(
                        f"record {vetted.record_id} already exists; the ledger is insert-only"
                    )
                with self._path.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(line + "\n")
        except OSError as exc:
            raise AuditWriteError(f"ledger file not writable ({type(exc).__name__})") from None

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
        """Every stored ID. Each line must be a whole, valid record that ends in a newline: an unreadable, truncated
        or unterminated file is a write error, never a guess that the ID is new (and never a reason to append)."""
        if not self._path.exists():
            return set()
        try:
            text = self._path.read_text(encoding="utf-8")
            if text and not text.endswith("\n"):
                raise ValueError("unterminated last line")
            return {
                EvidenceV1.model_validate_json(line).record_id for line in text.split("\n") if line.strip()
            }
        except ValueError:  # includes pydantic's ValidationError and UnicodeDecodeError
            raise AuditWriteError("ledger file is damaged: a stored line is not a whole record") from None

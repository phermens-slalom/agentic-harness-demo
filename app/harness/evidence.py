"""The `evidence/v1` record (CP2, D-07): one decision or observation, as the ledger stores it.

It sits in the contract beside `models.py` and `ports.py` because both planes use it: the control plane writes
records and the reference implementation supplies what they describe. It imports neither plane.

The schema is strict: an unknown field is an error, so a record cannot quietly grow a place to put a secret.
A breaking change is a new `schema_version` (and a new class), never an edit to this one. A correction is a new
record whose `supersedes` points at the record it corrects; nothing is updated or deleted.

Free text is capped here (`MAX_TEXT`) as a last line of defence. Redaction happens before a record is built
(`harness.control_plane.evidence.redact`), and every ledger re-checks the finished record before storing it.
"""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SCHEMA_VERSION = "evidence/v1"
MAX_TEXT = 500  # longest free-text string in a record. A starting value, not an agreed limit.
MAX_ITEMS = (
    1000  # longest list in a record. A starting value; a longer list is summarised by a digest, not dropped.
)


class Stage(str, Enum):
    """The eight golden-workflow stages (`policy/golden_workflow.yaml`)."""

    FRAME = "frame"
    REGISTER = "register"
    PROVISION = "provision"
    CONNECT = "connect"
    BUILD = "build"
    VERIFY = "verify"
    RELEASE = "release"
    OPERATE = "operate"


class Verb(str, Enum):
    """The four DDRR verbs."""

    DECLARE = "declare"
    DECIDE = "decide"
    RECORD = "record"
    RECONCILE = "reconcile"


class _Strict(BaseModel):
    # hide_input_in_errors: a validation error must never print the value that failed (it may be the secret).
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class Subject(_Strict):
    """Identifiers only: never an issue title or body."""

    repository: str | None = Field(default=None, max_length=MAX_TEXT)
    issue_number: int | None = None
    pr_number: int | None = None
    commit_sha: str | None = Field(default=None, max_length=64)


class PlatformRef(_Strict):
    """A pointer into a platform log or trace, so CP6 can join on it. `kind` is for example `cloud_trace`."""

    kind: str = Field(min_length=1, max_length=64)
    ref: str = Field(min_length=1, max_length=MAX_TEXT)


def _bounded(value: Any, where: str) -> Any:
    """Reject over-long text or lists anywhere inside a free-form object."""
    if isinstance(value, str):
        if len(value) > MAX_TEXT:
            raise ValueError(f"{where}: text over {MAX_TEXT} characters; cap and redact it before recording")
    elif isinstance(value, list | tuple):
        if len(value) > MAX_ITEMS:
            raise ValueError(f"{where}: list over {MAX_ITEMS} items")
        for i, v in enumerate(value):
            _bounded(v, f"{where}[{i}]")
    elif isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str) or len(k) > 128:
                raise ValueError(f"{where}: keys must be short strings")
            _bounded(v, f"{where}.<key>")  # never the key itself: a key can be the thing that leaks
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{where}: NaN and infinity are not JSON values")
    elif value is not None and not isinstance(value, bool | int | float):
        raise ValueError(f"{where}: {type(value).__name__} is not a JSON value")
    return value


class EvidenceV1(_Strict):
    schema_version: Literal["evidence/v1"] = SCHEMA_VERSION
    record_id: Annotated[str, Field(default_factory=lambda: str(uuid.uuid4()))]
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    stage: Stage
    verb: Verb
    agent_id: str = Field(min_length=1, max_length=MAX_TEXT)
    subject: Subject
    # The commit SHA of `policy/` the decision was made against. None while the policy is read from a
    # working tree: nothing pins it to a commit yet (see `PolicySource`). A hash of the files is in `inputs`.
    policy_sha: str | None = Field(default=None, max_length=64)
    inputs: dict[str, Any]
    decision: dict[str, Any]
    actors: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    platform_refs: list[PlatformRef] = Field(default_factory=list, max_length=MAX_ITEMS)
    supersedes: str | None = None

    @field_validator("recorded_at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None or v.utcoffset() != UTC.utcoffset(None):
            raise ValueError("recorded_at must be a UTC timestamp")
        return v

    @field_validator("inputs", "decision")
    @classmethod
    def _free_form_is_bounded(cls, v: dict[str, Any], info: Any) -> dict[str, Any]:
        _bounded(v, info.field_name)
        return v

    @field_validator("actors")
    @classmethod
    def _actors_short(cls, v: list[str]) -> list[str]:
        for a in v:
            _bounded(a, "actors")
        return v

    @field_validator("record_id", "supersedes")
    @classmethod
    def _uuid(cls, v: str | None) -> str | None:
        if v is not None:
            return str(uuid.UUID(v))  # one spelling per ID, so string comparisons and `supersedes` match
        return v

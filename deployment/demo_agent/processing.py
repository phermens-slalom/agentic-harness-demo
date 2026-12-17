"""Deterministic document handling for the CP0 demo agent: read, extract, route.

No model, network or secrets here, so it is unit-tested offline (tests/deployment/demo_agent). The agent's
tools in agent.py call these functions. Documents are synthetic and live in `documents/`.

The thresholds and queue names are demo rules, not a policy of any organisation.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

DOCUMENTS_DIR = Path(__file__).parent / "documents"

# Labels the extractor looks for at the start of a line, mapped to the field they fill.
_LABELS = {
    "document type": "document_type",
    "reference": "reference",
    "date": "issue_date",
    "counterparty": "counterparty",
    "total": "total_amount",
}
REQUIRED_FIELDS = ("document_type", "reference", "issue_date", "counterparty")
# Types that must also carry a total.
TYPES_WITH_TOTAL = ("invoice", "purchase order")

# Demo rule: anything at or above this total goes to a person who can approve spend.
HIGH_VALUE_THRESHOLD = 10_000.00

QUEUE_STANDARD = "standard_review"
QUEUE_FINANCE = "finance_review"
QUEUE_MANUAL = "manual_review"

# Commas only as thousands separators: 1,250.00 and 1250.00 pass; 1,,234 and 12,34 do not.
_AMOUNT = re.compile(r"^\$?\s*((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)\s*(?:AUD)?$")
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.txt$")


class DocumentError(ValueError):
    """The requested document is not one of the bundled synthetic documents."""


def list_documents() -> list[str]:
    """Names of the bundled synthetic documents."""
    return sorted(p.name for p in DOCUMENTS_DIR.glob("*.txt"))


def read_document(name: str) -> str:
    """Return the text of a bundled document. Only plain file names inside `documents/` are accepted."""
    if not _NAME.fullmatch(name or ""):
        raise DocumentError("document name must be a plain file name ending in .txt")
    path = DOCUMENTS_DIR / name
    if not path.is_file():
        raise DocumentError(f"no bundled document called {name}")
    return path.read_text(encoding="utf-8")


def extract_fields(text: str) -> dict[str, Any]:
    """Pull the labelled fields out of a document. A field that is absent or unparsable is left out.

    `total_amount` is a number. Nothing is guessed: if the label is not there the key is not there.
    """
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        label, sep, value = line.partition(":")
        key = _LABELS.get(label.strip().lower())
        value = value.strip()
        if not sep or key is None or not value or key in fields:
            continue
        if key == "total_amount":
            match = _AMOUNT.match(value)
            if match is None:
                continue
            fields[key] = float(match.group(1).replace(",", ""))
        elif key == "document_type":
            fields[key] = value.lower()
        else:
            fields[key] = value
    return fields


def clean_fields(fields: Any) -> dict[str, Any]:
    """Keep only valid values. The model supplies these fields to `route_for_review`, so nothing is trusted:
    a text field must be a non-blank string, and a total must be a finite, non-negative number (not a string,
    a boolean or null). Anything else is dropped, which makes it count as missing."""
    if not isinstance(fields, dict):
        return {}
    cleaned: dict[str, Any] = {}
    for name in REQUIRED_FIELDS:
        value = fields.get(name)
        if isinstance(value, str) and value.strip():
            cleaned[name] = value.strip().lower() if name == "document_type" else value.strip()
    total = fields.get("total_amount")
    if isinstance(total, int | float) and not isinstance(total, bool):
        try:
            amount = float(total)  # a JSON integer such as 10**400 cannot be a float: OverflowError
        except OverflowError:
            amount = math.nan
        if math.isfinite(amount) and amount >= 0:
            cleaned["total_amount"] = amount
    return cleaned


def missing_fields(fields: dict[str, Any]) -> list[str]:
    """Required fields that are absent or invalid. An invoice or purchase order also needs a total."""
    fields = clean_fields(fields)
    missing = [name for name in REQUIRED_FIELDS if name not in fields]
    if fields.get("document_type") in TYPES_WITH_TOTAL and "total_amount" not in fields:
        missing.append("total_amount")
    return missing


def route_for_review(fields: dict[str, Any]) -> dict[str, Any]:
    """Decide which review queue a document goes to. The result is a recommendation only: nothing is sent.

    Invalid or absent values count as missing and go to manual review; this never raises on bad input."""
    fields = clean_fields(fields)
    missing = missing_fields(fields)
    if missing:
        return {
            "queue": QUEUE_MANUAL,
            "reason": "missing required fields: " + ", ".join(missing),
            "missing_fields": missing,
        }
    total = fields.get("total_amount")
    if total is not None and total >= HIGH_VALUE_THRESHOLD:
        return {
            "queue": QUEUE_FINANCE,
            "reason": f"total is at or above the demo threshold of {HIGH_VALUE_THRESHOLD:,.2f}",
            "missing_fields": [],
        }
    return {"queue": QUEUE_STANDARD, "reason": "all required fields present", "missing_fields": []}


def process_document(name: str) -> dict[str, Any]:
    """Read, extract and route one bundled document in a single call."""
    fields = extract_fields(read_document(name))
    return {"document": name, "fields": fields, "routing": route_for_review(fields)}

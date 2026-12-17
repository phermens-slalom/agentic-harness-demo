"""The agent's tools: thin, ADK-free wrappers over `processing.py`, so their outcomes can be tested offline.

Each returns a dict and never raises: an unavailable document comes back as {"error": ...}, which the agent's
instruction says to report before stopping.
"""

from __future__ import annotations

from typing import Any

import processing


def list_documents() -> dict[str, Any]:
    """List the names of the documents that can be read."""
    return {"documents": processing.list_documents()}


def read_document(name: str) -> dict[str, Any]:
    """Read one bundled document by file name, for example invoice_0001.txt."""
    try:
        return {"name": name, "text": processing.read_document(name)}
    except processing.DocumentError as exc:
        return {"error": str(exc)}


def extract_fields(text: str) -> dict[str, Any]:
    """Extract the labelled fields (type, reference, date, counterparty, total) from document text."""
    return {"fields": processing.extract_fields(text)}


def route_for_review(fields: dict[str, Any]) -> dict[str, Any]:
    """Recommend a review queue for extracted fields."""
    return processing.route_for_review(fields)

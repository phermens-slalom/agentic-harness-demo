"""The CP0 demo agent: reads a synthetic document, extracts fields and routes it for review.

Google ADK only. The tools are thin wrappers over `processing.py`, which holds the deterministic logic.
Importing this module needs google-adk and the MODEL, MODEL_REGION and DEMO_PROJECT_ID settings.
"""

from __future__ import annotations

import os
from typing import Any

import config
import processing
from google.adk.agents import Agent

# A demo prompt. It has no approved provenance or revision: it is not a prompt that governs real work.
INSTRUCTION = """You process synthetic demo documents.
For each request: call read_document with the document name, call extract_fields with its text, then call
route_for_review with the extracted fields. Reply with the document name, the fields and the review queue.
Use only what the tools return. Never invent a field value. If a tool returns an error, say so and stop.
You only recommend a queue; you do not send, approve or change anything."""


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


def build_agent(env: dict[str, str] | None = None) -> Agent:
    """Build the agent. Sets the GenAI client environment from the checked settings first."""
    settings = config.model_settings(os.environ if env is None else env)
    os.environ.update(settings.as_genai_env())
    return Agent(
        name="demo_document_agent",
        model=settings.model,
        description="Reads a synthetic document, extracts fields and routes it for review.",
        instruction=INSTRUCTION,
        tools=[list_documents, read_document, extract_fields, route_for_review],
    )

"""The CP0 demo agent: reads a synthetic document, extracts fields and routes it for review.

Google ADK only. The tools are in `tools.py` and wrap `processing.py`, which holds the deterministic logic.
Importing this module needs google-adk and the MODEL, MODEL_REGION and DEMO_PROJECT_ID settings.
"""

from __future__ import annotations

import os

import config
import tools
from google.adk.agents import Agent

# A demo prompt. It has no approved provenance or revision: it is not a prompt that governs real work.
INSTRUCTION = """You process synthetic demo documents.
For each request: call read_document with the document name, call extract_fields with its text, then call
route_for_review with the extracted fields. Reply with the document name, the fields and the review queue.
Use only what the tools return. Never invent a field value. If a tool returns an error, say so and stop.
You only recommend a queue; you do not send, approve or change anything."""


def build_agent(env: dict[str, str] | None = None) -> Agent:
    """Build the agent. Sets the GenAI client environment from the checked settings first."""
    settings = config.model_settings(os.environ if env is None else env)
    os.environ.update(settings.as_genai_env())
    return Agent(
        name="demo_document_agent",
        model=settings.model,
        description="Reads a synthetic document, extracts fields and routes it for review.",
        instruction=INSTRUCTION,
        tools=[tools.list_documents, tools.read_document, tools.extract_fields, tools.route_for_review],
    )

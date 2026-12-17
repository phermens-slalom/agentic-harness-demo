"""Container entrypoint for Agent Runtime: serves the runtime contract on 0.0.0.0:8080.

Contract (Google's "runtime contract" page): GET / answers 200 for health probes; POST /api/reasoning_engine
takes {"class_method", "input"} and returns {"output"}; POST /api/stream_reasoning_engine returns
newline-delimited JSON chunks. Only `query` and `stream_query` are implemented, matching the class_methods
declared in deployment/terraform/demo/main.tf.

Prompts and documents are never logged: the log line carries the method and the outcome only (the full
prompt and response logging decision is TODO(security)).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MAX_BODY_BYTES = 20_000
UNARY_PATH = "/api/reasoning_engine"
STREAM_PATH = "/api/stream_reasoning_engine"
UNARY_METHODS = {"query"}
STREAM_METHODS = {"stream_query"}

log = logging.getLogger("demo_agent")


class BadRequest(ValueError):
    """The request does not meet the contract."""


def handle(path: str, body: dict[str, Any], run: Callable[[str], str]) -> list[dict[str, Any]]:
    """Return the output chunks for one request. One chunk for `query`, and for `stream_query` too (the
    demo agent does not stream tokens)."""
    method = body.get("class_method")
    allowed = UNARY_METHODS if path == UNARY_PATH else STREAM_METHODS
    if method not in allowed:
        raise BadRequest(f"class_method must be one of {sorted(allowed)} for {path}")
    message = (body.get("input") or {}).get("message")
    if not isinstance(message, str) or not message.strip():
        raise BadRequest("input.message must be a non-empty string")
    return [{"output": run(message)}]


def run_agent(message: str) -> str:
    """Run the ADK agent once, in memory, and return its final text."""
    import agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    async def go() -> str:
        runner = InMemoryRunner(agent=agent.build_agent(), app_name="demo_document_agent")
        session = await runner.session_service.create_session(app_name="demo_document_agent", user_id="demo")
        text = ""
        async for event in runner.run_async(
            user_id="demo",
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text=message)]),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                text = "".join(p.text or "" for p in event.content.parts if not p.thought) or text
        return text

    return asyncio.run(go())


class Handler(BaseHTTPRequestHandler):
    run: Callable[[str], str] = staticmethod(run_agent)

    def _send(self, status: int, payload: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        self._send(200 if self.path == "/" else 404, b"ok" if self.path == "/" else b"", "text/plain")

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY_BYTES:
                raise BadRequest("body must be 1 to 20000 bytes")
            body = json.loads(self.rfile.read(length))
            if self.path not in (UNARY_PATH, STREAM_PATH) or not isinstance(body, dict):
                raise BadRequest("unknown path or body is not a JSON object")
            chunks = handle(self.path, body, self.run)
        except (BadRequest, json.JSONDecodeError, ValueError) as exc:
            log.info("rejected request: %s", type(exc).__name__)
            self._send(400, json.dumps({"error": str(exc)}).encode(), "application/json")
            return
        except Exception:  # the agent or model failed; do not echo details or content
            log.exception("agent run failed")
            self._send(500, json.dumps({"error": "agent run failed"}).encode(), "application/json")
            return
        data = (
            "\n".join(json.dumps(c) for c in chunks) + "\n"
            if self.path == STREAM_PATH
            else json.dumps(chunks[0])
        )
        self._send(
            200, data.encode(), "application/x-ndjson" if self.path == STREAM_PATH else "application/json"
        )
        log.info("served %s", body["class_method"])

    def log_message(self, format: str, *args: Any) -> None:
        """Silence the default access log: it would print request lines."""


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()  # the runtime contract requires 0.0.0.0


if __name__ == "__main__":
    main()

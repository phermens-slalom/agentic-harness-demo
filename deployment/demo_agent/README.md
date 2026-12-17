# Demo document agent (CP0)

A deliberately small [ADK](https://google.github.io/adk-docs/) agent for the CP0 demo environment. It reads a
synthetic document, extracts fields and recommends a review queue. It sends, approves and changes nothing.

| File | Role |
|---|---|
| `processing.py` | Deterministic read, extract and route logic. No model, network or secrets. |
| `tools.py` | The four model-facing tools: ADK-free wrappers over `processing.py` that never raise. |
| `agent.py` | The ADK agent and its prompt. |
| `config.py` | Model settings from the environment. Refuses a location outside `policy/residency.yaml` and any API key. |
| `server.py` | Serves Agent Runtime's container contract on port 8080 (`query` and `stream_query`). |
| `Dockerfile`, `requirements.txt` | What Agent Runtime builds. |
| `documents/` | Four synthetic documents. Every name, number and date is made up. |

The server accepts only the file name of a bundled document as `input.message` and builds the model prompt itself, so free
text, such as a pasted real document, is rejected and never reaches the model.

Routing is a demo rule: a complete document goes to `standard_review`, a total at or above 10,000.00 to
`finance_review`, and a document missing a required field to `manual_review`.

This source stays under `deployment/` and adds nothing to `app/`. The deterministic parts are tested in
`tests/deployment/demo_agent/`. The ADK agent and the container have **not** been run against Google Cloud; the
Terraform that deploys them is in [`../terraform/demo/`](../terraform/demo/).

# Smart Calendar — Hebrew AI Calendar Assistant

**Natural-language scheduling · LLM tool calling · Deterministic date reasoning · React + Python**

Smart Calendar is a personal calendar application that turns everyday Hebrew requests into structured calendar operations. It combines a conversational assistant with a visual calendar, rather than relying on a language model to store or invent event data.

## Why this project?

Scheduling is not just a text-generation problem: dates must be resolved correctly, ambiguous instructions require clarification, and changes must be reflected in persistent state. This project explores how to combine an LLM's language understanding with conventional software engineering to make those operations predictable.

## What it does

| Capability | Implementation |
| --- | --- |
| Natural-language scheduling | Hebrew requests can create and query events |
| Conversational calendar assistant | OpenAI function calling with recent conversation context |
| Calendar management | Visual monthly calendar, manual creation, editing and deletion |
| Temporal reasoning | Relative dates, explicit dates, weekdays and multi-day ranges |
| Graceful degradation | Rule-based creation and search when the LLM is unavailable |
| Persistent storage | SQLite with a dedicated repository layer |
| Tool interoperability | Local MCP interface sharing calendar tools |

### Example interactions

These are illustrative requests, not recorded model outputs.

| Hebrew input | Intended operation |
| --- | --- |
| תקבע פגישה מחר בשעה 10:00 | Create an event relative to today's date |
| מה יש לי החודש? | Retrieve events overlapping the relevant month |
| מתי יש לי פגישה? | Search by event title |
| מה יש לי ביום חמישי? | Search a specific upcoming weekday |
| מה יש לי בימי חמישי? | Search by recurring weekday filter |

## Architecture

```mermaid
flowchart TD
  A[React calendar and chat] --> B[Flask API]
  B --> C[LLM orchestration]
  B --> D[Deterministic parser]
  C --> E[Calendar tool layer]
  F[Local MCP client] --> E
  E --> G[Repository]
  D --> G
  B --> G
  G --> H[(SQLite)]
```

The LLM proposes structured tool calls; the Python application validates and executes them. SQLite is the source of truth, not the model's conversational memory.

## Technology stack

- **Frontend:** React, JavaScript, Vite, CSS.
- **Backend:** Python, Flask, Flask-CORS.
- **AI:** OpenAI API, function calling, structured tool schemas, prompt design.
- **Persistence:** SQLite, repository pattern, transaction management.
- **Integration:** Model Context Protocol (MCP), JSON-RPC over standard input/output.
- **Testing:** pytest, mocked model behavior, evaluation cases with optional live-model evaluation.
- **Deployment tooling:** Gunicorn, Linux service configuration and Nginx.

## Getting started

Use an isolated local development environment and synthetic calendar entries. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend
python app.py
```

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. The development proxy connects to the Flask application on port 5001.

The deterministic path works without an OpenAI key. To opt into LLM functionality, configure your own API key in the backend environment following the example configuration. Do not commit it. Live calls may incur charges and send request context to the API provider.

## Quality assurance

Run the offline suite from the repository root:

```bash
python -m pytest
```

The repository's previous QA report records **303 passed, 1 skipped**. This is a historical result, not a fresh test run or a model-accuracy score. Live evaluation is opt-in.

## Engineering documentation

- [System architecture](docs/ARCHITECTURE.md) — responsibilities and data flow.
- [AI and date reasoning](docs/AI_DESIGN.md) — tool orchestration, ambiguity and fallback.
- [Testing and evaluation](QA/README.md) — coverage, reproducibility and limitations.
- [Frontend](frontend/README.md) — user interactions and development.
- [Roadmap](docs/ROADMAP.md) — planned improvements and acceptance criteria.

## Scope and limitations

This is a standalone personal-calendar prototype, not a Google Calendar integration. The AI path depends on model availability and may misinterpret language; deterministic fallback supports a narrower set of commands. No current uptime, model accuracy, or production-readiness guarantee is claimed.

## Author

**Omer Bender** — Computer Science graduate | AI, Python and full-stack development.

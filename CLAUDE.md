# Smart Calendar | AI Engineering Guide

## 1. Engineering mission

Build a Hebrew-first, conversational calendar that converts natural-language intent into reliable, structured operations on persistent data.

This project is a hybrid AI system, not a chatbot wrapper. The LLM handles language interpretation and tool selection; deterministic Python code handles validation, temporal reasoning and persistence. Changes must preserve this separation.

## 2. System boundaries

| Layer | Source of truth | Ownership |
| --- | --- | --- |
| Interface | `frontend/src/` | React calendar, forms, chat and state synchronization |
| HTTP | `backend/app.py` | Request/response contracts and routing |
| AI orchestration | `backend/llm.py` | Prompt construction, model calls, context and tool loop |
| Tool contract | `backend/calendar_tools.py` | Supported operations and argument validation |
| Temporal reasoning | `backend/date_parser.py` | Deterministic Hebrew date and time semantics |
| Persistence | `backend/repository.py`, `backend/database.py` | SQLite event queries and transactional writes |
| Interoperability | `backend/mcp_server.py` | Local MCP adapter over the same tool layer |
| Verification | `QA/` | Integration, regression and model evaluation |

Keep business logic in its owning layer. Do not duplicate date logic in prompts, UI components or MCP handlers if it can be resolved by a shared deterministic function.

## 3. AI orchestration principles

- Treat the LLM as an interpreter and planner, never the source of truth for calendar records.
- Use structured tool schemas and a closed set of supported actions rather than interpreting arbitrary model text as an executable command.
- Supply an explicit reference date to model and deterministic paths. Keep their temporal semantics aligned.
- Validate tool arguments before persistence. Reject missing required fields, invalid values and inconsistent date ranges.
- Ground event-related answers in actual tool results. Do not present a proposed or failed mutation as successful.
- Preserve the bounded tool-call loop and recent conversation context. Do not introduce unbounded execution or retry behavior.
- On recognized model unavailability, retain the supported deterministic create/search flow. Be explicit about the narrower scope of fallback.
- Return clear Hebrew clarification when essential information is missing. The system should not guess an event identity, date or time.

## 4. Behavioral contracts

| Input or condition | Expected behavior |
| --- | --- |
| Tomorrow / מחר | Resolve relative to the supplied reference date |
| ביום חמישי | Resolve a single upcoming Thursday |
| בימי חמישי | Apply a weekday filter, not a single date |
| החודש | Query the whole relevant calendar month |
| מתי יש לי פגישה? | Search by title without an invented date filter |
| Multi-day event | Preserve and validate its full date range |
| Missing required date | Ask for clarification rather than creating an invented date |
| Multiple candidate events for a mutation | Resolve identity with the user before proceeding |
| Invalid tool arguments | Return a controlled error and preserve state |
| External model unavailable | Use supported fallback rather than claiming a successful AI operation |

These are engineering acceptance criteria. Prompt guidance is not proof of enforcement; verify behavior with tests. Where current behavior diverges from a contract, report the gap and add a regression test before claiming it is fixed.

## 5. Development workflow

1. Inspect the relevant implementation and existing tests before editing.
2. Identify the user-facing contract, affected component boundaries and failure modes.
3. Choose the smallest maintainable implementation consistent with the architecture.
4. Add focused tests for normal cases, edge cases and state integrity; avoid test cases that depend on the current wall-clock date.
5. Run relevant offline tests and frontend checks when applicable.
6. Review the diff for secrets, personal data, unintended state changes and documentation drift.
7. Report the exact changes, actual verification results, known limitations and any next action that needs approval.

Never rewrite unrelated code to satisfy a documentation task. Prefer small, reviewable commits.

## 6. AI evaluation and quality gates

For changes to language interpretation, evaluate separately:

- **Tool selection:** Did the assistant choose the intended operation?
- **Argument correctness:** Were dates, filters and identifiers interpreted correctly?
- **Clarification quality:** Did ambiguous or incomplete requests avoid unsupported assumptions?
- **State correctness:** Did the intended operation produce the expected persisted result?
- **Resilience:** Does the deterministic path remain usable without the external model?

Use synthetic examples and an injected reference date. Mock model responses in offline tests. Keep live evaluation opt-in because it sends requests to an external provider and may incur cost. Do not use personal calendar data.

The QA suite's historical result is documented in `QA/README.md`. Never equate offline test counts with live-model accuracy; report measured metrics only after an actual evaluation.

## 7. Local verification

From the repository root in an isolated development environment:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest
```

Frontend verification:

```bash
cd frontend
npm ci
npm run lint
npm run build
```

Use test databases for testing; never run mutation tests against an existing personal calendar. Do not run paid live evaluation, deploy, or change production infrastructure without explicit approval.

## 8. Data and operational safety

- Keep credentials, personal calendar entries, databases and runtime configuration out of commits and examples.
- Use synthetic data in documentation, screenshots and evaluations.
- Do not connect to a user's email or Google Calendar. External integrations are outside the current project's scope.
- Keep provider credentials server-side. Never disclose them in responses, logs or frontend bundles.
- Do not change deployment or access settings as part of an implementation task. Deployments require explicit approval.
- Before publishing documentation, verify claims against the actual repository and remove personal or production-specific details.

## 9. Communication and documentation

The application communicates with users in Hebrew. Use concise English for engineering documentation and public repository content. Explain tradeoffs and evidence, not generic role-playing instructions.

Keep the following documents aligned with the implementation:

- [README](README.md): project overview and setup.
- [Architecture](docs/ARCHITECTURE.md): responsibilities and data flow.
- [AI design](docs/AI_DESIGN.md): reasoning, tool contracts and limitations.
- [QA and evaluation](QA/README.md): test evidence and regression notes.
- [Roadmap](docs/ROADMAP.md): proposed improvements, not completed features.

Prioritize correctness and reproducibility over impressive but unsupported claims.

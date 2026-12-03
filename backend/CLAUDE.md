# Backend Engineering Guidelines

Follow the repository-level [engineering guide](../CLAUDE.md).

## Component contracts

- Keep HTTP handling in `app.py`, model orchestration in `llm.py`, validated operations in `calendar_tools.py`, date semantics in `date_parser.py`, and persistence in `repository.py`.
- Keep the local MCP adapter aligned with the existing shared tool contracts.
- Validate structured dates, times, ranges and identifiers before writes.
- Preserve deterministic create/search when the model is unavailable. Keep interpretation rules consistent across both paths.
- Handle expected errors explicitly; never describe a failed operation as successful.

## Verification

Add regression cases for changed tool schemas, ambiguous Hebrew requests, date boundaries and persisted state. Use isolated SQLite data and mocked model responses. Run relevant offline tests before claiming a fix. Live model evaluation requires explicit authorization.

Document behavior changes in the relevant AI, architecture or QA document. Preserve secrets and personal data.

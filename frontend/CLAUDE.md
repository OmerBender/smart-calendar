# Frontend Engineering Guidelines

Follow the repository-level [engineering guide](../CLAUDE.md).

## Interface principles

- Preserve the Hebrew-first experience, clear right-to-left layout and accessible controls.
- Keep visual calendar, event forms and conversational UI in separate components.
- Use the API client boundary instead of duplicating backend business rules.
- Refresh event state after successful changes. Show clear loading, empty and error states.
- Keep calendar date formatting consistent and distinguish single-day from multi-day events.
- Do not expose credentials or use real personal calendar entries in screenshots.

## Verification

Check the affected manual and chat-driven workflows on desktop and mobile. Validate keyboard interaction and readable Hebrew labels where relevant. Use the existing lint and build scripts; report actual results and untested scenarios.

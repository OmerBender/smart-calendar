# Project Roadmap

This document separates the current implementation from proposed work. Items below are not represented as completed features.

## Implemented in the repository

- Visual Hebrew calendar with manual event management and chat.
- LLM tool calling with a deterministic fallback.
- Relative/explicit date parsing, ranges, and calendar searches.
- SQLite persistence and repository abstraction.
- Local MCP adapter and automated QA/evaluation scaffolding.

## Proposed improvements

| Priority | Work item | Acceptance criteria |
| --- | --- | --- |
| P1 | Reproducible demo | Show a local session using synthetic events, with no credentials required for the deterministic flow |
| P1 | AI evaluation baseline | Publish a repeatable synthetic test set with separately reported tool-selection and argument accuracy |
| P1 | Mutation confirmation UX | Ambiguous requests cause clarification; define and test confirmation for sensitive calendar changes |
| P2 | Explicit timezone policy | Identical reference-date semantics across parser, model context and browser in tested timezone cases |
| P2 | CI automation | Offline tests and frontend build run on pull requests with visible results |
| P2 | Error and fallback UX | Consistent status message for model unavailability and supported fallback operations |
| P3 | Recurring events | Implement actual recurrence rules with exception handling and date-bound test cases |
| P3 | Accessibility and responsive testing | Validate keyboard navigation, right-to-left layout and desktop/mobile flows |

## Non-goals for the current prototype

External calendar synchronization, enterprise multi-tenancy and autonomous background scheduling are outside current verified scope. Any future integration requires a separate consent and data-handling design.

# QA and LLM Evaluation Guidelines

Follow the repository-level [engineering guide](../CLAUDE.md).

## Test design

- Test deterministic date parsing, tool contracts, API behavior and repository state independently.
- Freeze or inject the reference date; cover month boundaries, weekdays, ranges, missing values and ambiguous intent.
- For LLM orchestration, use controlled model responses to test tool selection, error handling and successful state changes.
- For MCP, verify the adapter uses the same calendar tool behavior.
- Use isolated temporary databases and synthetic examples. Never test against a user's real events.

## Quality gates

Run the offline test suite for relevant changes. Live evaluation is opt-in and may incur cost. Do not report live accuracy from mocked results or historical test counts.

Update [QA documentation](README.md) with the test commands, actual outcomes, regressions covered, skipped checks and unresolved limitations. Report failures accurately rather than altering assertions to hide them.

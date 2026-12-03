# AI Design — Language Understanding and Calendar Reasoning

## Problem

A fluent reply is insufficient for calendar management. The application must distinguish event creation from search, resolve relative dates using a reliable reference date, avoid fabricating required information, and keep its output tied to stored events.

## Hybrid approach

The application has two paths:

- **LLM path:** OpenAI function calling interprets Hebrew requests and proposes structured calendar operations. The server executes the selected supported operation and supplies its result to the model.
- **Deterministic path:** the Python parser handles supported create/search requests without an LLM key or during recognized service unavailability.

This separates flexible language understanding from authoritative state. The rule-based path is intentionally narrower; it is not advertised as feature-equivalent to the LLM.

## Orchestration

```mermaid
flowchart TD
  A[Hebrew request and reference date] --> B{LLM available?}
  B -->|Yes| C[Model selects operation]
  C --> D[Validate structured arguments]
  D --> E[Execute calendar operation]
  E --> F[Return result to model]
  F --> G[Compose Hebrew response]
  B -->|No| H[Deterministic interpretation]
  H --> I[Supported operation or clarification]
  G --> J[Calendar UI]
  I --> J
```

The model receives the current reference date with each request. The tool loop has a fixed round limit. Tool results inform the next model turn, and successful mutations are tracked to refresh the frontend. Tool errors can provide feedback for clarification.

## Calendar operation contracts

The shared layer supports creating, searching, listing monthly events, retrieving event details, updating and deleting events. Tools validate argument types and date/time formats rather than treating arbitrary generated text as a database operation.

Prompt instructions direct the assistant to clarify missing information and resolve an event's identity before ambiguous mutations. These instructions are behavioral guidance; they are not a formal guarantee that every model response is correct.

## Hebrew date semantics

| Phrase | Interpretation |
| --- | --- |
| מחר | Tomorrow relative to the reference date |
| מחרתיים | Two days after the reference date |
| בעוד שבועיים | Relative interval |
| ביום חמישי | A specific upcoming Thursday (today if Thursday) |
| בימי חמישי | A weekday search filter |
| החודש | The relevant whole calendar month |
| 15.09.2027 | Explicit Gregorian date |
| מ-01.10.2027 עד 05.10.2027 | Multi-day date range |

Title searches should not introduce an unrelated date filter. A named month without a year uses the relevant upcoming month convention. A date range must have a valid chronological order.

## Evaluation strategy

The repository includes deterministic evaluation cases built from a supplied reference date. A live-model harness checks tool selection and expected arguments, with a separate workflow on temporary calendar data. Offline tests exercise application and tool behavior; live model evaluation requires explicit opt-in.

## Known limits

- LLM output is probabilistic; schema checks do not prove the user's intent.
- The reference date is derived from the application environment; explicit timezone policies would improve predictable cross-timezone behavior.
- Chat history is bounded, so long conversations may lose context.
- Live-model quality, latency and per-request cost have not been benchmarked in this documentation.
- Recurring weekday search is not the same as creating a recurring-event series.

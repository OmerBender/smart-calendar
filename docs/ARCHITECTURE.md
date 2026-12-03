# System Architecture

## Design goals

Separate natural-language interpretation from application state; provide a usable calendar without requiring an external AI service; reuse calendar behavior across web and local tool interfaces; keep data persistence independent of the UI.

## Component responsibilities

| Component | Source | Responsibility |
| --- | --- | --- |
| Web UI | `frontend/src/App.jsx` and components | Calendar state, chat, forms and refresh after changes |
| HTTP layer | `backend/app.py` | Request handling, structured forms, chat routing and responses |
| AI orchestration | `backend/llm.py` | Model requests, structured tool calls and response generation |
| Deterministic reasoning | `backend/date_parser.py` | Dates, times, event text and calendar query parsing |
| Tool layer | `backend/calendar_tools.py` | Shared calendar operations and argument validation |
| Data access | `backend/repository.py` | Event persistence and search logic |
| Database | `backend/database.py` | SQLite initialization and transaction lifecycle |
| MCP adapter | `backend/mcp_server.py` | Local tool discovery and invocation via JSON-RPC |

## Request lifecycle

```mermaid
sequenceDiagram
  participant U as Calendar UI
  participant A as Flask API
  participant L as LLM orchestration
  participant T as Calendar tools
  participant R as Repository
  U->>A: Hebrew request
  alt AI available
    A->>L: Request and context
    L->>T: Structured tool arguments
    T->>R: Validated operation
    R-->>T: Event records
    T-->>L: Structured result
    L-->>A: Reply and action
  else AI unavailable
    A->>A: Rule-based interpretation
    A->>R: Supported operation
    R-->>A: Event records
  end
  A-->>U: Reply and calendar refresh signal
```

Manual event management uses structured forms and does not depend on the model. The MCP adapter reuses the tool layer rather than implementing a second calendar engine.

## Data model

An event has a stable identifier, title, optional description, start date, optional end date and time, and timestamps. Multi-day events are represented as date ranges rather than copied into separate daily records. The application supports queries by date, month, title and weekday; overlapping ranges matter in calendar views.

SQLite is appropriate for this personal application because it offers durable relational storage with minimal operational overhead. The repository layer isolates persistence, making a future storage migration easier but not automatic.

## Design decisions and tradeoffs

| Decision | Benefit | Tradeoff |
| --- | --- | --- |
| Tool calling over free-form generated data | Structured operations against actual state | Model intent selection can still be wrong |
| Rule-based fallback | Core workflows remain available | Reduced language flexibility |
| SQLite | Simple local operation and transactional writes | Not optimized for distributed multi-user workloads |
| Shared tool layer | Consistent operation semantics across AI and MCP | Contract changes need coordinated testing |
| Recent chat context | Supports follow-up requests | Context is bounded and not durable memory |

## Boundaries

The model does not directly operate the database. Application code owns validation, persistence and state changes. This is a personal-calendar prototype, not a claim of comprehensive enterprise security or multi-tenant isolation.

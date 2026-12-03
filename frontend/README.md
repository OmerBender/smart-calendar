# Smart Calendar Frontend

The React application provides a Hebrew calendar and conversational assistant in a single interface.

## User experience

- Browse a monthly calendar and select a day.
- View events that overlap a selected date.
- Create and edit events using structured forms.
- Submit Hebrew requests through a chat panel.
- Refresh displayed events after successful chat-driven mutations.

## Component organization

| File | Role |
| --- | --- |
| `src/App.jsx` | Calendar state, data loading and interaction coordination |
| `src/components/Calendar.jsx` | Calendar rendering and date selection |
| `src/components/EventModal.jsx` | Event form and editing workflow |
| `src/components/ChatBox.jsx` | Conversation interface and recent context |
| `src/api.js` | HTTP client boundary |
| `src/hebrewCalendar.js` | Hebrew labels and local date formatting |

The UI keeps the displayed calendar synchronized with backend state. Recent conversational context is passed to the backend for follow-up requests, while persistent event data remains server-managed.

## Development

Start the backend as described in the [project README](../README.md). Then:

```bash
npm ci
npm run dev
```

Vite proxies API requests to the local Flask development server.

```bash
npm run lint
npm run build
```

These are provided scripts, not claims that the latest lint or build run passed. The frontend uses JavaScript and React; a TypeScript migration is a possible future improvement.

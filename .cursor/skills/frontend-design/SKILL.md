# Frontend Design Skill

Goal:
Improve the visual quality and usability of the calendar app while preserving existing behavior.

Principles:
- Clean, modern, minimal UI
- Strong visual hierarchy
- Consistent spacing system
- Rounded cards and controls
- Subtle shadows only
- Avoid visual clutter
- Responsive design for desktop and mobile
- RTL-first layout
- Hebrew typography must remain readable
- Do not change backend behavior

Calendar:
- Make the current day visually distinct
- Improve event chips/cards
- Improve selected-day state
- Make multi-day events easy to understand
- Keep month navigation clear and compact

Chat:
- Modern chat bubbles
- Clear distinction between user and assistant
- Comfortable input area
- Good empty state
- Loading state must feel polished

Forms:
- Clear labels
- Consistent input heights
- Proper focus states
- Primary and secondary buttons must be visually distinct
- Validation errors must be easy to notice

Responsive:
- Must work well on iPhone-sized screens
- No horizontal scrolling
- Calendar cells must remain usable on mobile

Technical:
- Reuse existing components where possible
- Prefer CSS changes over unnecessary component rewrites
- Do not introduce a heavy UI library unless explicitly approved
- Preserve accessibility
- Run frontend build after changes


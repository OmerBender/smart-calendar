import { MONTH_LABELS, WEEKDAY_LABELS, toISODate } from "../hebrewCalendar.js";

function buildMonthGrid(year, month) {
  const firstOfMonth = new Date(year, month, 1);
  const startOffset = firstOfMonth.getDay(); // 0=Sunday
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  const cells = [];
  for (let i = 0; i < startOffset; i++) cells.push(null);
  for (let day = 1; day <= daysInMonth; day++) cells.push(new Date(year, month, day));
  while (cells.length % 7 !== 0) cells.push(null);
  return cells;
}

export default function Calendar({ year, month, events, onPrevMonth, onNextMonth, todayISO, selectedDate, onDayClick }) {
  const cells = buildMonthGrid(year, month);
  const eventsByDate = {};
  for (const ev of events) {
    const start = new Date(ev.date + "T00:00:00");
    const end = ev.end_date ? new Date(ev.end_date + "T00:00:00") : start;
    for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
      (eventsByDate[toISODate(d)] ||= []).push(ev);
    }
  }

  return (
    <div className="calendar">
      <div className="calendar-header">
        <button className="nav-btn" onClick={onPrevMonth} aria-label="חודש קודם">‹</button>
        <h2>{MONTH_LABELS[month]} {year}</h2>
        <button className="nav-btn" onClick={onNextMonth} aria-label="חודש הבא">›</button>
      </div>
      <div className="calendar-grid weekday-row">
        {WEEKDAY_LABELS.map((label) => (
          <div key={label} className="weekday-label">{label}</div>
        ))}
      </div>
      <div className="calendar-grid">
        {cells.map((date, idx) => {
          if (!date) return <div key={idx} className="day-cell empty" />;
          const iso = toISODate(date);
          const dayEvents = eventsByDate[iso] || [];
          const isToday = iso === todayISO;
          const isSelected = iso === selectedDate;
          return (
            <div
              key={idx}
              className={`day-cell${isToday ? " today" : ""}${isSelected ? " selected" : ""}${onDayClick ? " clickable" : ""}`}
              onClick={() => onDayClick?.(iso)}
              onKeyDown={
                onDayClick
                  ? (e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        onDayClick(iso);
                      }
                    }
                  : undefined
              }
              role={onDayClick ? "button" : undefined}
              tabIndex={onDayClick ? 0 : undefined}
            >
              <div className="day-number">{date.getDate()}</div>
              <div className="day-events">
                {dayEvents.slice(0, 3).map((ev) => {
                  const rangeStart = ev.date;
                  const rangeEnd = ev.end_date || ev.date;
                  const rangeClass = ev.end_date
                    ? ` range${iso === rangeStart ? " range-start" : iso === rangeEnd ? " range-end" : " range-mid"}`
                    : "";
                  return (
                  <div
                    key={ev.id}
                    className={`event-chip${rangeClass}`}
                    title={ev.end_date ? `${ev.title} (${ev.date} עד ${ev.end_date})` : ev.title}
                  >
                    {ev.time ? <span className="event-chip-time">{ev.time}</span> : null}
                    <span className="event-chip-title">{ev.title}</span>
                  </div>
                  );
                })}
                {dayEvents.length > 3 && (
                  <div className="event-chip more more-desktop">+{dayEvents.length - 3} עוד</div>
                )}
                {dayEvents.length > 1 && (
                  <div className="event-chip more more-mobile">+{dayEvents.length - 1} עוד</div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

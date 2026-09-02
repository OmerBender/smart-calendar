import { useEffect, useState, useCallback } from "react";
import Calendar from "./components/Calendar.jsx";
import ChatBox from "./components/ChatBox.jsx";
import EventModal from "./components/EventModal.jsx";
import { fetchEvents, deleteEvent, fetchHealth, login, logout } from "./api.js";
import { localTodayISO } from "./hebrewCalendar.js";
import "./App.css";

function eventOverlapsDate(ev, iso) {
  return ev.date <= iso && (ev.end_date || ev.date) >= iso;
}

export default function App() {
  const todayISO = localTodayISO();
  const [year, setYear] = useState(() => new Date().getFullYear());
  const [month, setMonth] = useState(() => new Date().getMonth());
  const [events, setEvents] = useState([]);
  const [loadError, setLoadError] = useState(null);
  const [selectedDate, setSelectedDate] = useState(null);
  const [authRequired, setAuthRequired] = useState(false);
  const [authenticated, setAuthenticated] = useState(true);
  const [password, setPassword] = useState("");
  const [loginError, setLoginError] = useState(null);

  const loadEvents = useCallback(() => {
    fetchEvents()
      .then((data) => {
        setEvents(data);
        setLoadError(null);
        setAuthenticated(true);
      })
      .catch((err) => {
        if (err.status === 401) {
          setAuthRequired(true);
          setAuthenticated(false);
          return;
        }
        setLoadError(err.message);
      });
  }, []);

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        setAuthRequired(Boolean(h.auth_required));
        setAuthenticated(h.authenticated !== false);
      })
      .catch(() => {});
    loadEvents();
  }, [loadEvents]);

  async function handleLogin(e) {
    e.preventDefault();
    setLoginError(null);
    try {
      await login(password);
      setPassword("");
      setAuthenticated(true);
      loadEvents();
    } catch (err) {
      setLoginError(err.message);
    }
  }

  async function handleLogout() {
    await logout().catch(() => {});
    setEvents([]);
    if (authRequired) setAuthenticated(false);
  }

  function handlePrevMonth() {
    if (month === 0) {
      setMonth(11);
      setYear((y) => y - 1);
    } else {
      setMonth((m) => m - 1);
    }
  }

  function handleNextMonth() {
    if (month === 11) {
      setMonth(0);
      setYear((y) => y + 1);
    } else {
      setMonth((m) => m + 1);
    }
  }

  const monthPrefix = `${year}-${String(month + 1).padStart(2, "0")}`;
  const monthStart = `${monthPrefix}-01`;
  const monthEnd = `${monthPrefix}-31`;
  const monthEvents = events.filter(
    (ev) => ev.date <= monthEnd && (ev.end_date || ev.date) >= monthStart
  );

  const upcoming = events
    .filter((ev) => (ev.end_date || ev.date) >= todayISO)
    .sort((a, b) => (a.date + (a.time || "")).localeCompare(b.date + (b.time || "")))
    .slice(0, 5);

  const dayEvents = selectedDate
    ? events.filter((ev) => eventOverlapsDate(ev, selectedDate))
    : [];

  return (
    <div className="app">
      {authRequired && !authenticated && (
        <div className="modal-backdrop">
          <form className="modal" onSubmit={handleLogin}>
            <h3>כניסה ליומן</h3>
            <label htmlFor="login-password">סיסמה</label>
            <input
              id="login-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoFocus
            />
            {loginError && <div className="preview error">{loginError}</div>}
            <div className="modal-actions">
              <button type="submit">כניסה</button>
            </div>
          </form>
        </div>
      )}

      <header className="app-header">
        <h1>היומן שלי</h1>
        <p className="app-header-subtitle">הכנסת אירועים וחיפוש בשפה טבעית</p>
        {authRequired && authenticated && (
          <button type="button" className="logout-btn" onClick={handleLogout}>
            יציאה
          </button>
        )}
      </header>

      <main className="app-main">
        <section className="calendar-section">
          {loadError && <div className="preview error">שגיאה בטעינת אירועים: {loadError}</div>}
          <Calendar
            year={year}
            month={month}
            events={monthEvents}
            onPrevMonth={handlePrevMonth}
            onNextMonth={handleNextMonth}
            todayISO={todayISO}
            selectedDate={selectedDate}
            onDayClick={setSelectedDate}
          />
        </section>

        <aside className="sidebar">
          <ChatBox
            onEventsChanged={loadEvents}
            onAuthRequired={() => {
              setAuthRequired(true);
              setAuthenticated(false);
            }}
          />

          <div className="upcoming">
            <h3>קרובים</h3>
            {upcoming.length === 0 && <p className="muted">אין אירועים קרובים</p>}
            <ul>
              {upcoming.map((ev) => (
                <li key={ev.id}>
                  <span className="upcoming-dot" aria-hidden="true" />
                  <div className="upcoming-body">
                    <span className="upcoming-date">
                      {ev.date}{ev.end_date ? ` – ${ev.end_date}` : ""}{ev.time ? ` · ${ev.time}` : ""}
                    </span>
                    <span className="upcoming-title">{ev.title}</span>
                  </div>
                  <button
                    className="delete-btn"
                    onClick={() => deleteEvent(ev.id).then(loadEvents)}
                    aria-label="מחק אירוע"
                  >
                    ✕
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </main>

      {selectedDate && (
        <EventModal
          date={selectedDate}
          events={dayEvents}
          onClose={() => setSelectedDate(null)}
          onSaved={loadEvents}
        />
      )}
    </div>
  );
}

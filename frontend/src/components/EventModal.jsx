import { useEffect, useState } from "react";
import { createEventManual, updateEvent, deleteEvent } from "../api.js";

function emptyForm(date) {
  return { title: "", endDate: "", time: "", date };
}

export default function EventModal({ date, events, onClose, onSaved }) {
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(() => emptyForm(date));
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setEditingId(null);
    setForm(emptyForm(date));
    setError(null);
  }, [date]);

  function resetForm() {
    setEditingId(null);
    setForm(emptyForm(date));
    setError(null);
  }

  function startEdit(ev) {
    setEditingId(ev.id);
    setForm({
      title: ev.title || "",
      date: ev.date,
      endDate: ev.end_date || "",
      time: ev.time || "",
    });
    setError(null);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (saving) return;
    setSaving(true);
    setError(null);
    const payload = {
      title: form.title,
      date: form.date,
      end_date: form.endDate || null,
      time: form.time || null,
    };
    try {
      if (editingId) {
        await updateEvent(editingId, payload);
      } else {
        await createEventManual(payload);
      }
      onSaved();
      resetForm();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id) {
    if (!window.confirm("למחוק את האירוע?")) return;
    setError(null);
    try {
      await deleteEvent(id);
      if (editingId === id) resetForm();
      onSaved();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal modal-day" onClick={(e) => e.stopPropagation()}>
        <h3>{date}</h3>

        {events.length === 0 ? (
          <p className="muted">אין אירועים ביום הזה</p>
        ) : (
          <ul className="day-event-list">
            {events.map((ev) => (
              <li key={ev.id} className={editingId === ev.id ? "editing" : ""}>
                <div className="day-event-main">
                  <span className="day-event-when">
                    {ev.time ? ev.time : "כל היום"}
                    {ev.end_date ? ` · עד ${ev.end_date}` : ""}
                  </span>
                  <span className="day-event-title">{ev.title}</span>
                </div>
                <div className="day-event-actions">
                  <button type="button" className="text-btn" onClick={() => startEdit(ev)}>
                    ערוך
                  </button>
                  <button
                    type="button"
                    className="text-btn danger"
                    onClick={() => handleDelete(ev.id)}
                  >
                    מחק
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}

        <form onSubmit={handleSubmit}>
          <h4 className="modal-form-title">
            {editingId ? "עריכת אירוע" : "אירוע חדש"}
          </h4>
          <label htmlFor="modal-title">כותרת</label>
          <input
            id="modal-title"
            type="text"
            placeholder="לדוגמה: פגישה עם רופא"
            value={form.title}
            onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
            autoFocus
          />

          <label htmlFor="modal-date">תאריך</label>
          <input
            id="modal-date"
            type="date"
            value={form.date}
            onChange={(e) => setForm((f) => ({ ...f, date: e.target.value }))}
            required
          />

          <label htmlFor="modal-end-date">עד תאריך (אופציונלי, לאירוע רב-ימים)</label>
          <input
            id="modal-end-date"
            type="date"
            value={form.endDate}
            min={form.date}
            onChange={(e) => setForm((f) => ({ ...f, endDate: e.target.value }))}
          />

          <label htmlFor="modal-time">שעה (אופציונלי)</label>
          <input
            id="modal-time"
            type="time"
            value={form.time}
            onChange={(e) => setForm((f) => ({ ...f, time: e.target.value }))}
          />

          {error && <div className="preview error">{error}</div>}

          <div className="modal-actions">
            {editingId ? (
              <button type="button" className="modal-cancel" onClick={resetForm}>
                ביטול עריכה
              </button>
            ) : (
              <button type="button" className="modal-cancel" onClick={onClose}>
                סגור
              </button>
            )}
            <button type="submit" disabled={saving}>
              {saving ? "שומר..." : editingId ? "שמור שינויים" : "הוסף אירוע"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

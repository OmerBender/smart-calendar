import { useState, useRef, useEffect } from "react";
import { sendChat } from "../api.js";

const WELCOME = {
  role: "bot",
  text:
    "היי! אפשר לכתוב לי בשפה חופשית - למשל \"פגישה עם רופא מחר בשעה 15:00\", " +
    "\"חופשה מ-01-09-2026 עד 15-09-2026\", או \"מה יש לי בחודש מרץ 2027\".",
};

// כמה הודעות אחרונות נשלחות לשרת כהקשר לשיחה
const HISTORY_LIMIT = 10;

export default function ChatBox({ onEventsChanged, onAuthRequired }) {
  const [messages, setMessages] = useState([WELCOME]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSubmit(e) {
    e.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setText("");
    setSending(true);

    try {
      // ההיסטוריה היא מה שמאפשר לשאלת המשך כמו "תעביר אותה לשעה 16:00"
      // להתפרש נכון. נשלחות רק ההודעות האחרונות כדי לא לנפח את הבקשה.
      const history = messages
        .filter((m) => !m.isError)
        .slice(-HISTORY_LIMIT)
        .map((m) => ({
          role: m.role === "user" ? "user" : "assistant",
          content: m.text,
        }));
      const res = await sendChat(trimmed, history);
      setMessages((prev) => [...prev, { role: "bot", text: res.reply }]);
      if (["create", "update", "delete"].includes(res.action)) {
        onEventsChanged?.();
      }
    } catch (err) {
      if (err.status === 401) {
        onAuthRequired?.();
      }
      setMessages((prev) => [...prev, { role: "bot", text: err.message, isError: true }]);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="chat-box">
      <h3>עוזר</h3>
      <div className="chat-messages">
        {messages.map((m, i) => (
          <div key={i} className={`chat-bubble ${m.role}${m.isError ? " error" : ""}`}>
            {m.text.split("\n").map((line, j) => (
              <div key={j}>{line}</div>
            ))}
          </div>
        ))}
        {sending && (
          <div className="chat-bubble bot chat-typing" aria-live="polite">
            <span className="typing-dots" aria-hidden="true">
              <span /><span /><span />
            </span>
            כותב
          </div>
        )}
        <div ref={bottomRef} />
      </div>
      <form className="chat-composer" onSubmit={handleSubmit}>
        <input
          type="text"
          placeholder='שאלה ליומן, למשל "מה יש לי מחר?"'
          value={text}
          onChange={(e) => setText(e.target.value)}
          disabled={sending}
        />
        <button type="submit" className="chat-send" disabled={!text.trim() || sending} aria-label="שלח">
          ↑
        </button>
      </form>
    </div>
  );
}

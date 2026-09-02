const BASE_URL = "/api";

function request(path, options = {}) {
  return fetch(`${BASE_URL}${path}`, {
    credentials: "include",
    ...options,
  });
}

async function handle(res) {
  if (res.status === 401) {
    const err = new Error("נדרשת הזדהות");
    err.status = 401;
    throw err;
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || body.reply || "שגיאה בשרת");
  }
  if (res.status === 204) return null;
  return res.json();
}

function postJson(path, body) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then(handle);
}

export function fetchHealth() {
  return request("/health").then(handle);
}

export function login(password) {
  return postJson("/login", { password });
}

export function logout() {
  return postJson("/logout", {});
}

export function fetchEvents() {
  return request("/events").then(handle);
}

export async function sendChat(text, history = []) {
  const res = await request("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, history }),
  });
  const body = await res.json().catch(() => ({}));
  if (res.status === 401) {
    const err = new Error("נדרשת הזדהות");
    err.status = 401;
    throw err;
  }
  if (!res.ok) {
    throw new Error(body.reply || body.error || "שגיאה בשרת");
  }
  return body;
}

export function createEventManual({ title, date, end_date, time }) {
  return postJson("/events/manual", { title, date, end_date, time });
}

export function updateEvent(id, { title, date, end_date, time }) {
  return request(`/events/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, date, end_date, time }),
  }).then(handle);
}

export function deleteEvent(id) {
  return request(`/events/${id}`, { method: "DELETE" }).then(handle);
}

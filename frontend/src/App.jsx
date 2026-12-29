import { useCallback, useEffect, useState } from "react";
import "./index.css";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const HOURS = Array.from({ length: 16 }, (_, i) => i + 6); // 6AM – 10PM
const QR = new URLSearchParams(window.location.search).get("qr");

const pad = (n) => String(n).padStart(2, "0");

function toISO(d) {
  const off = -d.getTimezoneOffset();
  const a = Math.abs(off);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00:00${off < 0 ? "-" : "+"}${pad(Math.floor(a / 60))}:${pad(a % 60)}`;
}

const icon = (name = "") =>
  name.toLowerCase().includes("court") ? "🏸" :
  name.toLowerCase().includes("room") ? "🏛️" : "📍";

const PARTS = [
  ["Morning", 6, 12],
  ["Afternoon", 12, 17],
  ["Evening", 17, 22],
];

const fmt = (d, o) => d.toLocaleString("en-IN", o);

export default function App() {
  const [token, setToken] = useState(localStorage.getItem("token"));
  const [toast, setToast] = useState(null);
  const [resources, setResources] = useState([]);
  const [rid, setRid] = useState(null);
  const [day, setDay] = useState(0);
  const [taken, setTaken] = useState([]);
  const [mine, setMine] = useState([]);
  const [busy, setBusy] = useState(false);
  const [userEmail, setUserEmail] = useState("");
  const [aiMessage, setAiMessage] = useState("");
  const [aiSuggestion, setAiSuggestion] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);

  const say = (text, bad = false) => {
    setToast({ text, bad });
    setTimeout(() => setToast(null), 3500);
  };

  const logout = () => {
    localStorage.removeItem("token");
    setToken(null);
  };

  const api = useCallback(
    async (path, method = "GET", body) => {
      const res = await fetch(API + path, {
        method,
        headers: {
          "Content-Type": "application/json",
          ...(token && { Authorization: `Bearer ${token}` }),
        },
        body: body && JSON.stringify(body),
      }).catch(() => {
        throw new Error("Cannot reach the server");
      });

      const data = await res.json().catch(() => ({}));
      if (res.status === 401 && token) logout();
      if (!res.ok)
        throw new Error(
          typeof data.detail === "string" ? data.detail : "Something went wrong"
        );
      return data;
    },
    [token]
  );

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const list = await api("/resources");
      setResources(list);
      const id = rid ?? list[0]?.id;
      if (rid === null) {
        setRid(id);
        return;
      }
      setTaken(await api(`/resources/${id}/bookings`));
      setMine(await api("/me/bookings"));
    } catch (e) {
      say(e.message, true);
    }
  }, [api, rid, token]);

  useEffect(() => {
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, [load]);

  const act = async (fn, okMsg) => {
    setBusy(true);
    try {
      await fn();
      say(okMsg);
    } catch (e) {
      say(e.message, true);
    }
    await load();
    setBusy(false);
  };

  async function auth(e) {
    e.preventDefault();
    const form = new FormData(e.target);
    const path = e.nativeEvent.submitter.value;
    const email = form.get("email");
    try {
      const data = await api(path, "POST", {
        email,
        password: form.get("password"),
      });
      localStorage.setItem("token", data.token);
      setToken(data.token);
      setUserEmail(email);
    } catch (err) {
      say(err.message, true);
    }
  }
  // ---------- AI TYPE-TO-BOOK ----------
async function askAI() {
  if (!aiMessage.trim()) {
    say("Please describe your booking");
    return;
  }

  setAiLoading(true);
  setAiSuggestion(null);

  try {
    const result = await api("/ai/parse-booking", "POST", {
      message: aiMessage,
    });

    if (result.needs_clarification) {
      say(result.message || "Please provide more details", true);
      return;
    }

    setAiSuggestion(result);
  } catch (e) {
    say(e.message, true);
  } finally {
    setAiLoading(false);
  }
}

// Confirm AI-suggested booking
async function confirmAIBooking() {
  if (!aiSuggestion) return;

  await act(
    () =>
      api("/bookings", "POST", {
        resource_id: aiSuggestion.resource_id,
        start: aiSuggestion.start,
      }),
    "AI booking confirmed!"
  );

  setAiSuggestion(null);
  setAiMessage("");
}
  // ---------- LOGIN ----------
  if (!token) {
    return (
      <div className="phone">
        <div className="screen">
          <div className="header purple">
            <div className="logo">
              <span className="globe">🏸</span>
              <span>SLOTSURE</span>
            </div>
            <div className="header-icons">
              <span>👤</span>
              <span>☰</span>
            </div>
            <h2 className="welcome">Welcome</h2>
            <p className="sub">Book courts & rooms easily</p>
          </div>

          <div className="content">
            {/* AI TYPE-TO-BOOK */}
{/* AI SEARCH BAR */}
<div className="ai-search">
  <span className="ai-icon">✨</span>

  <input
    type="text"
    value={aiMessage}
    onChange={(e) => setAiMessage(e.target.value)}
    onKeyDown={(e) => {
      if (e.key === "Enter") askAI();
    }}
    placeholder="Ask SlotSure... e.g. Book badminton tomorrow at 6 PM"
  />

  <button
    className="ai-search-btn"
    onClick={askAI}
    disabled={aiLoading || busy}
  >
    {aiLoading ? "..." : "➜"}
  </button>
</div>

{aiSuggestion && (
  <div className="ai-suggestion">
    <h4>✨ Booking Suggestion</h4>
    <p>{aiSuggestion.resource_name}</p>
    <p>{new Date(aiSuggestion.start).toLocaleString()}</p>
    <p>{aiSuggestion.message}</p>

    <button
      className="primary"
      onClick={confirmAIBooking}
      disabled={busy}
    >
      Confirm Booking
    </button>

    <button
      className="secondary"
      onClick={() => setAiSuggestion(null)}
    >
      Edit Request
    </button>
  </div>
)}
</div>
            <form onSubmit={auth} className="auth-form">
              <input
                name="email"
                type="email"
                placeholder="you@college.edu"
                required
              />
              <input
                name="password"
                type="password"
                minLength="8"
                placeholder="Password (8+ characters)"
                required
              />
              <button type="submit" value="/login" className="primary">
                Log in
              </button>
              <button type="submit" value="/register" className="secondary">
                Create account
              </button>
            </form>
          </div>

          {toast && (
            <div className={`toast ${toast.bad ? "bad" : ""}`}>{toast.text}</div>
          )}
          </div> 
   );
  }

  // ---------- MAIN APP ----------
  const date = new Date();
  date.setDate(date.getDate() + day);

  const busyAt = new Set(taken.map((t) => new Date(t.start).getTime()));

  const upcoming = mine
    .filter(
      (b) =>
        ["booked", "checked_in"].includes(b.status) &&
        new Date(b.start).getTime() + 3600000 > Date.now()
    )
    .sort((a, b) => new Date(a.start) - new Date(b.start));

  const openCount = HOURS.filter((h) => {
    const s = new Date(date);
    s.setHours(h, 0, 0, 0);
    return s.getTime() + 3600000 > Date.now() && !busyAt.has(s.getTime());
  }).length;

  return (
    <div className="phone">
      <div className="screen">
        {/* HEADER */}
        <div className="header purple">
          <div className="logo">
            <span className="globe">🏸</span>
            <span>SLOTSURE</span>
          </div>
          <div className="header-icons">
            <span onClick={logout} style={{ cursor: "pointer" }}>👤</span>
            <span>☰</span>
          </div>

          <h2 className="welcome">
            {userEmail ? userEmail.split("@")[0] : "Student"}
          </h2>
          <p className="sub">
            {openCount} free slots · {upcoming.length}/3 bookings
          </p>
        </div>

        {/* CONTENT */}
        <div className="content">
          {/* Resource tabs */}
          <div className="section-title">Choose space</div>
          <div className="pill-row">
            {resources.map((r) => (
              <button
                key={r.id}
                className={`pill ${r.id === rid ? "active" : ""}`}
                onClick={() => {
                  setTaken([]);
                  setRid(r.id);
                }}
              >
                {icon(r.name)} {r.name}
              </button>
            ))}
          </div>

          {/* Day tabs */}
          <div className="section-title">Select day</div>
          <div className="pill-row">
            {[0, 1, 2, 3, 4, 5, 6].map((i) => {
              const d = new Date();
              d.setDate(d.getDate() + i);
              return (
                <button
                  key={i}
                  className={`pill ${i === day ? "active" : ""}`}
                  onClick={() => setDay(i)}
                >
                  {fmt(d, { weekday: "short", day: "numeric" })}
                </button>
              );
            })}
          </div>

          {/* Legend */}
          <div className="legend">
            <span><i className="dot free"></i> Free</span>
            <span><i className="dot taken"></i> Taken</span>
          </div>

          {/* Time slots */}
          {PARTS.map(([label, from, to]) => (
            <div key={label} className="time-block">
              <div className="section-title">{label}</div>
              <div className="slot-grid">
                {HOURS.filter((h) => h >= from && h < to).map((h) => {
                  const start = new Date(date);
                  start.setHours(h, 0, 0, 0);
                  const isTaken = busyAt.has(start.getTime());
                  const past = start.getTime() + 3600000 <= Date.now();
                  const disabled = busy || isTaken || past;

                  return (
                    <button
                      key={h}
                      className={`slot ${isTaken || past ? "taken" : "free"}`}
                      disabled={disabled}
                      onClick={() =>
                        act(
                          () =>
                            api("/bookings", "POST", {
                              resource_id: rid,
                              start: toISO(start),
                            }),
                          "Slot booked!"
                        )
                      }
                    >
                      <strong>{fmt(start, { hour: "numeric" })}</strong>
                      <small>{isTaken ? "Taken" : past ? "Over" : "Free"}</small>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}

          {/* My Bookings */}
          <div className="section-title" style={{ marginTop: 28 }}>
            My Bookings
          </div>

          {upcoming.length === 0 && (
            <div className="empty-card">
              No upcoming bookings.<br />Tap a free slot above.
            </div>
          )}

          {upcoming.map((b) => {
            const resName =
              resources.find((r) => r.id === b.resource_id)?.name || "Unknown";
            return (
              <div key={b.id} className="booking-card">
                <div className="booking-top">
                  <div>
                    <div className="booking-title">
                      {icon(resName)} {resName}
                    </div>
                    <div className="booking-time">
                      {fmt(new Date(b.start), {
                        weekday: "short",
                        day: "numeric",
                        month: "short",
                        hour: "numeric",
                      })}
                    </div>
                  </div>
                  {b.status === "checked_in" && (
                    <span className="badge green">✓ Checked in</span>
                  )}
                </div>

                {b.status !== "checked_in" && (
                  <div className="booking-actions">
                    <button
                      className="primary small"
                      onClick={() => {
                        const code =
                          QR ||
                          window.prompt(
                            "Enter the code under the QR at the venue"
                          );
                        if (code)
                          act(
                            () =>
                              api(
                                `/bookings/${b.id}/checkin?qr_code=${encodeURIComponent(
                                  code
                                )}`,
                                "POST"
                              ),
                            "Checked in!"
                          );
                      }}
                    >
                      Check in
                    </button>
                    <button
                      className="secondary small"
                      onClick={() =>
                        act(
                          () => api(`/bookings/${b.id}`, "DELETE"),
                          "Cancelled"
                        )
                      }
                    >
                      Cancel
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {toast && (
          <div className={`toast ${toast.bad ? "bad" : ""}`}>{toast.text}</div>
        )}
      </div>
    </div>
  );
}
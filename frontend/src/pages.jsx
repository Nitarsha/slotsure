import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, Dumbbell, BookOpen, FlaskConical, Music, MapPin, Users, Star, Heart, Search, Sparkles, CalendarPlus, Share2, Moon, Sun, Monitor } from "lucide-react";
import { fmt, toISO, addToCalendar } from "./util";

const ART = { Sports: [Dumbbell, "from-lime to-leaf"], Study: [BookOpen, "from-emerald-300 to-teal-500"], Labs: [FlaskConical, "from-cyan-300 to-emerald-500"], Culture: [Music, "from-yellow-200 to-lime"], Other: [MapPin, "from-lime to-emerald-400"] };
const QR = new URLSearchParams(window.location.search).get("qr");
const isUpcoming = (b) => ["booked", "checked_in"].includes(b.status) && +new Date(b.start) + 3600000 > Date.now();

function Modal({ children, close }) {
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={close} className="fixed inset-0 z-40 flex items-end justify-center bg-black/60 backdrop-blur-sm sm:items-center">
      <motion.div initial={{ y: 80 }} animate={{ y: 0 }} exit={{ y: 80 }} onClick={(e) => e.stopPropagation()} className="max-h-[92vh] w-full max-w-md space-y-4 overflow-auto rounded-t-3xl bg-card p-6 sm:rounded-3xl">{children}</motion.div>
    </motion.div>
  );
}

export function Explore({ user, venues, mine, api, say, open }) {
  const [q, setQ] = useState(""), [cat, setCat] = useState("All"), [sort, setSort] = useState("popular");
  const [favs, setFavs] = useState(() => JSON.parse(localStorage.getItem("favs") || "[]"));
  const [ask, setAsk] = useState(""), [thinking, setThinking] = useState(false);
  const fav = (id) => { const next = favs.includes(id) ? favs.filter((x) => x !== id) : [...favs, id]; setFavs(next); localStorage.setItem("favs", JSON.stringify(next)); };

  async function askAI(e) {
    e.preventDefault();
    if (!ask.trim()) return say("Describe your booking first", true);
    setThinking(true);
    try {
      const r = await api("/ai/parse-booking", "POST", { message: ask });
      const v = venues.find((x) => x.id === r.resource_id);
      if (r.needs_clarification || !v) say(r.message || "Please add the venue, day and time", true);
      else open(v, r.start);
    } catch (err) { say(err.message, true); }
    setThinking(false);
  }

  const cats = ["All", "Favourites", ...new Set(venues.map((v) => v.category))];
  const list = venues
    .filter((v) => (cat === "All" || (cat === "Favourites" ? favs.includes(v.id) : v.category === cat)) && `${v.name} ${v.location}`.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => sort === "price" ? a.price - b.price : sort === "rating" ? (b.rating || 0) - (a.rating || 0) : a.id - b.id);

  return (
    <div className="space-y-8">
      <section className="rounded-[2rem] bg-gradient-to-br from-lime to-leaf p-6 text-ink lg:p-10">
        <p className="font-semibold">Hello, {user.email.split("@")[0]}</p>
        <h1 className="mt-1 text-3xl font-extrabold lg:text-5xl">Where do you want to be today?</h1>
        <form onSubmit={askAI} className="mt-6 flex flex-col gap-2 rounded-2xl bg-white p-2 sm:flex-row">
          <div className="flex flex-1 items-center gap-2 px-3"><Sparkles className="size-5 text-leaf" />
            <input value={ask} onChange={(e) => setAsk(e.target.value)} aria-label="Type to book" placeholder="Try: badminton tomorrow at 6 PM" className="!border-0 !bg-white text-ink" /></div>
          <button className="btn" disabled={thinking}>{thinking ? "Reading" : "Book with AI"}</button>
        </form>
        <p className="mt-3 text-sm font-semibold">{venues.length} venues · {mine.filter(isUpcoming).length}/3 active bookings</p>
      </section>

      <div className="flex flex-col gap-3 md:flex-row">
        <label className="relative flex-1"><Search className="absolute left-4 top-3.5 size-5 text-muted" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search venues or locations" className="!pl-12" /></label>
        <select value={sort} onChange={(e) => setSort(e.target.value)} className="md:!w-52" aria-label="Sort"><option value="popular">Recommended</option><option value="price">Lowest price</option><option value="rating">Top rated</option></select>
      </div>
      <div className="flex gap-2 overflow-x-auto pb-1">{cats.map((c) => <button key={c} onClick={() => setCat(c)} className={c === cat ? "btn shrink-0 !py-2.5" : "ghost shrink-0"}>{c}</button>)}</div>

      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
        {list.map((v, i) => { const [Icon, grad] = ART[v.category] || ART.Other; return (
          <motion.article key={v.id} initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }} whileHover={{ y: -6 }} className="panel group overflow-hidden !p-0">
            <div className={`relative grid h-36 place-items-center bg-gradient-to-br ${grad}`}>
              <Icon className="size-16 text-ink transition duration-300 group-hover:scale-125 group-hover:-rotate-6" />
              <button aria-label="Favourite" onClick={() => fav(v.id)} className="absolute right-3 top-3 rounded-full bg-white p-2 text-ink"><Heart className={`size-4 ${favs.includes(v.id) ? "fill-red-500 text-red-500" : ""}`} /></button>
            </div>
            <div className="space-y-2 p-5">
              <div className="flex justify-between gap-2"><h3 className="font-bold">{v.name}</h3><span className="flex items-center gap-1 text-sm"><Star className="size-4 fill-leaf text-leaf" />{v.rating ?? "New"}</span></div>
              <p className="flex flex-wrap items-center gap-x-3 text-sm text-muted"><span className="flex items-center gap-1"><MapPin className="size-4" />{v.location || "Campus"}</span>{v.capacity && <span className="flex items-center gap-1"><Users className="size-4" />{v.capacity}</span>}</p>
              <div className="flex items-center justify-between pt-2"><b>{v.price} <small className="font-medium text-muted">credits / hour</small></b><button className="btn !py-2" onClick={() => open(v)}>View slots</button></div>
            </div>
          </motion.article>); })}
      </div>
      {!list.length && <p className="panel text-center text-muted">No venues match. Try another filter.</p>}
    </div>
  );
}

export function Venue({ venue: v, back, api, act, say, wallet, alerts, go }) {
  const preset = v.preset ? new Date(v.preset) : null;
  const offset = preset ? Math.max(0, Math.round((new Date(preset).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 86400000)) : 0;
  const [day, setDay] = useState(offset), [pick, setPick] = useState(preset), [taken, setTaken] = useState(null);
  const [shut, setShut] = useState(new Set());
  const [reviews, setReviews] = useState([]), [pay, setPay] = useState(false), [busy, setBusy] = useState(false), [stars, setStars] = useState(5);
  const load = useCallback(() => Promise.all([api(`/resources/${v.id}/bookings`), api(`/resources/${v.id}/reviews`)])
    .then(([t, r]) => { setTaken(new Set(t.map((x) => +new Date(x.start)))); setShut(new Set(t.filter((x) => x.status === "blocked").map((x) => +new Date(x.start)))); setReviews(r); }).catch((e) => say(e.message, true)), [api, v.id]);
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, [load]);

  async function confirm() {
    setBusy(true);
    const ok = await act(() => api("/bookings", "POST", { resource_id: v.id, start: toISO(pick) }), "Booking confirmed. Your pass is ready.");
    setBusy(false); setPay(false); setPick(null); load();
    if (ok) go("bookings");
  }
  const date = new Date(); date.setDate(date.getDate() + day);

  return (
    <div className="space-y-6">
      <button className="ghost" onClick={back}><ArrowLeft className="size-4" />All venues</button>
      <div><h1 className="text-3xl font-extrabold">{v.name}</h1><p className="text-muted">{v.location} · {v.description}</p></div>
      <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
        <section className="panel space-y-5">
          <div className="flex gap-2 overflow-x-auto pb-1">{[0, 1, 2, 3, 4, 5, 6].map((i) => { const d = new Date(); d.setDate(d.getDate() + i); return (
            <button key={i} onClick={() => { setDay(i); setPick(null); }} className={`min-w-16 rounded-2xl border border-line px-3 py-2 ${i === day ? "!border-lime bg-lime text-ink" : ""}`}>
              <small className="block">{d.toLocaleDateString("en-IN", { weekday: "short" })}</small><b className="text-lg">{d.getDate()}</b></button>); })}</div>
          <div className="flex gap-4 text-xs text-muted"><span>■ Available</span><span className="text-leaf">■ Selected</span><span className="line-through">Taken</span></div>
          {!taken ? <div className="h-48 animate-pulse rounded-2xl bg-line" /> : (
            <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">{Array.from({ length: 16 }, (_, i) => {
              const s = new Date(date); s.setHours(i + 6, 0, 0, 0);
              const isTaken = taken.has(+s), past = +s + 3600000 <= Date.now(), on = pick && +pick === +s;
              const waiting = alerts.some((a) => a.resource_id === v.id && +new Date(a.start) === +s);
              return (
                <motion.button whileTap={{ scale: 0.92 }} key={i} disabled={past || shut.has(+s)} onClick={() => isTaken ? act(() => api("/alerts", "POST", { resource_id: v.id, start: toISO(s) }), "We will notify you here if it frees up") : setPick(s)}
                  className={`rounded-2xl border py-3 transition ${on ? "border-lime bg-lime text-ink shadow-lg" : isTaken ? "border-dashed border-line text-muted" : "border-leaf/50 hover:bg-leaf/15"}`}>
                  <b className={isTaken ? "line-through" : ""}>{s.toLocaleTimeString("en-IN", { hour: "numeric" })}</b>
                  <small className="block text-[11px]">{past || shut.has(+s) ? "Closed" : isTaken ? (waiting ? "Alert set" : "Notify me") : "Available"}</small>
                </motion.button>); })}</div>)}
        </section>
        <aside className="panel h-fit space-y-3 lg:sticky lg:top-24">
          <h3 className="font-extrabold">Booking summary</h3>
          <p className="text-muted">{pick ? fmt(pick) : "Select a time slot"}</p>
          <div className="flex justify-between"><span>1 hour</span><b>{v.price} credits</b></div>
          <div className="flex justify-between border-t border-line pt-3"><span>Balance</span><b>{wallet.balance}</b></div>
          <button className="btn w-full" disabled={!pick} onClick={() => setPay(true)}>Proceed to pay</button>
          <p className="text-xs text-muted">Full refund up to 1 hour before; half after that. A no-show forfeits the credits.</p>
        </aside>
      </div>
      <section className="panel space-y-3">
        <h3 className="font-extrabold">Reviews ({reviews.length})</h3>
        <form className="flex flex-col gap-2 sm:flex-row" onSubmit={async (e) => { e.preventDefault(); const f = e.target; if (await act(() => api(`/resources/${v.id}/reviews`, "POST", { rating: stars, comment: f.comment.value }), "Thanks for the review")) { f.reset(); load(); } }}>
          <div className="flex items-center">{[1, 2, 3, 4, 5].map((n) => <button type="button" key={n} aria-label={`${n} stars`} onClick={() => setStars(n)}><Star className={`size-6 ${n <= stars ? "fill-leaf text-leaf" : "text-muted"}`} /></button>)}</div>
          <input name="comment" maxLength="200" placeholder="How was it? (after check-in)" /><button className="btn">Post</button>
        </form>
        {reviews.map((r, i) => <p key={i} className="border-t border-line pt-3"><b>{r.rating}/5</b> {r.comment}</p>)}
      </section>
      <AnimatePresence>{pay && (
        <Modal close={() => !busy && setPay(false)}>
          <h2 className="text-2xl font-extrabold">Pay with campus credits</h2>
          <p>{v.name}<br /><span className="text-muted">{fmt(pick)}</span></p>
          <div className="rounded-2xl bg-bg p-4">
            <div className="flex justify-between"><span>Balance</span><b>{wallet.balance}</b></div>
            <div className="flex justify-between"><span>This booking</span><b>-{v.price}</b></div>
            <div className="flex justify-between border-t border-line pt-2"><span>After payment</span><b>{wallet.balance - v.price}</b></div>
          </div>
          <p className="text-xs text-muted">Demo credits only. No real money is involved.</p>
          {wallet.balance < v.price ? <button className="btn w-full" onClick={() => go("wallet")}>Add credits</button>
            : <button className="btn w-full" disabled={busy} onClick={confirm}>{busy ? "Processing" : `Pay ${v.price} and confirm`}</button>}
        </Modal>)}</AnimatePresence>
    </div>
  );
}

export function Bookings({ mine, venues, api, act, say, open }) {
  const [view, setView] = useState("upcoming"), [sheet, setSheet] = useState(null);
  const name = (id) => venues.find((v) => v.id === id)?.name || "Venue";
  const list = mine.filter((b) => view === "upcoming" ? isUpcoming(b) : view === "cancelled" ? b.status === "cancelled" : !isUpcoming(b) && b.status !== "cancelled");
  if (view === "upcoming") list.sort((a, b) => new Date(a.start) - new Date(b.start));
  async function share(b) {
    const text = `Join me at ${name(b.resource_id)} on ${fmt(b.start)}`;
    try { if (navigator.share) await navigator.share({ text }); else { await navigator.clipboard.writeText(text); say("Invite copied"); } } catch { /* share sheet closed */ }
  }
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-extrabold">My bookings</h1>
      <div className="flex gap-2">{["upcoming", "past", "cancelled"].map((t) => <button key={t} onClick={() => setView(t)} className={`capitalize ${t === view ? "btn !py-2.5" : "ghost"}`}>{t}</button>)}</div>
      <div className="grid gap-4 md:grid-cols-2">{list.map((b) => { const canIn = Date.now() >= +new Date(b.start) - 300000; return (
        <motion.div layout key={b.id} className="panel relative overflow-hidden">
          <i className="absolute inset-y-0 left-0 w-2 bg-gradient-to-b from-lime to-leaf" />
          <div className="flex justify-between gap-2"><div><b className="text-lg">{name(b.resource_id)}</b><p className="text-muted">{fmt(b.start)}</p><small className="text-muted">Pass SS-{String(b.id).padStart(5, "0")}</small></div>
            <span className="h-fit rounded-full bg-lime px-3 py-1 text-xs font-bold capitalize text-ink">{b.status.replace("_", " ")}</span></div>
          {isUpcoming(b) && <div className="mt-4 flex flex-wrap gap-2 border-t border-dashed border-line pt-4">
            {b.status === "booked" && <button className="btn !py-2.5" disabled={!canIn} onClick={() => setSheet({ ...b, type: "in" })}>{canIn ? "Check in" : "Check-in opens 5 min early"}</button>}
            <button className="ghost" onClick={() => addToCalendar(name(b.resource_id), b.start)}><CalendarPlus className="size-4" />Calendar</button>
            <button className="ghost" onClick={() => share(b)}><Share2 className="size-4" />Invite</button>
            {b.status === "booked" && <button className="ghost text-red-500" onClick={() => setSheet({ ...b, type: "cancel" })}>Cancel</button>}
          </div>}
          {!isUpcoming(b) && <button className="ghost mt-4" onClick={() => { const v = venues.find((x) => x.id === b.resource_id); if (v) open(v); }}>Book again</button>}
        </motion.div>); })}</div>
      {!list.length && <p className="panel text-center text-muted">Nothing here yet.</p>}
      <AnimatePresence>{sheet && (
        <Modal close={() => setSheet(null)}>
          <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); const ok = await act(() => sheet.type === "in"
            ? api(`/bookings/${sheet.id}/checkin?qr_code=${encodeURIComponent(e.target.code.value.trim())}`, "POST") : api(`/bookings/${sheet.id}`, "DELETE"),
            sheet.type === "in" ? "Checked in" : "Booking cancelled"); if (ok) setSheet(null); }}>
            <h2 className="text-2xl font-extrabold">{sheet.type === "in" ? "Check in" : "Cancel booking?"}</h2>
            {sheet.type === "cancel" && +new Date(sheet.start) - Date.now() < 3600000 && <p className="font-semibold text-red-500">Less than 1 hour left: only half is refunded.</p>}
            <p>{name(sheet.resource_id)}, {fmt(sheet.start)}</p>
            {sheet.type === "in" && <input name="code" required defaultValue={QR || ""} placeholder="Code from the venue QR" />}
            <button className="btn w-full">Confirm</button><button type="button" className="ghost w-full" onClick={() => setSheet(null)}>Back</button>
          </form>
        </Modal>)}</AnimatePresence>
    </div>
  );
}

export function Credits({ wallet, api, act }) {
  return (
    <div className="grid gap-6 lg:grid-cols-[22rem_1fr]">
      <section className="h-fit space-y-4">
        <div className="rounded-3xl bg-gradient-to-br from-ink to-emerald-900 p-7 text-white"><p className="text-lime">Campus credits</p><b className="text-6xl font-extrabold">{wallet.balance}</b><p className="mt-4 text-sm opacity-70">Demo wallet · no real money</p></div>
        <div className="panel space-y-3"><b>Add demo credits</b><div className="grid grid-cols-3 gap-2">{[100, 250, 500].map((n) => <button key={n} className="ghost" onClick={() => act(() => api("/wallet/topup", "POST", { amount: n }), `${n} credits added`)}>+{n}</button>)}</div></div>
      </section>
      <section className="panel"><h3 className="mb-2 font-extrabold">Transaction history</h3>
        {wallet.history.map((t, i) => <div key={i} className="flex justify-between border-b border-line py-3 last:border-0"><div><b>{t.title}</b><small className="block text-muted">{fmt(t.at)} · {t.status}</small></div>
          <b className={t.amount > 0 ? "text-leaf" : t.status === "refunded" ? "text-muted line-through" : ""}>{t.amount > 0 ? "+" : ""}{t.amount}</b></div>)}
        {!wallet.history.length && <p className="text-muted">No transactions yet.</p>}
      </section>
    </div>
  );
}

export function Profile({ user, mine, venues, theme, setTheme, logout, api, say }) {
  const [issues, setIssues] = useState([]);
  const loadIssues = useCallback(() => api("/issues").then(setIssues).catch((e) => say(e.message, true)), [api]);
  useEffect(() => { loadIssues(); }, [loadIssues]);
  async function report(e) {
    e.preventDefault();
    const f = e.target;
    try { await api("/issues", "POST", { resource_id: Number(f.venue.value), message: f.message.value }); f.reset(); say("Issue reported"); loadIssues(); }
    catch (err) { say(err.message, true); }
  }
  const went = mine.filter((b) => b.status === "checked_in").length, missed = mine.filter((b) => b.status === "no_show").length;
  const counts = venues.map((v) => [v.name, mine.filter((b) => b.resource_id === v.id && b.status !== "cancelled").length]).filter((x) => x[1]).sort((a, b) => b[1] - a[1]);
  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="panel flex items-center gap-4"><span className="grid size-16 place-items-center rounded-full bg-lime text-2xl font-extrabold text-ink">{user.email[0].toUpperCase()}</span><div className="min-w-0"><b className="block truncate">{user.email}</b><span className="text-muted">{user.is_admin ? "Administrator" : "Student"}</span></div></div>
      <div className="grid grid-cols-3 gap-3">{[["Bookings", mine.length], ["Attended", went], ["Show-up score", went + missed ? `${Math.round((100 * went) / (went + missed))}%` : "New"]].map(([l, n]) => <div key={l} className="panel text-center"><b className="block text-2xl">{n}</b><small className="text-muted">{l}</small></div>)}</div>
      <div className="panel space-y-3"><b>Your favourite spots</b>{counts.slice(0, 3).map(([n, c]) => <div key={n}><div className="flex justify-between text-sm"><span>{n}</span><span>{c}</span></div><div className="h-2 rounded-full bg-line"><div className="h-2 rounded-full bg-leaf" style={{ width: `${(100 * c) / counts[0][1]}%` }} /></div></div>)}{!counts.length && <p className="text-muted">Book a venue to see insights.</p>}</div>
      <div className="panel space-y-3"><b>Appearance</b><div className="grid grid-cols-3 gap-2">{[["light", Sun], ["dark", Moon], ["system", Monitor]].map(([t, Icon]) => <button key={t} onClick={() => setTheme(t)} className={`capitalize ${t === theme ? "btn" : "ghost"}`}><Icon className="size-4" />{t}</button>)}</div></div>
      <form className="panel space-y-3" onSubmit={report}>
        <b>Report a venue issue</b>
        <select name="venue" aria-label="Venue">{venues.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select>
        <input name="message" minLength="5" maxLength="300" required placeholder="What is wrong?" />
        <button className="btn">Submit</button>
        {issues.filter((i) => i.email === user.email).map((i) => <p key={i.id} className="border-t border-line pt-2 text-sm">{i.venue}: {i.message} <b className="capitalize text-leaf">{i.status.replace("_", " ")}</b></p>)}
      </form>
      <button className="ghost w-full" onClick={logout}>Log out</button>
    </div>
  );
}

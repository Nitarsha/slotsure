import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Bell, Compass, Ticket, Wallet, User, LayoutDashboard, LogOut } from "lucide-react";
import "./index.css";
import { Explore, Venue, Bookings, Credits, Profile } from "./pages";
import Admin from "./Admin";
import { fmt } from "./util";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function App() {
  const [token, setToken] = useState(localStorage.getItem("token"));
  const [theme, setTheme] = useState(localStorage.getItem("theme") || "system");
  const [tab, setTab] = useState("explore");
  const [venue, setVenue] = useState(null);
  const [data, setData] = useState({ venues: [], mine: [], alerts: [], notices: [], wallet: { balance: 0, history: [] } });
  const [toast, setToast] = useState(null);
  const [bell, setBell] = useState(false);

  useEffect(() => { localStorage.setItem("theme", theme); document.documentElement.dataset.theme = theme; }, [theme]);
  const say = useCallback((text, bad = false) => setToast({ text, bad }), []);
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(null), 3500); return () => clearTimeout(t); }, [toast]);
  const logout = () => { localStorage.removeItem("token"); setToken(null); setVenue(null); setTab("explore"); setData((d) => ({ ...d, user: null })); };

  const api = useCallback(async (path, method = "GET", body) => {
    const res = await fetch(API + path, {
      method, body: body && JSON.stringify(body),
      headers: { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) },
    }).catch(() => { throw new Error("Cannot reach the server. Please try again."); });
    const json = await res.json().catch(() => ({}));
    if (res.status === 401 && token) logout();
    if (!res.ok) throw new Error(typeof json.detail === "string" ? json.detail : "Something went wrong");
    return json;
  }, [token]);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const [user, venues, mine, alerts, wallet, notices] = await Promise.all(
        ["/me", "/catalog", "/me/bookings", "/alerts", "/wallet", "/notices"].map((p) => api(p)));
      setData({ user, venues, mine, alerts, wallet, notices });
    } catch (e) { say(e.message, true); }
  }, [api, token, say]);
  useEffect(() => { load(); const t = setInterval(load, 20000); return () => clearInterval(t); }, [load]);

  const act = async (fn, ok) => {
    try { await fn(); say(ok); await load(); return true; } catch (e) { say(e.message, true); await load(); return false; }
  };

  const note = <AnimatePresence>{toast && (
    <motion.div role="status" initial={{ y: 40, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: 40, opacity: 0 }}
      className={`fixed inset-x-4 bottom-24 z-50 mx-auto max-w-md rounded-2xl px-5 py-4 text-center font-semibold shadow-2xl lg:bottom-8 ${toast.bad ? "bg-red-600 text-white" : "bg-ink text-lime"}`}>{toast.text}</motion.div>)}</AnimatePresence>;

  if (!token) return <><Login api={api} say={say} onToken={(t) => { localStorage.setItem("token", t); setToken(t); }} />{note}</>;
  if (!data.user) return <div className="grid min-h-screen place-items-center"><div className="size-12 animate-spin rounded-full border-4 border-leaf border-t-transparent" />{note}</div>;

  const nav = [["explore", "Explore", Compass], ["bookings", "Bookings", Ticket], ["wallet", "Credits", Wallet], ["profile", "Profile", User],
    ...(data.user.is_admin ? [["admin", "Admin", LayoutDashboard]] : [])];
  const go = (t) => { setTab(t); setVenue(null); window.scrollTo(0, 0); };
  const freed = data.alerts.filter((a) => a.free);
  const name = (id) => data.venues.find((v) => v.id === id)?.name;
  const ctx = { ...data, api, say, act, theme, setTheme, logout, go, open: (v, preset) => { setVenue({ ...v, preset }); window.scrollTo(0, 0); } };
  const Page = { explore: Explore, bookings: Bookings, wallet: Credits, profile: Profile }[tab];

  return (
    <div className="min-h-screen lg:pl-64">
      <aside className="fixed inset-y-0 left-0 hidden w-64 flex-col border-r border-line bg-card p-5 lg:flex">
        <b className="mb-8 text-2xl font-extrabold">Slot<span className="text-leaf">Sure</span></b>
        {nav.map(([id, label, Icon]) => (
          <button key={id} onClick={() => go(id)} className={`relative mb-1 flex items-center gap-3 rounded-xl px-4 py-3 font-semibold ${tab === id ? "text-ink" : "text-muted hover:text-fg"}`}>
            {tab === id && <motion.i layoutId="side" className="absolute inset-0 rounded-xl bg-lime" />}
            <Icon className="relative size-5" /><span className="relative">{label}</span>
          </button>))}
        <button onClick={logout} className="ghost mt-auto"><LogOut className="size-4" />Log out</button>
      </aside>

      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-bg/80 px-4 py-3 backdrop-blur lg:px-10">
        <b className="text-lg font-extrabold lg:invisible">Slot<span className="text-leaf">Sure</span></b>
        <div className="flex items-center gap-2">
          <button className="ghost" onClick={() => go("wallet")}><Wallet className="size-4 text-leaf" />{data.wallet.balance}</button>
          <button className="ghost relative" aria-label="Notifications" onClick={() => setBell(!bell)}>
            <Bell className="size-5" />{freed.length + data.notices.length > 0 && <i className="absolute right-2 top-2 size-2.5 rounded-full bg-red-500" />}</button>
        </div>
        {bell && (
          <div className="panel absolute right-4 top-16 w-80 max-w-[90vw] space-y-3 text-sm">
            {freed.map((a) => <p key={a.id}><b>Slot free:</b> {name(a.resource_id)}, {fmt(a.start)}</p>)}
            {data.notices.map((n) => <p key={n.id}><b>Notice:</b> {n.message}</p>)}
            {!freed.length && !data.notices.length && <p className="text-muted">You are all caught up.</p>}
          </div>)}
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-28 pt-6 lg:px-10 lg:pb-12">
        <motion.div key={venue ? `v${venue.id}` : tab} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
          {venue ? <Venue {...ctx} venue={venue} back={() => setVenue(null)} />
            : tab === "admin" && data.user.is_admin ? <Admin api={api} say={say} /> : <Page {...ctx} />}
        </motion.div>
      </main>

      <nav className="fixed inset-x-3 bottom-3 z-30 flex rounded-2xl border border-line bg-card/95 p-1.5 shadow-2xl backdrop-blur lg:hidden">
        {nav.map(([id, label, Icon]) => (
          <button key={id} onClick={() => go(id)} className={`flex flex-1 flex-col items-center rounded-xl py-2 text-xs font-semibold ${tab === id ? "bg-lime text-ink" : "text-muted"}`}>
            <Icon className="size-5" />{label}</button>))}
      </nav>
      {note}
    </div>
  );
}

function Login({ api, say, onToken }) {
  const [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault();
    const f = new FormData(e.target), path = e.nativeEvent.submitter?.value || "/login";
    setBusy(true);
    try { onToken((await api(path, "POST", { email: f.get("email"), password: f.get("password") })).token); }
    catch (err) { say(err.message, true); }
    setBusy(false);
  }
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <section className="flex flex-col justify-center bg-gradient-to-br from-lime to-leaf p-8 text-ink lg:p-16">
        <b className="text-xl font-extrabold">SlotSure</b>
        <motion.h1 initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} className="mt-6 text-4xl font-extrabold leading-tight lg:text-6xl">Your campus,<br />booked without the group chat.</motion.h1>
        <p className="mt-4 max-w-md text-lg">Courts, labs and halls with live availability, instant passes and fair no-show rules.</p>
      </section>
      <section className="grid place-items-center p-6">
        <form onSubmit={submit} className="panel w-full max-w-sm space-y-3">
          <h2 className="text-2xl font-extrabold">Welcome</h2>
          <input name="email" type="email" placeholder="you@college.edu" aria-label="Email" required />
          <input name="password" type="password" minLength="8" placeholder="Password (8+ characters)" aria-label="Password" required />
          <button className="btn w-full" value="/login" disabled={busy}>{busy ? "Please wait" : "Log in"}</button>
          <button className="ghost w-full" value="/register" disabled={busy}>Create account</button>
        </form>
      </section>
    </div>
  );
}

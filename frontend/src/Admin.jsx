import { useCallback, useEffect, useState } from "react";
import QRCode from "qrcode";

export default function Admin({ api, say }) {
  const [data, setData] = useState(null);
  const [rows, setRows] = useState([]);
  const [qr, setQr] = useState(null);

  const load = useCallback(async () => {
    try {
      setData(await api("/admin/stats"));
      setRows(await api("/admin/bookings"));
    } catch (e) { say(e.message, true); }
  }, [api]);
  useEffect(() => { load(); }, [load]);

  if (!data) return <div className="h-48 animate-pulse rounded-3xl bg-line" />;
  const count = (s) => data.status.find((x) => x.status === s)?.n || 0;
  const total = data.status.reduce((a, x) => a + x.n, 0);
  const peak = Math.max(1, ...data.hours.map((h) => h.n));
  const cards = [["Total", total], ["Active", data.active], ["Checked in", count("checked_in")],
    ["No-shows", count("no_show")], ["Cancelled", count("cancelled")], ["Students", data.students]];

  async function showQr(r) {
    const url = `${location.origin}/?qr=${r.qr_code}`;
    setQr({ name: r.name, code: r.qr_code, img: await QRCode.toDataURL(url, { width: 480 }) });
  }

  async function addResource(e) {
    e.preventDefault();
    const form = e.target;
    try {
      await api("/admin/resources", "POST", { name: form.name.value });
      form.reset(); say("Resource added"); load();
    } catch (err) { say(err.message, true); }
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-6">{cards.map(([l, n]) => <div key={l} className="panel"><b className="block text-3xl">{n}</b><small className="text-muted">{l}</small></div>)}</div>

      <form className="panel flex flex-col gap-2 sm:flex-row" onSubmit={async (e) => { e.preventDefault(); const f = e.target; try { await api("/admin/notices", "POST", { message: f.message.value }); f.reset(); say("Notice published"); } catch (err) { say(err.message, true); } }}>
        <input name="message" placeholder="Announce to all students" minLength="3" maxLength="200" required /><button className="btn">Publish</button>
      </form>
      <h3 className="text-lg font-extrabold">Busiest hours</h3>
      <div className="panel flex items-end gap-2 overflow-x-auto">
        {data.hours.length === 0 && <p>No data yet.</p>}
        {data.hours.map((h) => <div key={h.hour} className="w-10 shrink-0 text-center"><i className="block rounded-t-lg bg-gradient-to-t from-leaf to-lime" style={{ height: `${(h.n / peak) * 100}px` }} title={`${h.n} bookings`} /><small>{h.hour}h</small></div>)}
      </div>

      <h3 className="text-lg font-extrabold">Resource utilisation (last 7 days and upcoming)</h3>
      {data.resources.map((r) => (
        <div key={r.id} className="panel">
          <div className="flex justify-between"><b>{r.name}</b><button className="ghost" onClick={() => showQr(r)}>QR code</button></div>
          <div className="my-3 h-2 rounded-full bg-line"><i className="block h-2 rounded-full bg-leaf" style={{ width: `${r.total ? (r.used / r.total) * 100 : 0}%` }} /></div>
          <small>{r.used} of {r.total} bookings kept (not cancelled or missed)</small>
        </div>
      ))}
      <form className="panel flex gap-2" onSubmit={addResource}>
        <input name="name" placeholder="New court or room" required /><button className="btn">Add</button>
      </form>

      <h3 className="text-lg font-extrabold">No-show risk</h3>
      <p className="text-sm text-muted">Experimental: the model is trained on synthetic data. These are not real-world accuracy claims.</p>
      {rows.map((b) => (
        <div key={b.id} className="panel flex items-center justify-between gap-2">
          <div><b>{b.resource}</b><br /><small>{b.email}<br />{new Date(b.start).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</small></div>
          {b.risk ? <span className={`rounded-full px-3 py-1 text-sm font-bold text-ink ${b.risk.risk === "High" ? "bg-red-300" : b.risk.risk === "Medium" ? "bg-amber-200" : "bg-lime"}`}>{b.risk.risk} · {b.risk.probability}%</span>
            : <span className="text-sm capitalize text-muted">{b.status.replace("_", " ")}</span>}
        </div>
      ))}

      {qr && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4" onClick={() => setQr(null)}>
          <div className="panel flex flex-col items-center gap-3">
            <h3 className="text-lg font-extrabold">{qr.name}</h3><img src={qr.img} alt={`Check-in QR for ${qr.name}`} />
            <small>{qr.code}</small>
            <a className="btn" href={qr.img} download={`${qr.name}-qr.png`} onClick={(e) => e.stopPropagation()}>Download</a>
          </div>
        </div>
      )}
    </div>
  );
}

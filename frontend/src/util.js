const pad = (n) => String(n).padStart(2, "0");
export const fmt = (d) => new Date(d).toLocaleString("en-IN", { weekday: "short", day: "numeric", month: "short", hour: "numeric" });
export function toISO(d) {
  const off = -d.getTimezoneOffset(), a = Math.abs(off);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00:00${off < 0 ? "-" : "+"}${pad(Math.floor(a / 60))}:${pad(a % 60)}`;
}
export function addToCalendar(name, start) {
  const t = (d) => d.toISOString().replace(/[-:]|\.\d{3}/g, ""), s = new Date(start);
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SlotSure//EN", "BEGIN:VEVENT", `UID:${t(s)}@slotsure`, `DTSTAMP:${t(new Date())}`,
    `DTSTART:${t(s)}`, `DTEND:${t(new Date(+s + 3600000))}`, `SUMMARY:${name} (SlotSure)`, "END:VEVENT", "END:VCALENDAR"].join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([ics], { type: "text/calendar" }));
  a.download = "slotsure.ics";
  a.click();
}

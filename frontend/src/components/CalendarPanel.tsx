import { useEffect, useState, type ChangeEvent } from "react";
import {
  CALENDAR_TYPES,
  getCalendarSources,
  previewCalendar,
  removeCalendarSource,
  saveCalendar,
  type CalendarEntry,
  type CalendarSource,
  type CalendarType,
} from "../api";

const today = () => new Date().toLocaleDateString("en-CA");

export default function CalendarPanel() {
  const [sources, setSources] = useState<CalendarSource[]>([]);
  const [text, setText] = useState("");
  const [entries, setEntries] = useState<CalendarEntry[] | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);

  async function reload() {
    try {
      setSources((await getCalendarSources()).sources);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    reload();
  }, []);

  async function read(input: File | string, label: string) {
    setBusy(true);
    setError(null);
    setSaved(null);
    try {
      const r = await previewCalendar(input);
      setEntries(r.entries);
      setWarnings(r.warnings);
      setName(label);
      setText("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function onFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (file) read(file, file.name.replace(/\.[^.]+$/, ""));
  }

  function setEntry(i: number, patch: Partial<CalendarEntry>) {
    setEntries((list) => list && list.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  }

  function addByHand() {
    const d = today();
    setEntries([...(entries ?? []), { name: "", start: d, end: d, type: "city_event", school: "both" }]);
    setName((n) => n || "Added by hand");
    setSaved(null);
  }

  async function onSave() {
    if (!entries) return;
    setBusy(true);
    setError(null);
    try {
      const r = await saveCalendar(entries, name.trim() || "Added by hand");
      setSaved(`Saved ${r.added_days} day(s) to "${r.source}". New answers will use them.`);
      setEntries(null);
      setWarnings([]);
      await reload();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function onRemove(source: string) {
    if (!window.confirm(`Remove every date from "${source}"?`)) return;
    try {
      await removeCalendarSource(source);
      await reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const ready = entries && entries.length > 0 && entries.every((x) => x.name.trim() && x.start && x.end >= x.start);

  return (
    <div className="space-y-3 text-sm">
      <p className="text-gray-600">
        Add school, city or cultural calendars for any year. You review every date before it's saved.
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <label className="cursor-pointer rounded border border-boba-300 px-2 py-0.5 hover:bg-boba-50">
          {busy ? "Reading…" : "Import a file"}
          <input type="file" accept=".ics,.csv,.xlsx,.xls,.pdf,.txt,.md" className="sr-only" disabled={busy} onChange={onFile} />
        </label>
        <button type="button" onClick={addByHand} className="rounded border border-boba-300 px-2 py-0.5 hover:bg-boba-50">
          Add one by hand
        </button>
      </div>
      <p className="text-xs text-gray-600">.ics, .csv and .xlsx are read by code. PDFs and pasted text are read by AI, so check those dates.</p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={3}
        placeholder="Or paste a calendar from a web page or email"
        className="w-full resize-none rounded border border-boba-200 bg-white px-2 py-1"
      />
      {text.trim() && (
        <button type="button" disabled={busy} onClick={() => read(text, "Pasted calendar")} className="rounded border border-boba-300 px-2 py-0.5 hover:bg-boba-50 disabled:opacity-40">
          {busy ? "Reading…" : "Read this text"}
        </button>
      )}
      {error && <p className="text-red-700">{error}</p>}
      {saved && <p className="text-green-700">{saved}</p>}

      {entries && (
        <div className="space-y-2 rounded border border-boba-300 bg-boba-50/50 p-2">
          <p className="font-medium">Review {entries.length} date(s) before saving</p>
          {warnings.map((w) => (
            <p key={w} className="text-xs text-amber-800">{w}</p>
          ))}
          <label className="block text-xs">
            Calendar name
            <input value={name} onChange={(e) => setName(e.target.value.slice(0, 120))} className="mt-0.5 w-full rounded border border-boba-200 bg-white px-2 py-1 text-sm" />
          </label>
          <ul className="max-h-96 space-y-2 overflow-y-auto">
            {entries.map((x, i) => (
              <li key={i} className="space-y-1 rounded border border-boba-200 bg-white p-1.5">
                <div className="flex gap-1">
                  <input
                    value={x.name}
                    aria-label="Name"
                    placeholder="Name"
                    onChange={(e) => setEntry(i, { name: e.target.value.slice(0, 200) })}
                    className="min-w-0 flex-1 rounded border border-boba-200 px-1"
                  />
                  <button type="button" aria-label="Remove date" onClick={() => setEntries(entries.filter((_, j) => j !== i))} className="px-1 text-red-700">
                    ✕
                  </button>
                </div>
                <div className="flex flex-wrap gap-1 text-xs">
                  <input type="date" aria-label="Start" value={x.start} onChange={(e) => setEntry(i, { start: e.target.value })} className="rounded border border-boba-200 px-1" />
                  <input type="date" aria-label="End" value={x.end} min={x.start} onChange={(e) => setEntry(i, { end: e.target.value })} className="rounded border border-boba-200 px-1" />
                  <select aria-label="Type" value={x.type} onChange={(e) => setEntry(i, { type: e.target.value as CalendarType })} className="rounded border border-boba-200 bg-white px-1">
                    {CALENDAR_TYPES.map((t) => (
                      <option key={t.id} value={t.id}>{t.label}</option>
                    ))}
                  </select>
                  {(x.type.startsWith("school_") || x.type === "campus_event") && (
                    <select aria-label="School" value={x.school} onChange={(e) => setEntry(i, { school: e.target.value as CalendarEntry["school"] })} className="rounded border border-boba-200 bg-white px-1">
                      <option value="both">CMU and Pitt</option>
                      <option value="cmu">CMU</option>
                      <option value="pitt">Pitt</option>
                    </select>
                  )}
                </div>
              </li>
            ))}
          </ul>
          <div className="flex gap-2">
            <button type="button" disabled={busy || !ready} onClick={onSave} className="rounded-lg bg-boba-600 px-3 py-1 font-medium text-black hover:bg-boba-500 disabled:opacity-40">
              Save to calendar
            </button>
            <button type="button" onClick={() => { setEntries(null); setWarnings([]); }} className="text-gray-600 hover:underline">
              Cancel
            </button>
          </div>
        </div>
      )}

      <div>
        <p className="font-medium">On file</p>
        <ul className="mt-1 space-y-1">
          {sources.map((s) => (
            <li key={s.source} className="flex items-start justify-between gap-2 rounded border border-boba-100 p-1.5">
              <span className="min-w-0">
                <span className="block break-words">{s.source}</span>
                <span className="text-xs text-gray-600">{s.days} day(s), {s.first} to {s.last}</span>
              </span>
              <button type="button" onClick={() => onRemove(s.source)} className="shrink-0 text-xs text-red-700 hover:underline">
                Remove
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

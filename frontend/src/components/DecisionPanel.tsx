import type { ReactNode } from "react";
import type { TraceItem } from "../api";

interface DayCard {
  date: string;
  weekday: string;
  school_status: { cmu: string; pitt: string };
  mode: string;
  hot_drink_flag: boolean;
  weather_class: string;
  events: { name: string; cmu_event: boolean }[];
  event_dip_flag: boolean;
  catering_flag: boolean;
  rules_triggered: string[];
  active_offer_ids?: string[];
  assumptions: string[];
  placeholder_data: boolean;
  data_notes: string[];
}

interface BrandResult {
  passed: boolean;
  issues: { check: string; message: string; matches: string[]; level?: string }[];
  suggested_rewrite: string | null;
  rewrite_source: string | null;
}

const isDayCard = (x: unknown): x is DayCard => typeof x === "object" && x !== null && "rules_triggered" in x;
const isBrand = (x: unknown): x is BrandResult => typeof x === "object" && x !== null && "issues" in x;
const errorOf = (x: unknown) =>
  typeof x === "object" && x !== null && "error" in x ? String((x as { error: unknown }).error) : null;

function Flag({ on, label }: { on: boolean; label: string }) {
  return on ? <span className="mr-1 rounded bg-boba-100 px-1.5 text-boba-700">{label}</span> : null;
}

function CardTable({ cards }: { cards: DayCard[] }) {
  const notes = [...new Set(cards.flatMap((c) => c.data_notes))];
  const assumptions = [...new Set(cards.flatMap((c) => c.assumptions))];
  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="bg-boba-50 text-left">
              {["Date", "CMU / Pitt", "Mode", "Flags", "Weather*", "Events", "Rules triggered"].map((h) => (
                <th key={h} className="border border-boba-100 px-2 py-1">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {cards.map((c) => (
              <tr key={c.date} className={c.mode === "no_data" ? "bg-gray-50 text-gray-500" : ""}>
                <td className="border border-boba-100 px-2 py-1 whitespace-nowrap">{c.weekday.slice(0, 3)} {c.date}</td>
                <td className="border border-boba-100 px-2 py-1">{c.school_status.cmu} / {c.school_status.pitt}</td>
                <td className="border border-boba-100 px-2 py-1">{c.mode}</td>
                <td className="border border-boba-100 px-2 py-1">
                  <Flag on={c.hot_drink_flag} label="hot drinks" />
                  <Flag on={c.event_dip_flag} label="event dip" />
                  <Flag on={c.catering_flag} label="catering" />
                </td>
                <td className="border border-boba-100 px-2 py-1">{c.weather_class}</td>
                <td className="border border-boba-100 px-2 py-1">{c.events.map((e) => e.name).join("; ") || "-"}</td>
                <td className="border border-boba-100 px-2 py-1 font-mono text-xs">{c.rules_triggered.join(", ") || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mt-1 text-xs text-gray-600">
        {assumptions.map((a) => <li key={a}>* Assumption: {a}</li>)}
        {notes.map((n) => (
          <li key={n} className={n.includes("PLACEHOLDER") ? "text-amber-700" : ""}>Data note: {n}</li>
        ))}
      </ul>
    </>
  );
}

function BrandView({ r }: { r: BrandResult }) {
  return (
    <div className="text-sm">
      <p className={r.passed ? "text-green-700" : "text-red-700"}>{!r.passed ? "Issues found:" : r.issues.length ? "Passed. Style guidelines to consider:" : "Passed all rule-based checks"}</p>
      <ul className="ml-5 list-disc">
        {r.issues.map((i) => (
          <li key={i.check}>
            <span className="font-mono text-xs">{i.check}</span>: {i.message} <em>Found: {i.matches.join(", ")}</em>
          </li>
        ))}
      </ul>
      {r.rewrite_source && <p className="mt-1 text-gray-600">Rewrite: {r.rewrite_source}</p>}
    </div>
  );
}

function ResultView({ item }: { item: TraceItem }) {
  const err = errorOf(item.result);
  if (err) return <p className="text-sm text-red-700">Tool error: {err}</p>;
  if (Array.isArray(item.result) && item.result.every(isDayCard)) return <CardTable cards={item.result} />;
  if (isDayCard(item.result)) return <CardTable cards={[item.result]} />;
  if (typeof item.result === "string") {
    return <p className="text-sm font-medium text-amber-800">{item.tool}: {item.result}</p>;
  }
  if (isBrand(item.result)) return <BrandView r={item.result} />;
  if (item.tool === "get_offers") {
    const r = item.result as { active: { id: string }[]; upcoming: { id: string }[]; recent_past: { id: string }[] };
    const f = (l: { id: string }[]) => l.map((o) => o.id).join(", ") || "none";
    return (
      <p className="text-sm">
        Active: <span className="font-mono text-xs">{f(r.active)}</span> · Upcoming:{" "}
        <span className="font-mono text-xs">{f(r.upcoming)}</span> · Recent past (history only):{" "}
        <span className="font-mono text-xs">{f(r.recent_past)}</span>
      </p>
    );
  }
  if (item.tool === "list_rules") {
    const rules = (item.result as { rules: { id: string }[] }).rules ?? [];
    return <p className="text-sm">Loaded {rules.length} rules: <span className="font-mono text-xs">{rules.map((r) => r.id).join(", ")}</span></p>;
  }
  return null;
}

export default function DecisionPanel({ trace, children }: { trace: TraceItem[]; children?: ReactNode }) {
  return (
    <details className="mt-3 rounded-lg border border-boba-200 bg-boba-50/50">
      <summary className="cursor-pointer select-none px-3 py-2 font-medium text-boba-700">
        How this was decided ({trace.length} tool call{trace.length === 1 ? "" : "s"})
      </summary>
      <div className="space-y-3 px-3 pb-3">
        <p className="text-sm text-gray-600">
          Facts come from code (context cards and the rules file). The language model only chose the wording.
        </p>
        {children}
        {trace.length === 0 && <p className="text-sm text-gray-600">No tools were called for this answer.</p>}
        {trace.map((item, i) => (
          <div key={i} className="rounded border border-boba-100 bg-white p-2">
            <p className="mb-1 font-mono text-sm">
              {i + 1}. {item.tool}({Object.entries(item.arguments).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(", ")})
            </p>
            <ResultView item={item} />
            <details className="mt-1">
              <summary className="cursor-pointer text-xs text-gray-500">Raw result (JSON)</summary>
              <pre className="mt-1 max-h-72 overflow-auto rounded bg-gray-50 p-2 text-xs">{JSON.stringify(item.result, null, 2)}</pre>
            </details>
          </div>
        ))}
      </div>
    </details>
  );
}

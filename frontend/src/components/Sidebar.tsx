import { useEffect, useState } from "react";
import { getRules, type Rule } from "../api";

/** Pull the bullet list under "HQ approval:" out of an answer. Returns null if there is no such section. */
function parseHqItems(answer: string): { items: string[]; raw: string } | null {
  const lines = answer.split("\n");
  // The label is a field name at the start of a line; take the last one (it follows the other three fields).
  const isLabel = (l: string) => /^\W*hq approval\W*:/i.test(l);
  const start = lines.map(isLabel).lastIndexOf(true);
  if (start === -1) return null;
  const inline = lines[start].replace(/\*/g, "").split(/hq approval\s*:?/i)[1]?.trim() ?? "";
  const items: string[] = inline ? inline.split(/;\s*/).filter(Boolean) : [];
  const rawLines = [lines[start]];
  for (const line of lines.slice(start + 1)) {
    const t = line.trim();
    if (/^[-*•]\s+/.test(t) || /^\d+\.\s+/.test(t)) {
      items.push(t.replace(/^([-*•]|\d+\.)\s+/, ""));
      rawLines.push(line);
    } else if (t === "" && items.length === 0) {
      continue;
    } else {
      break;
    }
  }
  return { items, raw: rawLines.join("\n") };
}

interface Props {
  placeholderActive: boolean;
  healthError: string | null;
  latestAnswer: string | null;
}

export default function Sidebar({ placeholderActive, healthError, latestAnswer }: Props) {
  const [rules, setRules] = useState<Rule[] | null>(null);
  const [rulesError, setRulesError] = useState<string | null>(null);
  const [showRules, setShowRules] = useState(false);
  const [checked, setChecked] = useState<Record<number, boolean>>({});

  const hq = latestAnswer ? parseHqItems(latestAnswer) : null;

  useEffect(() => setChecked({}), [latestAnswer]);

  async function toggleRules() {
    if (!showRules && !rules) {
      try {
        setRules((await getRules()).rules);
        setRulesError(null);
      } catch (e) {
        setRulesError((e as Error).message);
      }
    }
    setShowRules((s) => !s);
  }

  return (
    <aside className="w-96 shrink-0 space-y-4 overflow-y-auto border-l border-boba-200 bg-white p-4">
      {healthError && (
        <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800">{healthError}</div>
      )}
      {placeholderActive && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <strong>Placeholder data in use.</strong> The CMU/Pitt calendar and events are generated examples. Verify against the official calendars before
          relying on any dates.
        </div>
      )}

      <section>
        <h2 className="mb-2 font-semibold text-boba-900">HQ approval checklist</h2>
        {!hq && <p className="text-sm text-gray-500">Items needing HQ sign-off from the latest draft will appear here.</p>}
        {hq && hq.items.length > 0 && (
          <ul className="space-y-1">
            {hq.items.map((item, i) => (
              <li key={i}>
                <label className="flex items-start gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="mt-1 accent-boba-600"
                    checked={!!checked[i]}
                    onChange={(e) => setChecked({ ...checked, [i]: e.target.checked })}
                  />
                  <span className={checked[i] ? "text-gray-400 line-through" : ""}>{item}</span>
                </label>
              </li>
            ))}
          </ul>
        )}
        {hq && hq.items.length === 0 && <pre className="whitespace-pre-wrap text-sm">{hq.raw}</pre>}
      </section>

      <section>
        <button
          type="button"
          onClick={toggleRules}
          className="w-full rounded-lg border border-boba-200 px-3 py-2 text-left font-medium text-boba-700 hover:bg-boba-50"
        >
          {showRules ? "Hide rules" : "Show rules used"}
        </button>
        {showRules && rulesError && <p className="mt-2 text-sm text-red-700">{rulesError}</p>}
        {showRules && rules && (
          <ul className="mt-2 space-y-2">
            {rules.map((r) => (
              <li key={r.id} className="rounded border border-boba-100 p-2 text-sm">
                <p className="font-mono text-xs font-semibold text-boba-700">{r.id}</p>
                <p>{r.description}</p>
                <p className="text-xs text-gray-500">Source: {r.source}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </aside>
  );
}

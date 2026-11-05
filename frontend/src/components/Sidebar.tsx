import { useState, type FormEvent, type ReactNode } from "react";
import { addRule, editRule, getRules, removeRule, type Health, type Rule, type RuleLevel } from "../api";
import AssetLibrary from "./AssetLibrary";
import CalendarPanel from "./CalendarPanel";
import GuideEditor from "./GuideEditor";

interface Props {
  placeholderActive: boolean;
  healthError: string | null;
  health: Health | null;
}

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="rounded-lg border border-boba-200">
      <summary className="cursor-pointer select-none px-3 py-2 font-medium hover:bg-boba-50">{title}</summary>
      <div className="px-3 pb-3 pt-1">{children}</div>
    </details>
  );
}

function About({ health }: { health: Health | null }) {
  const model = (name: string | null | undefined) => (health?.mock_mode ? "none (mock mode)" : name || "not set");
  return (
    <div className="space-y-2 text-sm">
      <dl className="grid grid-cols-[auto_1fr] gap-x-3">
        <dt className="text-gray-600">Writing model</dt>
        <dd className="break-words font-mono text-xs leading-5">{model(health?.chat_model)}</dd>
        <dt className="text-gray-600">Image model</dt>
        <dd className="break-words font-mono text-xs leading-5">{model(health?.image_model)}</dd>
      </dl>
      <ul className="ml-4 list-disc space-y-1">
        <li>Code works out dates, school status, offers and which rules apply.</li>
        <li>AI writes the wording and pictures from those facts.</li>
        <li>Every answer has a "How this was decided" panel showing each step.</li>
        <li>Your messages and prompts go to OpenAI. Logos and past ads are never sent; PDFs and pasted calendars are sent as text to be read.</li>
        <li>Everything is a draft until a person approves it.</li>
      </ul>
    </div>
  );
}

const slug = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40);

export default function Sidebar({ placeholderActive, healthError, health }: Props) {
  const [rules, setRules] = useState<Rule[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showRules, setShowRules] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [query, setQuery] = useState("");
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const shownRules = (rules ?? []).filter((r) => {
    const haystack = `${r.id.replace(/_/g, " ")} ${r.description}`.toLowerCase();
    return words.every((w) => haystack.includes(w));
  });

  async function reload() {
    try {
      setRules((await getRules()).rules);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function toggleRules() {
    if (!showRules && !rules) await reload();
    setShowRules((s) => !s);
  }

  async function onAdd(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await addRule({ id: slug(name), description: description.trim() });
      setName("");
      setDescription("");
      await reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function onLevel(rule: Rule, level: RuleLevel) {
    try {
      await editRule(rule.id, rule.description, level);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function onSaveEdit(rule: Rule) {
    try {
      await editRule(rule.id, draft.trim());
      setEditing(null);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function onRemove(rule: Rule) {
    const builtIn = !rule.added;
    const note = builtIn
      ? "\n\nThis is one of the original rules. Removing it stops it being cited and sent to the model, but the date logic and offer checks in code still apply."
      : "";
    if (!window.confirm(`Remove the rule "${rule.id}"?${note}`)) return;
    try {
      await removeRule(rule.id);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <aside className="absolute inset-y-0 right-0 z-10 w-full max-w-96 space-y-3 overflow-y-auto border-l border-boba-200 bg-white p-4 shadow-lg xl:relative xl:w-96 xl:shrink-0 xl:shadow-none">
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
        <button
          type="button"
          onClick={toggleRules}
          className="w-full rounded-lg border border-boba-200 px-3 py-2 text-left font-medium text-boba-700 hover:bg-boba-50"
        >
          {showRules ? "Hide all rules" : `All rules${rules ? ` (${rules.length})` : ""}`}
        </button>
        {showRules && error && <p className="mt-2 text-sm text-red-700">{error}</p>}
        {showRules && rules && (
          <>
            <form onSubmit={onAdd} className="mt-2 space-y-2 rounded border border-boba-200 bg-boba-50/50 p-2 text-sm">
              <p className="font-medium">Add a rule</p>
              <input
                value={name}
                onChange={(e) => setName(e.target.value.slice(0, 40))}
                placeholder="Short name, e.g. no emoji walls"
                className="w-full rounded border border-boba-200 bg-white px-2 py-1"
              />
              {name && <p className="font-mono text-xs text-gray-500">id: {slug(name) || "(needs letters or digits)"}</p>}
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value.slice(0, 500))}
                rows={3}
                placeholder="What should the planner do or avoid?"
                className="w-full resize-none rounded border border-boba-200 bg-white px-2 py-1"
              />
              <button
                type="submit"
                disabled={busy || slug(name).length < 2 || !description.trim()}
                className="rounded-lg bg-boba-600 px-3 py-1 font-medium text-black hover:bg-boba-500 disabled:opacity-40"
              >
                Add rule
              </button>
              <p className="text-xs text-gray-600">Added rules are sent to the planner as team instructions for new answers.</p>
            </form>
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="Search rules"
              placeholder="Search rules"
              className="mt-2 w-full rounded border border-boba-200 bg-white px-2 py-1 text-sm"
            />
            {query.trim() && (
              <p className="mt-1 text-xs text-gray-600">
                {shownRules.length} of {rules.length} rules
              </p>
            )}
            <ul className="mt-2 space-y-2">
              {shownRules.map((r) => (
                <li key={r.id} className="rounded border border-boba-100 p-2 text-sm">
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-mono text-xs font-semibold text-boba-700">{r.id}</p>
                    <span className="shrink-0 space-x-3 text-xs">
                      <button type="button" onClick={() => { setEditing(r.id); setDraft(r.description); }} className="text-boba-700 hover:underline">
                        Edit
                      </button>
                      <button type="button" onClick={() => onRemove(r)} className="text-red-700 hover:underline">
                        Remove
                      </button>
                    </span>
                  </div>
                  <select
                    aria-label={`Level for ${r.id}`}
                    value={r.level ?? "guideline"}
                    onChange={(e) => onLevel(r, e.target.value as RuleLevel)}
                    className={`mt-1 rounded border border-boba-200 px-1 text-xs ${r.level === "must" ? "bg-boba-600 font-medium" : "bg-white"}`}
                  >
                    <option value="must">Must follow</option>
                    <option value="guideline">Guideline</option>
                  </select>
                  {editing === r.id ? (
                    <div className="mt-1 space-y-1">
                      <textarea
                        value={draft}
                        onChange={(e) => setDraft(e.target.value.slice(0, 500))}
                        rows={4}
                        className="w-full resize-none rounded border border-boba-200 bg-white px-2 py-1"
                      />
                      <button
                        type="button"
                        onClick={() => onSaveEdit(r)}
                        disabled={!draft.trim()}
                        className="mr-2 rounded bg-boba-600 px-2 py-0.5 text-black hover:bg-boba-500 disabled:opacity-40"
                      >
                        Save
                      </button>
                      <button type="button" onClick={() => setEditing(null)} className="text-gray-600 hover:underline">
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <p>{r.description}</p>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      <Panel title="Brand assets">
        <AssetLibrary />
      </Panel>
      <Panel title="Calendars">
        <CalendarPanel />
      </Panel>
      <Panel title="Brand guidelines">
        <GuideEditor />
      </Panel>
      <Panel title="How this tool works">
        <About health={health} />
      </Panel>
    </aside>
  );
}

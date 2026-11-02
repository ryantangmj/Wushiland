import { useState, type FormEvent } from "react";
import { addRule, editRule, getRules, removeRule, type Rule } from "../api";

interface Props {
  placeholderActive: boolean;
  healthError: string | null;
}

const slug = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40);

export default function Sidebar({ placeholderActive, healthError }: Props) {
  const [rules, setRules] = useState<Rule[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showRules, setShowRules] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");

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
            <ul className="mt-2 space-y-2">
              {rules.map((r) => (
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
                        className="mr-2 rounded bg-boba-600 px-2 py-0.5 text-white hover:bg-boba-700 disabled:opacity-40"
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
            <form onSubmit={onAdd} className="mt-3 space-y-2 rounded border border-boba-200 bg-boba-50/50 p-2 text-sm">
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
                className="rounded-lg bg-boba-600 px-3 py-1 font-medium text-white hover:bg-boba-700 disabled:opacity-40"
              >
                Add rule
              </button>
              <p className="text-xs text-gray-600">Added rules are sent to the planner as team instructions for new answers.</p>
            </form>
          </>
        )}
      </section>
    </aside>
  );
}

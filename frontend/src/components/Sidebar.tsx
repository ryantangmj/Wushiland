import { useEffect, useState, type FormEvent, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { addRule, editRule, getRules, removeRule, type Health, type Rule, type RuleLevel } from "../api";
import AiSettings from "./AiSettings";
import AssetLibrary from "./AssetLibrary";
import CalendarPanel from "./CalendarPanel";
import GuideEditor from "./GuideEditor";

interface Props {
  placeholderActive: boolean;
  healthError: string | null;
  health: Health | null;
  onSettingsSaved: () => void;
  onDemoChange: (on: boolean) => void;
}

const DEFAULT_WIDTH = 384;
const MIN_WIDTH = 320;
const MAX_WIDTH = 760;
const WIDTH_KEY = "wushiland.toolsWidth";

/** Wide windows keep room for the chat; below that the panel overlays the chat, so it may fill the window. */
function clampWidth(w: number): number {
  const room = window.innerWidth >= 1280 ? window.innerWidth - 416 : window.innerWidth;
  return Math.round(Math.max(MIN_WIDTH, Math.min(w, MAX_WIDTH, room)));
}

function savedWidth(): number {
  try {
    return clampWidth(Number(localStorage.getItem(WIDTH_KEY)) || DEFAULT_WIDTH);
  } catch {
    return DEFAULT_WIDTH;
  }
}

interface PanelProps {
  title: string;
  count?: number;
  onOpen?: () => void;
  children: ReactNode;
}

function Panel({ title, count, onOpen, children }: PanelProps) {
  return (
    <details className="group border-b border-boba-200" onToggle={(e) => e.currentTarget.open && onOpen?.()}>
      <summary className="flex cursor-pointer list-none select-none items-center gap-2.5 px-4 py-3 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-50 hover:text-black group-open:text-black [&::-webkit-details-marker]:hidden">
        <span className="h-3.5 w-0.5 rounded-full bg-boba-200 transition-colors group-open:bg-boba-600" />
        <span className="flex-1">{title}</span>
        {count !== undefined && <span className="text-xs font-normal tabular-nums text-gray-400">{count}</span>}
        <svg viewBox="0 0 16 16" aria-hidden="true" className="h-3.5 w-3.5 text-gray-400 transition-transform group-open:rotate-180">
          <path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </summary>
      <div className="px-4 pb-4 pt-1">{children}</div>
    </details>
  );
}

function About({ health }: { health: Health | null }) {
  const model = (name: string | null | undefined) => (health?.mock_mode ? "none (demo mode)" : name || "not set");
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
        <li>Your messages and prompts go to OpenRouter. Logos and past ads are never sent; PDFs and pasted calendars are sent as text to be read.</li>
        <li>Everything is a draft until a person approves it.</li>
      </ul>
    </div>
  );
}

const slug = (text: string) => text.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40);

export default function Sidebar({ placeholderActive, healthError, health, onSettingsSaved, onDemoChange }: Props) {
  const [rules, setRules] = useState<Rule[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [width, setWidth] = useState(savedWidth);
  const [dragging, setDragging] = useState(false);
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

  useEffect(() => {
    reload();
  }, []);

  function resize(w: number) {
    const next = clampWidth(w);
    setWidth(next);
    try {
      localStorage.setItem(WIDTH_KEY, String(next));
    } catch {
      // The panel just goes back to its default width next time.
    }
  }

  function startDrag(e: PointerEvent<HTMLDivElement>) {
    e.currentTarget.setPointerCapture(e.pointerId);
    document.body.style.userSelect = "none";
    setDragging(true);
  }

  function drag(e: PointerEvent<HTMLDivElement>) {
    if (dragging) resize(window.innerWidth - e.clientX);
  }

  function endDrag() {
    document.body.style.userSelect = "";
    setDragging(false);
  }

  function onHandleKey(e: KeyboardEvent<HTMLDivElement>) {
    const step = { ArrowLeft: 24, ArrowRight: -24 }[e.key];
    if (!step) return;
    e.preventDefault();
    resize(width + step);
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
    <aside
      style={{ width }}
      className="absolute inset-y-0 right-0 z-10 max-w-full border-l border-boba-200 bg-white shadow-lg xl:relative xl:max-w-[calc(100vw-26rem)] xl:shrink-0 xl:shadow-none"
    >
      <div
        role="separator"
        aria-orientation="vertical"
        aria-label="Resize tools panel"
        aria-valuenow={width}
        aria-valuemin={MIN_WIDTH}
        aria-valuemax={MAX_WIDTH}
        tabIndex={0}
        title="Drag to resize. Double-click to reset."
        onPointerDown={startDrag}
        onPointerMove={drag}
        onPointerUp={endDrag}
        onPointerCancel={endDrag}
        onDoubleClick={() => resize(DEFAULT_WIDTH)}
        onKeyDown={onHandleKey}
        className="group/handle absolute inset-y-0 -left-1.5 z-20 flex w-3 cursor-col-resize touch-none justify-center focus:outline-none"
      >
        <span className={`h-full w-0.5 transition-colors group-hover/handle:bg-boba-600 group-focus-visible/handle:bg-boba-600 ${dragging ? "bg-boba-600" : "bg-transparent"}`} />
      </div>
      <div className="relative h-full overflow-y-auto">
      <p className="border-b border-boba-200 px-4 py-3 text-xs font-medium text-gray-400">Brand tools</p>
      {healthError && (
        <div className="m-3 rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800">{healthError}</div>
      )}
      {placeholderActive && (
        <div className="m-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <strong>Placeholder data in use.</strong> The CMU/Pitt calendar and events are generated examples. Verify against the official calendars before
          relying on any dates.
        </div>
      )}

      <Panel title="Rules" count={rules?.length}>
        {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
        {rules && (
          <>
            <form onSubmit={onAdd} className="space-y-2 rounded-lg bg-gray-50 p-3 text-sm">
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
                <li key={r.id} className="rounded-lg border border-boba-200 p-2.5 text-sm">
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
      </Panel>

      <Panel title="Brand assets">
        <AssetLibrary />
      </Panel>
      <Panel title="Calendars">
        <CalendarPanel />
      </Panel>
      <Panel title="Brand guidelines">
        <GuideEditor />
      </Panel>
      <Panel title="AI settings">
        <div className="mb-3 flex items-start justify-between gap-3 rounded-lg bg-gray-50 p-3 text-sm">
          <span>
            <span className="block font-medium">Demo mode</span>
            <span className="text-xs text-gray-600">Example answers and placeholder images, with no key or cost.</span>
          </span>
          <button
            type="button"
            onClick={() => onDemoChange(!health?.mock_mode)}
            className="shrink-0 rounded border border-boba-300 bg-white px-2 py-0.5 hover:bg-boba-50"
          >
            {health?.mock_mode ? "Turn off" : "Turn on"}
          </button>
        </div>
        <AiSettings onSaved={onSettingsSaved} />
      </Panel>
      <Panel title="How this tool works">
        <About health={health} />
      </Panel>
      </div>
    </aside>
  );
}

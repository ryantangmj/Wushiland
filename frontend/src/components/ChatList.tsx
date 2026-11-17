import { useState, type FormEvent } from "react";
import type { Conversation, User } from "../api";
import AccountMenu, { type SettingsTab } from "./AccountMenu";

interface Props {
  conversations: Conversation[] | null;
  activeId: string | null;
  user: User;
  error: string | null;
  collapsed: boolean;
  onToggle: () => void;
  onSelect: (id: string) => void;
  onNew: () => void;
  onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void;
  onOpenSettings: (tab: SettingsTab) => void;
  onSignOut: () => void;
}

const railButton = "flex h-9 w-9 items-center justify-center rounded-lg text-gray-600 hover:bg-gray-100";

function PanelIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round">
      <rect x="3" y="4" width="18" height="16" rx="2.5" />
      <path d="M9 4v16" />
    </svg>
  );
}

function PlusIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}

function when(iso: string): string {
  const d = new Date(iso);
  const today = new Date();
  if (d.toDateString() === today.toDateString()) return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  return d.toLocaleDateString([], { month: "short", day: "numeric", year: d.getFullYear() === today.getFullYear() ? undefined : "numeric" });
}

/** The signed-in person's chats, newest first, with New chat, rename and delete, and their account at the bottom.
 * Collapsed, it shrinks to a narrow strip so New chat and the account menu are always in reach. */
export default function ChatList(props: Props) {
  const { conversations, activeId, user, error, collapsed, onToggle, onSelect, onNew, onRename, onDelete, onOpenSettings, onSignOut } = props;
  const [editing, setEditing] = useState<string | null>(null);
  const [title, setTitle] = useState("");

  if (collapsed) {
    return (
      <aside className="relative z-20 flex w-14 shrink-0 flex-col items-center gap-1 border-r border-boba-200 bg-white py-3">
        <button type="button" onClick={onToggle} aria-label="Show chats" title="Show chats" className={railButton}>
          <PanelIcon />
        </button>
        <button type="button" onClick={onNew} aria-label="New chat" title="New chat" className={railButton}>
          <PlusIcon />
        </button>
        <div className="mt-auto">
          <AccountMenu user={user} compact onOpenSettings={onOpenSettings} onSignOut={onSignOut} />
        </div>
      </aside>
    );
  }

  function saveTitle(e: FormEvent, id: string) {
    e.preventDefault();
    if (title.trim()) onRename(id, title.trim());
    setEditing(null);
  }

  return (
    <aside className="absolute inset-y-0 left-0 z-20 flex w-72 max-w-full flex-col border-r border-boba-200 bg-white shadow-lg lg:relative lg:shrink-0 lg:shadow-none">
      <div className="flex items-center gap-2 p-3">
        <button
          type="button"
          onClick={onNew}
          className="flex-1 rounded-lg border border-boba-300 px-3 py-2 text-left text-sm font-medium hover:bg-boba-50"
        >
          + New chat
        </button>
        <button type="button" onClick={onToggle} aria-label="Hide chats" title="Hide chats" className={railButton}>
          <PanelIcon />
        </button>
      </div>
      <nav aria-label="Your chats" className="min-h-0 flex-1 overflow-y-auto px-2 pb-2">
        {error && <p className="m-2 text-sm text-red-700">{error}</p>}
        {conversations === null && !error && <p className="m-2 text-sm text-gray-500">Loading chats…</p>}
        {conversations?.length === 0 && <p className="m-2 text-sm text-gray-500">Your chats will appear here.</p>}
        <ul className="space-y-0.5">
          {conversations?.map((c) => (
            <li key={c.id} className={`group rounded-lg ${c.id === activeId ? "bg-boba-100" : "hover:bg-gray-50"}`}>
              {editing === c.id ? (
                <form onSubmit={(e) => saveTitle(e, c.id)} className="p-1">
                  <input
                    value={title}
                    onChange={(e) => setTitle(e.target.value.slice(0, 200))}
                    onBlur={(e) => saveTitle(e, c.id)}
                    onKeyDown={(e) => e.key === "Escape" && setEditing(null)}
                    aria-label="Chat name"
                    autoFocus
                    className="w-full rounded border border-boba-300 px-2 py-1 text-sm"
                  />
                </form>
              ) : (
                <div className="flex items-center">
                  <button
                    type="button"
                    onClick={() => onSelect(c.id)}
                    aria-current={c.id === activeId ? "page" : undefined}
                    className="min-w-0 flex-1 px-2.5 py-2 text-left"
                  >
                    <span className="block truncate text-sm">{c.title}</span>
                    <span className="block text-xs text-gray-500">{when(c.updated_at)}</span>
                  </button>
                  <span className="flex shrink-0 gap-2 pr-2 text-xs opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100">
                    <button
                      type="button"
                      onClick={() => {
                        setEditing(c.id);
                        setTitle(c.title);
                      }}
                      aria-label={`Rename ${c.title}`}
                      className="text-boba-700 hover:underline"
                    >
                      Rename
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        if (window.confirm(`Delete "${c.title}"? Its messages and concept images are removed for good.`)) onDelete(c.id);
                      }}
                      aria-label={`Delete ${c.title}`}
                      className="text-red-700 hover:underline"
                    >
                      Delete
                    </button>
                  </span>
                </div>
              )}
            </li>
          ))}
        </ul>
      </nav>
      <div className="border-t border-boba-200 p-2">
        <AccountMenu user={user} compact={false} onOpenSettings={onOpenSettings} onSignOut={onSignOut} />
      </div>
    </aside>
  );
}

import { useEffect, useRef, useState, type ReactNode } from "react";
import type { User } from "../api";

export type SettingsTab = "account" | "team" | "ai";

interface Props {
  user: User;
  compact: boolean; // the collapsed chat strip shows just the avatar
  onOpenSettings: (tab: SettingsTab) => void;
  onSignOut: () => void;
}

const icon = "h-4 w-4 shrink-0 text-gray-500";

export const Icons = {
  gear: (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={icon} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z" />
    </svg>
  ),
  team: (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={icon} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="9" cy="8" r="3.5" />
      <path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.6a3.5 3.5 0 0 1 0 6.8M18 14.2a6.5 6.5 0 0 1 3.5 5.8" />
    </svg>
  ),
  key: (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={icon} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="7.5" cy="15.5" r="4.5" />
      <path d="m10.7 12.3 9.8-9.8M17 6l3 3M14.5 8.5l2 2" />
    </svg>
  ),
  out: (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={icon} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" />
    </svg>
  ),
};

export function Avatar({ name }: { name: string }) {
  return (
    <span aria-hidden="true" className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-boba-600 text-sm font-semibold uppercase text-black">
      {name.slice(0, 1)}
    </span>
  );
}

function Item({ icon, children, onClick }: { icon: ReactNode; children: ReactNode; onClick: () => void }) {
  return (
    <button
      type="button"
      role="menuitem"
      onClick={onClick}
      className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-gray-100 focus:bg-gray-100 focus:outline-none"
    >
      {icon}
      {children}
    </button>
  );
}

/** The signed-in person at the bottom left. Opens a small menu for account settings and signing out. */
export default function AccountMenu({ user, compact, onOpenSettings, onSignOut }: Props) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const role = user.is_admin ? "Admin" : "Staff";

  useEffect(() => {
    if (!open) return;
    menuRef.current?.querySelector<HTMLButtonElement>("[role=menuitem]")?.focus();
    function outside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    function escape(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  function pick(action: () => void) {
    setOpen(false);
    action();
  }

  return (
    <div ref={ref} className="relative">
      {open && (
        <div
          ref={menuRef}
          role="menu"
          aria-label="Account"
          className="absolute bottom-full left-0 z-30 mb-2 w-64 rounded-xl border border-gray-200 bg-white p-1.5 shadow-lg"
        >
          <p className="truncate px-3 pb-1.5 pt-1 text-sm text-gray-500">{user.username}</p>
          <Item icon={Icons.gear} onClick={() => pick(() => onOpenSettings("account"))}>
            Settings
          </Item>
          {user.is_admin && (
            <>
              <Item icon={Icons.team} onClick={() => pick(() => onOpenSettings("team"))}>
                Manage team
              </Item>
              <Item icon={Icons.key} onClick={() => pick(() => onOpenSettings("ai"))}>
                AI settings
              </Item>
            </>
          )}
          <div className="my-1 border-t border-gray-200" />
          <Item icon={Icons.out} onClick={() => pick(onSignOut)}>
            Log out
          </Item>
        </div>
      )}
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={compact ? `Account: ${user.username}` : undefined}
        title={compact ? user.username : undefined}
        onClick={() => setOpen(!open)}
        className={`flex items-center gap-2.5 rounded-lg text-left hover:bg-gray-100 ${compact ? "p-1" : "w-full px-2 py-1.5"} ${open ? "bg-gray-100" : ""}`}
      >
        <Avatar name={user.username} />
        {!compact && (
          <>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{user.username}</span>
              <span className="block text-xs text-gray-500">{role}</span>
            </span>
            <svg viewBox="0 0 16 16" aria-hidden="true" className={`h-3.5 w-3.5 text-gray-400 transition-transform ${open ? "rotate-180" : ""}`}>
              <path d="M4 10l4-4 4 4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </>
        )}
      </button>
    </div>
  );
}

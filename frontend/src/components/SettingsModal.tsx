import { useEffect, useRef, type ReactNode } from "react";
import type { Health, User } from "../api";
import AccountsPanel from "./AccountsPanel";
import { Avatar, Icons, type SettingsTab } from "./AccountMenu";
import AiSettings from "./AiSettings";
import { ChangePasswordForm } from "./AuthScreen";

interface Props {
  tab: SettingsTab;
  user: User;
  health: Health | null;
  onTab: (tab: SettingsTab) => void;
  onClose: () => void;
  onSettingsSaved: () => void;
  onDemoChange: (on: boolean) => void;
}

const TABS: { id: SettingsTab; label: string; icon: ReactNode; adminOnly: boolean }[] = [
  { id: "account", label: "Account", icon: Icons.gear, adminOnly: false },
  { id: "team", label: "Team", icon: Icons.team, adminOnly: true },
  { id: "ai", label: "AI settings", icon: Icons.key, adminOnly: true },
];

function Section({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return (
    <section className="mb-8">
      <h3 className="font-semibold">{title}</h3>
      {intro && <p className="mt-0.5 text-sm text-gray-600">{intro}</p>}
      <div className="mt-3">{children}</div>
    </section>
  );
}

/** Account, team and AI settings in one window, like a chat app's Settings. Opened from the account menu. */
export default function SettingsModal({ tab, user, health, onTab, onClose, onSettingsSaved, onDemoChange }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const tabs = TABS.filter((t) => user.is_admin || !t.adminOnly);
  const shown = tabs.some((t) => t.id === tab) ? tab : "account";

  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal(); // the browser keeps focus inside and closes it on Escape
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby="settings-title"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()} // a click on the dimmed backdrop
      className="m-auto h-[min(40rem,calc(100dvh-2rem))] w-[min(52rem,calc(100vw-2rem))] overflow-hidden rounded-2xl border-0 bg-white p-0 text-black shadow-xl backdrop:bg-black/40"
    >
      <div className="flex h-full flex-col sm:flex-row">
        <nav aria-label="Settings sections" className="shrink-0 border-b border-gray-200 bg-gray-50 p-3 sm:w-52 sm:border-b-0 sm:border-r">
          <h2 id="settings-title" className="px-2 pb-3 pt-1 text-lg font-semibold">
            Settings
          </h2>
          <ul className="flex gap-1 sm:flex-col">
            {tabs.map((t) => (
              <li key={t.id}>
                <button
                  type="button"
                  aria-current={t.id === shown ? "page" : undefined}
                  onClick={() => onTab(t.id)}
                  className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-sm ${t.id === shown ? "bg-white font-medium shadow-sm" : "text-gray-700 hover:bg-gray-100"}`}
                >
                  {t.icon}
                  {t.label}
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <div className="relative min-h-0 flex-1 overflow-y-auto p-6">
          <button
            type="button"
            onClick={() => ref.current?.close()}
            aria-label="Close settings"
            className="absolute right-3 top-3 rounded-lg p-1.5 text-gray-500 hover:bg-gray-100"
          >
            <svg viewBox="0 0 16 16" aria-hidden="true" className="h-4 w-4">
              <path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
          </button>

          {shown === "account" && (
            <>
              <Section title="Profile">
                <div className="flex items-center gap-3 text-sm">
                  <Avatar name={user.username} />
                  <span>
                    <span className="block font-medium">{user.username}</span>
                    <span className="text-gray-600">
                      {user.is_admin ? "Admin" : "Staff"} · since {new Date(user.created_at).toLocaleDateString()}
                    </span>
                  </span>
                </div>
              </Section>
              <Section title="Password" intro="Only you know it. Your admin can set a temporary one if you forget it.">
                <div className="max-w-sm">
                  <ChangePasswordForm onChanged={() => undefined} />
                </div>
              </Section>
            </>
          )}

          {shown === "team" && user.is_admin && (
            <Section title="Team" intro="Everyone signs in with an account you make here. There is no public sign-up.">
              <div className="max-w-lg">
                <AccountsPanel me={user} />
              </div>
            </Section>
          )}

          {shown === "ai" && user.is_admin && (
            <>
              <Section title="Demo mode" intro="Example answers and placeholder images, with no key or cost.">
                <button
                  type="button"
                  onClick={() => onDemoChange(!health?.mock_mode)}
                  className="rounded-lg border border-boba-300 px-3 py-1 text-sm font-medium hover:bg-boba-50"
                >
                  {health?.mock_mode ? "Turn off demo mode" : "Turn on demo mode"}
                </button>
              </Section>
              <Section title="OpenAI" intro="The key and models the whole team uses. The key is never shown again after saving.">
                <div className="max-w-sm">
                  <AiSettings onSaved={onSettingsSaved} />
                </div>
              </Section>
            </>
          )}
        </div>
      </div>
    </dialog>
  );
}

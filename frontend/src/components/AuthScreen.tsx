import { useState, type FormEvent, type ReactNode } from "react";
import { changePassword, setupAdmin, signIn, type User } from "../api";

const MIN_PASSWORD = 8;
const input = "w-full rounded border border-boba-200 bg-white px-2 py-1.5 focus:border-boba-500 focus:outline-none";
const primary = "rounded-lg bg-boba-600 px-4 py-1.5 font-medium text-black hover:bg-boba-500 disabled:opacity-40";

export function Card({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-md rounded-2xl border-t-4 border-boba-600 bg-white p-6 shadow-sm">
        <img src="/wordmark.png" alt="Wushiland Boba" className="mb-4 h-10" />
        <h1 className="text-lg font-semibold">{title}</h1>
        {intro && <p className="mb-4 mt-1 text-sm text-gray-600">{intro}</p>}
        {children}
      </div>
    </main>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium">{label}</span>
      {children}
    </label>
  );
}

/** First launch (make the admin account) or the usual sign-in. */
export function SignInScreen({ setup, onSignedIn }: { setup: boolean; onSignedIn: (user: User) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mismatch = setup && confirm !== "" && confirm !== password;
  const ready = username.trim() && password && (!setup || (password.length >= MIN_PASSWORD && confirm === password));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { user } = setup ? await setupAdmin(username, password) : await signIn(username, password);
      onSignedIn(user);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <Card
      title={setup ? "Create the admin account" : "Sign in"}
      intro={
        setup
          ? "This is the first time the planner has been opened. The admin creates an account for each person on the team."
          : "Use the account your admin made for you."
      }
    >
      <form onSubmit={submit} className="space-y-3">
        <Field label="Username">
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoFocus className={input} />
        </Field>
        <Field label="Password">
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={setup ? "new-password" : "current-password"}
            className={input}
          />
        </Field>
        {setup && (
          <Field label="Password again">
            <input type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" className={input} />
          </Field>
        )}
        {setup && <p className="text-xs text-gray-600">At least {MIN_PASSWORD} characters. Usernames use lowercase letters, digits, dots, dashes or underscores.</p>}
        {mismatch && <p className="text-sm text-red-700">The passwords don't match.</p>}
        {error && <p className="text-sm text-red-700">{error}</p>}
        <button type="submit" disabled={busy || !ready} className={primary}>
          {setup ? "Create account" : "Sign in"}
        </button>
      </form>
    </Card>
  );
}

/** Change your own password. Used at first sign-in (temporary password) and from Brand tools > My account. */
export function ChangePasswordForm({ onChanged, currentLabel = "Current password" }: { onChanged: (user: User) => void; currentLabel?: string }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const mismatch = confirm !== "" && confirm !== next;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setDone(false);
    try {
      const { user } = await changePassword(current, next);
      setCurrent("");
      setNext("");
      setConfirm("");
      setDone(true);
      onChanged(user);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <Field label={currentLabel}>
        <input type="password" value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" className={input} />
      </Field>
      <Field label="New password">
        <input type="password" value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" className={input} />
      </Field>
      <Field label="New password again">
        <input type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" className={input} />
      </Field>
      <p className="text-xs text-gray-600">At least {MIN_PASSWORD} characters. Other browsers signed in as you will be signed out.</p>
      {mismatch && <p className="text-sm text-red-700">The new passwords don't match.</p>}
      {error && <p className="text-sm text-red-700">{error}</p>}
      {done && <p className="text-sm text-green-800">Password changed.</p>}
      <button type="submit" disabled={busy || !current || next.length < MIN_PASSWORD || confirm !== next} className={primary}>
        Change password
      </button>
    </form>
  );
}

import { useEffect, useState, type FormEvent } from "react";
import { createUser, deleteUser, getUsers, resetUserPassword, type User } from "../api";

const input = "w-full rounded border border-boba-200 bg-white px-2 py-1";

/** Admin only: make an account for each person, reset forgotten passwords, remove people who have left. */
export default function AccountsPanel({ me, onCount }: { me: User; onCount?: (n: number) => void }) {
  const [users, setUsers] = useState<User[] | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [isAdmin, setIsAdmin] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function reload() {
    try {
      const list = (await getUsers()).users;
      setUsers(list);
      onCount?.(list.length);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    reload();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const made = await createUser(username.trim(), password, isAdmin);
      setNotice(`Account "${made.username}" created. Give them the temporary password; they choose their own when they first sign in.`);
      setUsername("");
      setPassword("");
      setIsAdmin(false);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function onReset(u: User) {
    const temp = window.prompt(`New temporary password for ${u.username} (at least 8 characters). They will be signed out and must choose their own at next sign-in.`);
    if (!temp) return;
    setError(null);
    setNotice(null);
    try {
      await resetUserPassword(u.id, temp);
      setNotice(`${u.username} has a new temporary password.`);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function onRemove(u: User) {
    if (!window.confirm(`Remove ${u.username}? Their chats and concept images are deleted for good.`)) return;
    setError(null);
    setNotice(null);
    try {
      await deleteUser(u.id);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="space-y-3 text-sm">
      <form onSubmit={onCreate} className="space-y-2 rounded-lg bg-gray-50 p-3">
        <p className="font-medium">Add a person</p>
        <input value={username} onChange={(e) => setUsername(e.target.value.toLowerCase().slice(0, 40))} placeholder="Username, e.g. jamie" aria-label="Username" autoComplete="off" className={input} />
        <input value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Temporary password (8+ characters)" aria-label="Temporary password" autoComplete="new-password" className={input} />
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={isAdmin} onChange={(e) => setIsAdmin(e.target.checked)} />
          Admin (can manage accounts and AI settings)
        </label>
        <button
          type="submit"
          disabled={busy || username.trim().length < 3 || password.length < 8}
          className="rounded-lg bg-boba-600 px-3 py-1 font-medium text-black hover:bg-boba-500 disabled:opacity-40"
        >
          Create account
        </button>
      </form>
      {error && <p className="text-red-700">{error}</p>}
      {notice && <p className="text-green-800">{notice}</p>}
      <ul className="space-y-2">
        {users?.map((u) => (
          <li key={u.id} className="flex items-start justify-between gap-2 rounded-lg border border-boba-200 p-2.5">
            <span className="min-w-0">
              <span className="block truncate font-medium">
                {u.username}
                {u.id === me.id && <span className="font-normal text-gray-500"> (you)</span>}
              </span>
              <span className="text-xs text-gray-600">
                {u.is_admin ? "Admin" : "Staff"}
                {u.must_change_password && " · temporary password"}
              </span>
            </span>
            {u.id !== me.id && (
              <span className="shrink-0 space-x-3 text-xs">
                <button type="button" onClick={() => onReset(u)} className="text-boba-700 hover:underline">
                  Reset password
                </button>
                <button type="button" onClick={() => onRemove(u)} className="text-red-700 hover:underline">
                  Remove
                </button>
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

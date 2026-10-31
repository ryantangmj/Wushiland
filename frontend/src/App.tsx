import { useEffect, useState } from "react";
import { getHealth, sendChat, type DisplayMessage, type Health } from "./api";
import Chat from "./components/Chat";
import Sidebar from "./components/Sidebar";

export default function App() {
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [placeholderActive, setPlaceholderActive] = useState(false);

  useEffect(() => {
    getHealth()
      .then((h) => {
        setHealth(h);
        setPlaceholderActive(h.placeholder_data_active);
      })
      .catch((e: Error) => setHealthError(e.message));
  }, []);

  async function send(text: string) {
    const userMsg: DisplayMessage = { role: "user", content: text };
    const next = [...messages, userMsg];
    setMessages(next);
    setLoading(true);
    try {
      // The server is stateless: send the whole conversation (minus error notices) every time.
      const history = next.filter((m) => !m.error).map(({ role, content }) => ({ role, content }));
      const res = await sendChat(history);
      setPlaceholderActive(res.placeholder_data_active);
      setMessages([...next, { role: "assistant", content: res.answer, trace: res.trace }]);
    } catch (e) {
      setMessages([...next, { role: "assistant", content: (e as Error).message, error: true }]);
    } finally {
      setLoading(false);
    }
  }

  const latestAnswer = [...messages].reverse().find((m) => m.role === "assistant" && !m.error)?.content ?? null;

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center justify-between border-b border-boba-200 bg-boba-700 px-6 py-3 text-white">
        <div>
          <h1 className="text-xl font-semibold">Wushiland Content Planner</h1>
          <p className="text-sm text-boba-100">Static content drafts for Oakland · Local team drafts, HQ approves</p>
        </div>
        <div className="flex items-center gap-2 text-sm">
          {health?.mock_mode && <span className="rounded bg-amber-300 px-2 py-0.5 font-medium text-amber-950">Mock mode</span>}
        </div>
      </header>
      <div className="flex min-h-0 flex-1">
        <main className="flex min-w-0 flex-1 flex-col">
          <Chat messages={messages} loading={loading} onSend={send} />
        </main>
        <Sidebar placeholderActive={placeholderActive} healthError={healthError} latestAnswer={latestAnswer} />
      </div>
    </div>
  );
}

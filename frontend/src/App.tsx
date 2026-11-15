import { useEffect, useState } from "react";
import { getHealth, quitPlanner, sendChat, setDemoMode, type DisplayMessage, type Health } from "./api";
import AiSettings from "./components/AiSettings";
import Chat from "./components/Chat";
import Sidebar from "./components/Sidebar";

export default function App() {
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [placeholderActive, setPlaceholderActive] = useState(false);
  const [toolsOpen, setToolsOpen] = useState(() => window.innerWidth >= 1280); // closed by default in a split-screen window

  const [stopped, setStopped] = useState(false);

  function loadHealth() {
    getHealth()
      .then((h) => {
        setHealth(h);
        setPlaceholderActive(h.placeholder_data_active);
      })
      .catch((e: Error) => setHealthError(e.message));
  }

  useEffect(loadHealth, []);

  function changeDemo(on: boolean) {
    setDemoMode(on)
      .then(loadHealth)
      .catch((e: Error) => setHealthError(e.message));
  }

  function quit() {
    if (!window.confirm("Quit the planner? Your files are safe, but this chat will be cleared.")) return;
    quitPlanner()
      .then(() => setStopped(true))
      .catch((e: Error) => setHealthError(e.message));
  }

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

  if (stopped) {
    return (
      <main className="flex min-h-screen items-center justify-center p-4 text-center">
        <div>
          <img src="/wordmark.png" alt="Wushiland Boba" className="mx-auto mb-4 h-10" />
          <p className="font-semibold">The planner has stopped.</p>
          <p className="text-sm text-gray-600">You can close this tab. Open the app again to restart it.</p>
        </div>
      </main>
    );
  }

  if (health && !health.configured) {
    return (
      <main className="flex min-h-screen items-center justify-center p-4">
        <div className="w-full max-w-md rounded-2xl border-t-4 border-boba-600 bg-white p-6 shadow-sm">
          <img src="/wordmark.png" alt="Wushiland Boba" className="mb-4 h-10" />
          <h1 className="text-lg font-semibold">Connect the planner to OpenRouter</h1>
          <p className="mb-4 mt-1 text-sm text-gray-600">You only need to do this once. The planner uses OpenRouter to write drafts and make images.</p>
          <AiSettings onSaved={loadHealth} />
          <div className="mt-5 border-t border-boba-200 pt-4">
            <button type="button" onClick={() => changeDemo(true)} className="text-sm font-medium underline">
              Try demo mode
            </button>
            <p className="text-xs text-gray-600">No key needed. Answers are examples and images are placeholders.</p>
          </div>
        </div>
      </main>
    );
  }

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center justify-between gap-3 border-b-4 border-boba-600 bg-white px-4 py-2.5 sm:px-6">
        <div className="flex min-w-0 items-center gap-4">
          <img src="/wordmark.png" alt="Wushiland Boba" className="h-9 shrink-0" />
          <div className="min-w-0 border-l border-boba-200 pl-4">
            <h1 className="truncate font-semibold">Content Planner</h1>
            <p className="hidden truncate text-sm text-gray-600 sm:block">Ideas and drafts for the Oakland team</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2 text-sm">
          {health?.mock_mode && <span className="rounded bg-boba-100 px-2 py-0.5 font-medium">Demo mode</span>}
          <button
            type="button"
            aria-expanded={toolsOpen}
            onClick={() => setToolsOpen(!toolsOpen)}
            className="rounded-lg border border-boba-300 px-3 py-1 font-medium hover:bg-boba-50"
          >
            {toolsOpen ? "Hide tools" : "Brand tools"}
          </button>
          {health?.can_quit && (
            <button type="button" onClick={quit} className="rounded-lg px-2 py-1 text-gray-600 hover:bg-gray-100">
              Quit
            </button>
          )}
        </div>
      </header>
      <div className="relative flex min-h-0 flex-1">
        <main className="flex min-w-0 flex-1 flex-col">
          <Chat messages={messages} loading={loading} onSend={send} />
        </main>
        {toolsOpen && <Sidebar placeholderActive={placeholderActive} healthError={healthError} health={health} onSettingsSaved={loadHealth} onDemoChange={changeDemo} />}
      </div>
    </div>
  );
}

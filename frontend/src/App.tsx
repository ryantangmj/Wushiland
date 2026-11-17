import { useEffect, useRef, useState } from "react";
import {
  deleteConversation,
  getAuthStatus,
  getConversation,
  getConversations,
  getHealth,
  quitPlanner,
  renameConversation,
  sendChat,
  setDemoMode,
  setSignedOutHandler,
  signOut,
  type Conversation,
  type DisplayMessage,
  type Health,
  type User,
} from "./api";
import type { SettingsTab } from "./components/AccountMenu";
import AiSettings from "./components/AiSettings";
import { Card, ChangePasswordForm, SignInScreen } from "./components/AuthScreen";
import Chat from "./components/Chat";
import ChatList from "./components/ChatList";
import SettingsModal from "./components/SettingsModal";
import Sidebar from "./components/Sidebar";

interface AuthState {
  needsSetup: boolean;
  user: User | null;
}

/** The open chat lives in the address (#chat=<id>), so a refresh or a bookmark reopens it. */
function chatIdFromHash(): string | null {
  const m = /^#chat=([0-9a-f]{32})$/.exec(window.location.hash);
  return m ? m[1] : null;
}

function setChatHash(id: string | null) {
  const url = id ? `#chat=${id}` : window.location.pathname + window.location.search;
  window.history.replaceState(null, "", url);
}

export default function App() {
  const [auth, setAuth] = useState<AuthState | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [opening, setOpening] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [placeholderActive, setPlaceholderActive] = useState(false);
  const [toolsOpen, setToolsOpen] = useState(() => window.innerWidth >= 1280); // closed by default in a split-screen window
  const [chatsOpen, setChatsOpen] = useState(() => window.innerWidth >= 1024);
  const [settingsTab, setSettingsTab] = useState<SettingsTab | null>(null);
  const [stopped, setStopped] = useState(false);
  // Bumped whenever another chat is shown, so a slow reply for the old one never lands in the new one.
  const view = useRef(0);

  const user = auth?.user ?? null;
  const signedIn = Boolean(user && !user.must_change_password);

  function clearChats() {
    view.current += 1;
    setConversations(null);
    setActiveId(null);
    setMessages([]);
    setLoading(false);
    setHealth(null);
    setSettingsTab(null);
    setChatHash(null);
  }

  useEffect(() => {
    setSignedOutHandler(() => {
      setAuth({ needsSetup: false, user: null });
      clearChats();
    });
    getAuthStatus()
      .then((s) => setAuth({ needsSetup: s.needs_setup, user: s.user }))
      .catch((e: Error) => setAuthError(e.message));
  }, []);

  function loadHealth() {
    getHealth()
      .then((h) => {
        setHealth(h);
        setPlaceholderActive(h.placeholder_data_active);
      })
      .catch((e: Error) => setHealthError(e.message));
  }

  function loadConversations() {
    getConversations()
      .then((r) => {
        setConversations(r.conversations);
        setListError(null);
      })
      .catch((e: Error) => setListError(e.message));
  }

  useEffect(() => {
    if (!signedIn) return;
    loadHealth();
    loadConversations();
    const fromHash = chatIdFromHash();
    if (fromHash) openChat(fromHash);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signedIn, user?.id]);

  function closeChatsOnNarrowScreens() {
    if (window.innerWidth < 1024) setChatsOpen(false);
  }

  function openChat(id: string) {
    const token = ++view.current;
    setActiveId(id);
    setChatHash(id);
    setMessages([]);
    setLoading(false);
    setOpening(true);
    closeChatsOnNarrowScreens();
    getConversation(id)
      .then((c) => {
        if (view.current !== token) return;
        setMessages(c.messages.map(({ id, role, content, trace, images }) => ({ id, role, content, trace, images })));
      })
      .catch((e: Error) => {
        if (view.current !== token) return;
        setActiveId(null);
        setChatHash(null);
        setMessages([{ role: "assistant", content: e.message, error: true }]);
      })
      .finally(() => {
        if (view.current === token) setOpening(false);
      });
  }

  function newChat() {
    view.current += 1;
    setActiveId(null);
    setChatHash(null);
    setMessages([]);
    setLoading(false);
    setOpening(false);
    closeChatsOnNarrowScreens();
  }

  async function send(text: string) {
    const token = view.current;
    const conversationId = activeId;
    const next: DisplayMessage[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setLoading(true);
    try {
      // The server keeps the chat, so only the new message is sent.
      const res = await sendChat(conversationId, text);
      setPlaceholderActive(res.placeholder_data_active);
      setConversations((prev) => [res.conversation, ...(prev ?? []).filter((c) => c.id !== res.conversation.id)]);
      if (view.current !== token) return; // the person moved to another chat; this one is saved for later
      if (!conversationId) {
        setActiveId(res.conversation.id);
        setChatHash(res.conversation.id);
      }
      setMessages([
        ...next.slice(0, -1),
        { id: res.user_message_id, role: "user", content: text },
        { id: res.message_id, role: "assistant", content: res.answer, trace: res.trace, images: [] },
      ]);
    } catch (e) {
      if (view.current === token) setMessages([...next, { role: "assistant", content: (e as Error).message, error: true }]);
    } finally {
      if (view.current === token) setLoading(false);
    }
  }

  async function rename(id: string, title: string) {
    try {
      const updated = await renameConversation(id, title);
      setConversations((prev) => (prev ?? []).map((c) => (c.id === id ? updated : c)));
    } catch (e) {
      setListError((e as Error).message);
    }
  }

  async function remove(id: string) {
    try {
      await deleteConversation(id);
      setConversations((prev) => (prev ?? []).filter((c) => c.id !== id));
      if (id === activeId) newChat();
    } catch (e) {
      setListError((e as Error).message);
    }
  }

  async function doSignOut() {
    await signOut().catch(() => undefined);
    setAuth({ needsSetup: false, user: null });
    clearChats();
  }

  function changeDemo(on: boolean) {
    setDemoMode(on)
      .then(loadHealth)
      .catch((e: Error) => setHealthError(e.message));
  }

  function quit() {
    if (!window.confirm("Quit the planner? Your chats and files are saved.")) return;
    quitPlanner()
      .then(() => setStopped(true))
      .catch((e: Error) => setHealthError(e.message));
  }

  const signOutLink = (
    <button type="button" onClick={doSignOut} className="mt-4 text-sm text-gray-600 underline">
      Sign out
    </button>
  );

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

  if (authError) {
    return (
      <Card title="Can't open the planner">
        <p className="text-sm text-red-700">{authError}</p>
      </Card>
    );
  }

  if (!auth) return null; // a moment while the server says who is signed in

  if (!user) {
    return <SignInScreen setup={auth.needsSetup} onSignedIn={(u) => setAuth({ needsSetup: false, user: u })} />;
  }

  if (user.must_change_password) {
    return (
      <Card title="Choose your own password" intro="Your admin gave you a temporary password. Pick a new one that only you know.">
        <ChangePasswordForm currentLabel="Temporary password" onChanged={(u) => setAuth({ needsSetup: false, user: u })} />
        {signOutLink}
      </Card>
    );
  }

  if (health && !health.configured) {
    if (!user.is_admin) {
      return (
        <Card title="The planner isn't set up yet" intro="It still needs to be connected to OpenAI. Ask your admin to sign in and finish the setup.">
          {signOutLink}
        </Card>
      );
    }
    return (
      <Card title="Connect the planner to OpenAI" intro="You only need to do this once. The planner uses OpenAI to write drafts and make images.">
        <AiSettings onSaved={loadHealth} />
        <div className="mt-5 border-t border-boba-200 pt-4">
          <button type="button" onClick={() => changeDemo(true)} className="text-sm font-medium underline">
            Try demo mode
          </button>
          <p className="text-xs text-gray-600">No key needed. Answers are examples and images are placeholders.</p>
        </div>
      </Card>
    );
  }

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center justify-between gap-3 border-b-4 border-boba-600 bg-white px-4 py-2.5 sm:px-6">
        <div className="flex min-w-0 items-center gap-4">
          <img src="/wordmark.png" alt="Wushiland Boba" className="h-9 shrink-0" />
          <div className="min-w-0 border-l border-boba-200 pl-4">
            <h1 className="truncate font-semibold">Content Planner</h1>
            <p className="hidden truncate text-sm text-gray-600 md:block">Ideas and drafts for the Oakland team</p>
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
        <ChatList
          conversations={conversations}
          activeId={activeId}
          user={user}
          error={listError}
          collapsed={!chatsOpen}
          onToggle={() => setChatsOpen(!chatsOpen)}
          onSelect={openChat}
          onNew={newChat}
          onRename={rename}
          onDelete={remove}
          onOpenSettings={setSettingsTab}
          onSignOut={doSignOut}
        />
        <main className="flex min-w-0 flex-1 flex-col">
          {opening ? (
            <p className="mt-10 text-center text-gray-500">Opening chat…</p>
          ) : (
            <Chat messages={messages} loading={loading} onSend={send} />
          )}
        </main>
        {toolsOpen && (
          <Sidebar placeholderActive={placeholderActive} healthError={healthError} health={health} />
        )}
      </div>
      {settingsTab && (
        <SettingsModal
          tab={settingsTab}
          user={user}
          health={health}
          onTab={setSettingsTab}
          onClose={() => setSettingsTab(null)}
          onSettingsSaved={loadHealth}
          onDemoChange={changeDemo}
        />
      )}
    </div>
  );
}

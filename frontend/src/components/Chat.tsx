import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import type { DisplayMessage } from "../api";
import MessageBubble from "./MessageBubble";
import StarterPrompts from "./StarterPrompts";

interface Props {
  messages: DisplayMessage[];
  loading: boolean;
  onSend: (text: string) => void;
}

export default function Chat({ messages, loading, onSend }: Props) {
  const [input, setInput] = useState("");
  const [conceptBusy, setConceptBusy] = useState(false); // one concept request at a time
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  function submit(e?: FormEvent) {
    e?.preventDefault();
    const text = input.trim();
    if (!text || loading) return;
    setInput("");
    onSend(text);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  return (
    <>
      <div className="relative flex-1 overflow-y-auto px-4 py-4 sm:px-6">
        {messages.length === 0 && (
          <div className="mx-auto mt-10 max-w-2xl text-center text-boba-900">
            <p className="text-2xl font-semibold">What should we post this week?</p>
            <p className="mt-2 text-gray-600">
              Ask for a weekly plan, a caption or a brand check. Every recommendation cites the client rule behind it.
            </p>
          </div>
        )}
        <div className="mx-auto flex max-w-5xl flex-col gap-4">
          {messages.map((m, i) => (
            <MessageBubble key={m.id ?? `unsaved-${i}`} message={m} conceptBusy={conceptBusy} setConceptBusy={setConceptBusy} />
          ))}
          {loading && (
            <div className="self-start rounded-2xl bg-white px-4 py-3 text-gray-500 shadow-sm">
              Checking the calendar and rules…
            </div>
          )}
          <div ref={endRef} />
        </div>
      </div>
      <div className="border-t border-boba-200 bg-white px-6 py-3">
        <div className="mx-auto max-w-5xl">
          <StarterPrompts disabled={loading} onPick={onSend} />
          <form onSubmit={submit} className="mt-2 flex gap-2">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              rows={2}
              placeholder="e.g. Plan the week of Nov 16"
              className="flex-1 resize-none rounded-lg border border-boba-200 px-3 py-2 focus:border-boba-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="rounded-lg bg-boba-600 px-5 font-medium text-black hover:bg-boba-500 disabled:opacity-40"
            >
              Send
            </button>
          </form>
        </div>
      </div>
    </>
  );
}

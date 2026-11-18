import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { DisplayMessage, SavedImage } from "../api";
import ConceptForm from "./ConceptForm";
import ConceptImage from "./ConceptImage";
import DecisionPanel from "./DecisionPanel";

interface Props {
  message: DisplayMessage;
  conceptBusy: boolean;
  setConceptBusy: (b: boolean) => void;
}

/** Text under the "Draft copy:" label, up to the next labeled field. Empty if the answer has none. */
function draftCopy(answer: string): string {
  const m = /\*{0,2}Draft copy\b[^:\n]*:\*{0,2}:?/i.exec(answer);
  if (!m) return "";
  const rest = answer.slice(m.index + m[0].length);
  const next = /^\W*(why \(rules\)|hq approval|assumptions to confirm|email idea|promo idea)(?![a-z])/im.exec(rest);
  return (next ? rest.slice(0, next.index) : rest).trim();
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  async function copy() {
    await navigator.clipboard.writeText(text);
    setDone(true);
    window.setTimeout(() => setDone(false), 1500);
  }
  return (
    <button type="button" onClick={copy} className="rounded-lg border border-boba-300 px-3 py-1 text-sm font-medium text-boba-700 hover:bg-boba-50">
      {done ? "Copied" : label}
    </button>
  );
}

export default function MessageBubble({ message, conceptBusy, setConceptBusy }: Props) {
  const [images, setImages] = useState<SavedImage[]>(message.images ?? []);
  const [freshImageId, setFreshImageId] = useState<SavedImage["id"] | null>(null); // just generated: scroll to it
  if (message.role === "user") {
    return (
      <div className="max-w-[80%] self-end whitespace-pre-wrap rounded-2xl bg-boba-600 px-4 py-3 text-black">
        {message.content}
      </div>
    );
  }
  if (message.error) {
    return (
      <div className="self-start rounded-2xl border border-red-300 bg-red-50 px-4 py-3 text-red-800">
        <strong>Error:</strong> {message.content}
      </div>
    );
  }
  const draft = draftCopy(message.content);
  return (
    <div className="w-full self-start rounded-2xl bg-white px-5 py-4 shadow-sm">
      <div className="answer">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {draft && <CopyButton text={draft} label="Copy draft" />}
        <CopyButton text={message.content} label="Copy all" />
      </div>
      {draft && (
        <ConceptForm
          draft={draft}
          messageId={message.id}
          busy={conceptBusy}
          setBusy={setConceptBusy}
          onCreated={(img) => {
            setFreshImageId(img.id);
            setImages((prev) => [...prev, img]);
          }}
        />
      )}
      {/* Below the form, so a new image appears right under the Generate button instead of off-screen above it. */}
      {images.map((img) => (
        <ConceptImage key={img.id} image={img} scrollOnLoad={img.id === freshImageId} />
      ))}
      <DecisionPanel trace={message.trace ?? []} />
    </div>
  );
}

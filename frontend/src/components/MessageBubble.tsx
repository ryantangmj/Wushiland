import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { DisplayMessage } from "../api";
import ConceptForm from "./ConceptForm";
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

export default function MessageBubble({ message, conceptBusy, setConceptBusy }: Props) {
  if (message.role === "user") {
    return (
      <div className="max-w-[80%] self-end whitespace-pre-wrap rounded-2xl bg-boba-600 px-4 py-3 text-white">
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
      {draft && <ConceptForm answer={message.content} draft={draft} busy={conceptBusy} setBusy={setConceptBusy} />}
      <DecisionPanel trace={message.trace ?? []} />
    </div>
  );
}

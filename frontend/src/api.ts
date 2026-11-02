export type Role = "user" | "assistant";

export interface ChatMessage {
  role: Role;
  content: string;
}

export interface TraceItem {
  tool: string;
  arguments: Record<string, unknown>;
  result: unknown;
}

export interface DisplayMessage extends ChatMessage {
  trace?: TraceItem[];
  error?: boolean;
}

export interface ChatResponse {
  answer: string;
  trace: TraceItem[];
  placeholder_data_active: boolean;
}

export interface Health {
  status: string;
  mock_mode: boolean;
  placeholder_data_active: boolean;
}

export interface Rule {
  id: string;
  description: string;
  added?: boolean;
}

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new Error(`Cannot reach the backend at ${API_BASE}. Is uvicorn running?`);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
  }
  return body as T;
}

export const sendChat = (messages: ChatMessage[]) =>
  request<ChatResponse>("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages }),
  });

export type ConceptStyle = "hq_zen" | "local_bold" | "dark_premium";
export type ConceptFormat = "portrait" | "landscape" | "square";

export const BLOCK_LABELS = ["Headline", "Subheading", "Body", "Call to action"] as const;
export type BlockLabel = (typeof BLOCK_LABELS)[number];
export interface TextBlock {
  label: BlockLabel;
  text: string;
}

interface OfferFields {
  offer_id: string | null;
  offer_text: string | null;
  offer_start: string | null;
  offer_end: string | null;
}

export interface ConceptRequest extends OfferFields {
  post_idea: string;
  caption: string | null;
  text_blocks: TextBlock[];
  style: ConceptStyle;
  format: ConceptFormat;
}

export interface SuggestRequest extends OfferFields {
  post_idea: string;
  caption: string | null;
}

export interface SuggestResponse {
  blocks: TextBlock[];
  locked: { label: string; text: string }[];
  warnings: string[];
}

export interface ConceptResponse {
  image: string;
  image_prompt: string;
  style: string;
  format: string;
  size: string;
  watermarked: boolean;
  warnings: string[];
  trace: TraceItem[];
}

export interface Offer {
  id: string;
  name: string;
  start: string;
  end: string;
  confirmed: boolean;
}

/** Concept errors carry `message` (503) or `detail` (400, 422, 502); show whichever the server sent. */
async function conceptPost<T>(path: string, req: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
    });
  } catch {
    throw new Error(`Cannot reach the backend at ${API_BASE}. Is uvicorn running?`);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = body.message ?? body.detail;
    throw new Error(typeof msg === "string" ? `${msg} (${res.status})` : `Request failed (${res.status})`);
  }
  return body as T;
}

export const makeConcept = (req: ConceptRequest) => conceptPost<ConceptResponse>("/api/concept-image", req);
export const suggestConceptText = (req: SuggestRequest) => conceptPost<SuggestResponse>("/api/concept-text", req);

export const getOffers = () => request<{ today: string; offers: Offer[] }>("/api/offers");

export const getHealth = () => request<Health>("/api/health");

export const getRules = () => request<{ rules: Rule[] }>("/api/rules");

export const addRule = (rule: { id: string; description: string }) =>
  request<Rule>("/api/rules", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(rule),
  });

export const editRule = (id: string, description: string) =>
  request<Rule>(`/api/rules/${encodeURIComponent(id)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ description }),
  });

export const removeRule = (id: string) =>
  request<{ removed: string }>(`/api/rules/${encodeURIComponent(id)}`, { method: "DELETE" });

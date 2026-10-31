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
  source: string;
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

export interface ConceptRequest {
  post_idea: string;
  caption: string | null;
  headline: string | null;
  style: ConceptStyle;
  format: ConceptFormat;
  offer_id: string | null;
  offer_text: string | null;
  offer_start: string | null;
  offer_end: string | null;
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
export async function makeConcept(req: ConceptRequest): Promise<ConceptResponse> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/concept-image`, {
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
  return body as ConceptResponse;
}

export const getOffers = () => request<{ today: string; offers: Offer[] }>("/api/offers");

export const getHealth = () => request<Health>("/api/health");

export const getRules = () => request<{ rules: Rule[] }>("/api/rules");

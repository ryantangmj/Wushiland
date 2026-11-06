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
  configured: boolean;
  can_quit: boolean;
  chat_model: string | null;
  image_model: string | null;
}

export type RuleLevel = "must" | "guideline";

export interface Rule {
  id: string;
  description: string;
  added?: boolean;
  level?: RuleLevel;
}

// In the packaged app one server provides both the page and the API, so paths stay relative.
const API_BASE = import.meta.env.VITE_API_BASE ?? (import.meta.env.DEV ? "http://localhost:8000" : "");
const OFFLINE = "Can't reach the planner. Is its window still open?";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new Error(OFFLINE);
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

export type ConceptStyle = "hq_zen" | "local_bold" | "dark_premium" | "bright_studio" | "campus_pitt" | "campus_cmu";
export type ConceptFormat = "portrait" | "landscape" | "square";

export type LogoPosition = "top_left" | "top_right" | "bottom_left" | "bottom_right" | "bottom_center";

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
  logo: string | null;
  logo_position: LogoPosition;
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
    throw new Error(OFFLINE);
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

export const addRule = (rule: { id: string; description: string; level?: RuleLevel }) =>
  request<Rule>("/api/rules", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(rule),
  });

export const editRule = (id: string, description: string, level?: RuleLevel) =>
  request<Rule>(`/api/rules/${encodeURIComponent(id)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ description, level }),
  });

export const removeRule = (id: string) =>
  request<{ removed: string }>(`/api/rules/${encodeURIComponent(id)}`, { method: "DELETE" });

export type AssetKind = "logos" | "brand_kit" | "photos" | "past_ads";

export interface Asset {
  name: string;
  size: number;
}

export const assetUrl = (kind: AssetKind, name: string) => `${API_BASE}/api/assets/${kind}/${encodeURIComponent(name)}`;

export const getAssets = () => request<Record<AssetKind, Asset[]>>("/api/assets");

export function uploadAsset(kind: AssetKind, file: File) {
  const body = new FormData();
  body.append("file", file);
  return request<Asset>(`/api/assets/${kind}`, { method: "POST", body });
}

export const deleteAsset = (kind: AssetKind, name: string) =>
  request<{ removed: string }>(`/api/assets/${kind}/${encodeURIComponent(name)}`, { method: "DELETE" });

export const CALENDAR_TYPES = [
  { id: "city_event", label: "City event" },
  { id: "campus_event", label: "Campus event" },
  { id: "holiday", label: "Holiday" },
  { id: "culture", label: "Cultural date" },
  { id: "school_semester", label: "Classes in session" },
  { id: "school_break", label: "School break" },
  { id: "school_finals", label: "Finals" },
] as const;
export type CalendarType = (typeof CALENDAR_TYPES)[number]["id"];

export interface CalendarEntry {
  name: string;
  start: string;
  end: string;
  type: CalendarType;
  school: "both" | "cmu" | "pitt";
}

export interface CalendarSource {
  source: string;
  days: number;
  first: string;
  last: string;
}

export function previewCalendar(input: File | string) {
  const body = new FormData();
  if (typeof input === "string") body.append("text", input);
  else body.append("file", input);
  return request<{ entries: CalendarEntry[]; warnings: string[] }>("/api/calendar/preview", { method: "POST", body });
}

export const saveCalendar = (entries: CalendarEntry[], source: string) =>
  request<{ added_days: number; source: string }>("/api/calendar/entries", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ entries, source }),
  });

export const getCalendarSources = () => request<{ sources: CalendarSource[] }>("/api/calendar/sources");

export const removeCalendarSource = (source: string) =>
  request<{ removed_days: number }>(`/api/calendar/sources?source=${encodeURIComponent(source)}`, { method: "DELETE" });

export type GuideName = "brand_guide" | "visual_guide";

export const getGuide = (name: GuideName) => request<{ name: string; text: string }>(`/api/guides/${name}`);

export const saveGuide = (name: GuideName, text: string) =>
  request<{ name: string; text: string }>(`/api/guides/${name}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });

export interface AiSettings {
  key_set: boolean;
  key_hint: string | null;
  chat_model: string | null;
  image_model: string | null;
  image_quality: string;
}

export const getAiSettings = () => request<AiSettings>("/api/settings");

export const checkAiKey = (api_key: string | null) =>
  request<{ chat: string[]; image: string[] }>("/api/settings/models", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ api_key }),
  });

export const saveAiSettings = (body: { api_key: string | null; chat_model: string; image_model: string | null; image_quality: string }) =>
  request<AiSettings>("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

export const setDemoMode = (on: boolean) =>
  request<{ mock_mode: boolean }>("/api/settings/demo", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ on }),
  });

export const quitPlanner = () =>
  request<{ quitting: boolean }>("/api/quit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm: true }),
  });

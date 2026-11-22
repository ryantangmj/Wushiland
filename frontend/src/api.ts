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
  id?: number; // set once the server has saved the message
  trace?: TraceItem[];
  images?: SavedImage[];
  error?: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatResponse {
  conversation: Conversation;
  user_message_id: number;
  message_id: number;
  answer: string;
  trace: TraceItem[];
  placeholder_data_active: boolean;
}

export interface User {
  id: string;
  username: string;
  is_admin: boolean;
  must_change_password: boolean;
  created_at: string;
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

// Paths stay relative: the packaged app serves the page and the API together, and in development Vite forwards
// /api to the backend (vite.config.ts), so the sign-in cookie is always same-origin.
const API_BASE = import.meta.env.VITE_API_BASE ?? "";
const OFFLINE = "Can't reach the planner. Is its window still open?";

let onSignedOut: () => void = () => undefined;
/** Called when the server says the sign-in has ended (expired, signed out elsewhere, account removed). */
export function setSignedOutHandler(fn: () => void) {
  onSignedOut = fn;
}

async function send(path: string, init?: RequestInit): Promise<{ res: Response; body: Record<string, unknown> }> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { credentials: "include", ...init });
  } catch {
    throw new Error(OFFLINE);
  }
  const body = await res.json().catch(() => ({}));
  if (res.status === 401 && !path.startsWith("/api/auth/")) onSignedOut();
  return { res, body };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const { res, body } = await send(path, init);
  if (!res.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`);
  }
  return body as T;
}

const json = (method: string, data: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});

// ---------- sign-in and accounts ----------

export const getAuthStatus = () => request<{ needs_setup: boolean; user: User | null }>("/api/auth/status");
export const setupAdmin = (username: string, password: string) =>
  request<{ user: User }>("/api/auth/setup", json("POST", { username, password }));
export const signIn = (username: string, password: string) =>
  request<{ user: User }>("/api/auth/login", json("POST", { username, password }));
export const signOut = () => request<{ signed_out: boolean }>("/api/auth/logout", { method: "POST" });
export const changePassword = (current_password: string, new_password: string) =>
  request<{ user: User }>("/api/auth/password", json("POST", { current_password, new_password }));

export const getUsers = () => request<{ users: User[] }>("/api/users");
export const createUser = (username: string, password: string, is_admin: boolean) =>
  request<User>("/api/users", json("POST", { username, password, is_admin }));
export const resetUserPassword = (id: string, password: string) =>
  request<User>(`/api/users/${encodeURIComponent(id)}/password`, json("POST", { password }));
export const deleteUser = (id: string) => request<{ removed: string }>(`/api/users/${encodeURIComponent(id)}`, { method: "DELETE" });

// ---------- chats ----------

export interface SavedMessage {
  id: number;
  role: Role;
  content: string;
  trace: TraceItem[];
  created_at: string;
  images: SavedImage[];
}

/** Ask a question. With no conversationId the server starts a new chat and returns it. */
export const sendChat = (conversationId: string | null, message: string) =>
  request<ChatResponse>("/api/chat", json("POST", { conversation_id: conversationId, message }));
export const getConversations = () => request<{ conversations: Conversation[] }>("/api/conversations");
export const getConversation = (id: string) =>
  request<Conversation & { messages: SavedMessage[] }>(`/api/conversations/${encodeURIComponent(id)}`);
export const renameConversation = (id: string, title: string) =>
  request<Conversation>(`/api/conversations/${encodeURIComponent(id)}`, json("PATCH", { title }));
export const deleteConversation = (id: string) =>
  request<{ removed: string }>(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });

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
  message_id: number | null;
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

/** A concept image saved on the server. `url` is only readable by the person who made it. */
export interface SavedImage {
  id: string;
  url: string;
  message_id: number | null;
  created_at: string;
  image_prompt: string;
  style: string;
  format: string;
  size: string;
  watermarked: boolean;
  warnings: string[];
  trace: TraceItem[];
  layers: Layer[];
  editable: boolean; // false for images made before the editor, whose words are part of the picture
}

/** Positions and sizes are shares of the image width (x, w, size) or height (y), so layers fit any display size. */
export interface TextLayer {
  id: string;
  kind: "text";
  label: string;
  text: string;
  x: number;
  y: number;
  w: number; // text box width; lines wrap inside it
  size: number; // font size
  color: string;
  bold: boolean;
  caps: boolean;
  font: string;
  align: "left" | "center" | "right";
  locked: boolean; // offer lines: restyle and move only
}

export interface LogoLayer {
  id: string;
  kind: "logo";
  name: string;
  x: number;
  y: number;
  w: number;
}

export type Layer = TextLayer | LogoLayer;

export interface Fonts {
  default: string;
  allowed: string[];
  override: string[];
  allow_override: boolean;
}

export async function saveLayers(imageId: string, layers: Layer[]): Promise<SavedImage> {
  const { res, body } = await send(`/api/images/${encodeURIComponent(imageId)}/layers`, json("PUT", { layers }));
  if (!res.ok) {
    const d = body.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? "Some values are out of range." : `Save failed (${res.status})`);
  }
  return body as unknown as SavedImage;
}

export const getFonts = () => request<Fonts>("/api/fonts");
export const setFontOverride = (allow_override: boolean) => request<Fonts>("/api/fonts", json("PUT", { allow_override }));

export interface Offer {
  id: string;
  name: string;
  start: string;
  end: string;
  confirmed: boolean;
}

export const imageUrl = (img: SavedImage) => `${API_BASE}${img.url}`;

/** Concept errors carry `message` (503) or `detail` (400, 422, 502); show whichever the server sent. */
async function conceptPost<T>(path: string, req: unknown): Promise<T> {
  const { res, body } = await send(path, json("POST", req));
  if (!res.ok) {
    const msg = body.message ?? body.detail;
    throw new Error(typeof msg === "string" ? `${msg} (${res.status})` : `Request failed (${res.status})`);
  }
  return body as T;
}

export const makeConcept = (req: ConceptRequest) => conceptPost<SavedImage>("/api/concept-image", req);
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

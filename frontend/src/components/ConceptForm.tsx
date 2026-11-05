import { useEffect, useRef, useState } from "react";
import {
  BLOCK_LABELS,
  assetUrl,
  getAssets,
  getOffers,
  makeConcept,
  suggestConceptText,
  type ConceptFormat,
  type ConceptResponse,
  type ConceptStyle,
  type LogoPosition,
  type TextBlock,
} from "../api";
import DecisionPanel from "./DecisionPanel";

const STYLES: { id: ConceptStyle; label: string; hint: string }[] = [
  {
    id: "hq_zen",
    label: "HQ zen minimal",
    hint: "Calm, off-white studio, stone and moss props (Matcha Series look)",
  },
  {
    id: "local_bold",
    label: "Local bold yellow",
    hint: "Loud, friendly yellow promo with glossy cups",
  },
  {
    id: "dark_premium",
    label: "Dark premium",
    hint: "Dark wood and slate, whisk and matcha powder, crafted feel",
  },
  {
    id: "bright_studio",
    label: "Bright product photo",
    hint: "Soft daylight with fresh ingredients around the cups",
  },
  {
    id: "campus_pitt",
    label: "Pitt spirit",
    hint: "Blue and gold school colors, no university logos",
  },
  {
    id: "campus_cmu",
    label: "CMU spirit",
    hint: "Red, gray and tartan school colors, no university logos",
  },
];
const LOGO_POSITIONS: { id: LogoPosition; label: string }[] = [
  { id: "top_right", label: "Top right" },
  { id: "top_left", label: "Top left" },
  { id: "bottom_center", label: "Bottom center" },
  { id: "bottom_left", label: "Bottom left" },
  { id: "bottom_right", label: "Bottom right" },
];
const FORMATS: { id: ConceptFormat; label: string }[] = [
  { id: "portrait", label: "Portrait 9:16" },
  { id: "landscape", label: "Landscape 16:9" },
  { id: "square", label: "Square" },
];
const MAX_BLOCKS = 5;

/** First non-empty draft line, as a starting point for the post idea. */
function firstDraftLine(draft: string): string {
  const line =
    draft
      .split("\n")
      .map((l) => l.replace(/^\W*(\d+\.)?\s*/, "").trim())
      .find((l) => l.length > 0) ?? "";
  return line.replace(/^["“]|["”]$/g, "").slice(0, 500);
}

function tomorrow(iso: string): string {
  const d = new Date(`${iso}T12:00:00`);
  d.setDate(d.getDate() + 1);
  return d.toLocaleDateString("en-CA");
}

interface Props {
  draft: string;
  busy: boolean;
  setBusy: (b: boolean) => void;
}

export default function ConceptForm({ draft, busy, setBusy }: Props) {
  const [open, setOpen] = useState(false);
  // The picture description comes from the draft itself, so there is nothing for the user to type.
  const idea =
    firstDraftLine(draft) ||
    draft.trim().slice(0, 200) ||
    "Wushiland drink post";
  const [style, setStyle] = useState<ConceptStyle>("hq_zen");
  const [format, setFormat] = useState<ConceptFormat>("portrait");
  const [logos, setLogos] = useState<string[]>([]);
  const [logo, setLogo] = useState("");
  const [logoPosition, setLogoPosition] = useState<LogoPosition>("top_right");
  const [offerText, setOfferText] = useState("");
  const [offerStart, setOfferStart] = useState("");
  const [offerEnd, setOfferEnd] = useState("");
  const [serverToday, setServerToday] = useState("");
  const [blocks, setBlocks] = useState<TextBlock[]>([]);
  const [locked, setLocked] = useState<{ label: string; text: string }[]>([]);
  const [notes, setNotes] = useState<string[]>([]);
  const [suggesting, setSuggesting] = useState(false);
  const [mine, setMine] = useState(false); // this form is the one with an image request pending
  const [result, setResult] = useState<ConceptResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  const customOffer = offerText.trim() !== "";
  const offerFields = {
    offer_id: null, // offers are typed in: they are rarely planned far enough ahead to be on file
    offer_text: customOffer ? offerText.trim() : null,
    offer_start: customOffer ? offerStart || null : null,
    offer_end: customOffer ? offerEnd || null : null,
  };
  const offerIncomplete = customOffer && !offerStart;

  async function suggest() {
    setSuggesting(true);
    setError(null);
    try {
      const r = await suggestConceptText({
        post_idea: idea.trim(),
        caption: draft.trim().slice(0, 4000) || null,
        ...offerFields,
      });
      setBlocks(r.blocks);
      setLocked(r.locked);
      setNotes(r.warnings);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSuggesting(false);
    }
  }

  // On first open: learn the server's date (for "Tomorrow only"), then draft the text lines.
  useEffect(() => {
    if (!open || started.current) return;
    started.current = true;
    getOffers()
      .then((r) => setServerToday(r.today))
      .catch(() => undefined);
    getAssets()
      .then((r) => setLogos(r.logos.map((l) => l.name)))
      .catch(() => undefined);
    suggest();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  function changeOffer(next: () => void) {
    next();
    setLocked([]); // the offer lines shown below are stale until the text is suggested again
  }

  async function generate() {
    setBusy(true);
    setMine(true);
    setError(null);
    try {
      setResult(
        await makeConcept({
          post_idea: idea.trim(),
          caption: draft.trim().slice(0, 4000) || null,
          text_blocks: blocks
            .filter((b) => b.text.trim())
            .map((b) => ({ label: b.label, text: b.text.trim() })),
          style,
          format,
          logo: logo || null,
          logo_position: logoPosition,
          ...offerFields,
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      setMine(false);
    }
  }

  function setBlock(i: number, patch: Partial<TextBlock>) {
    setBlocks(blocks.map((b, j) => (j === i ? { ...b, ...patch } : b)));
  }

  return (
    <div className="mt-3">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="rounded-lg border border-boba-300 px-3 py-1.5 text-sm font-medium text-boba-700 hover:bg-boba-50"
      >
        Show a visual concept
      </button>
      {open && (
        <div className="mt-2 space-y-4 rounded-lg border border-boba-200 bg-boba-50/50 p-3 text-sm">
          <section className="space-y-2">
            <h3 className="font-semibold text-boba-900">
              1. Offer (optional)
            </h3>
            <div className="rounded border border-boba-200 bg-white p-2">
              <input
                value={offerText}
                onChange={(e) =>
                  changeOffer(() => setOfferText(e.target.value.slice(0, 200)))
                }
                placeholder="Leave empty for no offer, or type one, e.g. Buy one get one"
                className="w-full rounded border border-boba-200 px-2 py-1"
              />
              {offerText.trim() && (
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <label>
                    From{" "}
                    <input
                      type="date"
                      value={offerStart}
                      onChange={(e) =>
                        changeOffer(() => setOfferStart(e.target.value))
                      }
                      className="rounded border border-boba-200 px-1"
                    />
                  </label>
                  <label>
                    to{" "}
                    <input
                      type="date"
                      value={offerEnd}
                      min={offerStart}
                      onChange={(e) =>
                        changeOffer(() => setOfferEnd(e.target.value))
                      }
                      className="rounded border border-boba-200 px-1"
                    />
                  </label>
                  {serverToday && (
                    <button
                      type="button"
                      className="text-boba-700 underline"
                      onClick={() =>
                        changeOffer(() => {
                          const d = tomorrow(serverToday);
                          setOfferStart(d);
                          setOfferEnd(d);
                        })
                      }
                    >
                      Tomorrow only
                    </button>
                  )}
                </div>
              )}
              <span className="mt-1 block text-gray-600">
                Printed exactly as typed, with the dates spelled out by code.
              </span>
            </div>
          </section>

          <section className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-boba-900">
                2. Words on the image
              </h3>
              <button
                type="button"
                onClick={() => suggest()}
                disabled={suggesting || offerIncomplete}
                className="rounded border border-boba-300 px-2 py-0.5 text-boba-700 hover:bg-boba-50 disabled:opacity-40"
              >
                {suggesting
                  ? "Suggesting…"
                  : blocks.length || locked.length
                    ? "Suggest again"
                    : "Suggest text"}
              </button>
            </div>
            <p className="text-gray-600">
              Suggested from your draft. Edit, reword, add or remove lines. The
              picture gets exactly these words.
            </p>
            {blocks.map((b, i) => (
              <div key={i} className="flex gap-2">
                <select
                  value={b.label}
                  onChange={(e) =>
                    setBlock(i, { label: e.target.value as TextBlock["label"] })
                  }
                  className="w-36 shrink-0 rounded border border-boba-200 bg-white px-1 py-1"
                >
                  {BLOCK_LABELS.map((l) => (
                    <option key={l}>{l}</option>
                  ))}
                </select>
                <input
                  value={b.text}
                  onChange={(e) =>
                    setBlock(i, { text: e.target.value.slice(0, 120) })
                  }
                  className="min-w-0 flex-1 rounded border border-boba-200 bg-white px-2 py-1"
                />
                <button
                  type="button"
                  aria-label="Remove line"
                  onClick={() => setBlocks(blocks.filter((_, j) => j !== i))}
                  className="px-1 text-red-700"
                >
                  ✕
                </button>
              </div>
            ))}
            {locked.map((l) => (
              <div key={l.label} className="flex gap-2 text-gray-700">
                <span className="w-36 shrink-0 rounded bg-gray-100 px-2 py-1">
                  {l.label} 🔒
                </span>
                <span className="min-w-0 flex-1 rounded bg-gray-100 px-2 py-1">
                  {l.text}
                </span>
              </div>
            ))}
            {blocks.length < MAX_BLOCKS && (
              <button
                type="button"
                onClick={() =>
                  setBlocks([
                    ...blocks,
                    { label: blocks.length ? "Body" : "Headline", text: "" },
                  ])
                }
                className="text-boba-700 underline"
              >
                + Add a line
              </button>
            )}
            {customOffer && (
              <p className="text-xs text-gray-600">
                🔒 Offer lines are added by code from the offer, so they can't
                be reworded here. Offer wording, prices and dates can't go in
                the other lines.
              </p>
            )}
            {notes.map((n) => (
              <p key={n} className="text-xs text-amber-800">
                {n}
              </p>
            ))}
          </section>

          <section className="space-y-2">
            <h3 className="font-semibold text-boba-900">3. Look</h3>
            <fieldset>
              <legend className="sr-only">Style</legend>
              {STYLES.map((s) => (
                <label key={s.id} className="flex items-start gap-2 py-0.5">
                  <input
                    type="radio"
                    name={`style-${draft.length}`}
                    checked={style === s.id}
                    onChange={() => setStyle(s.id)}
                    className="mt-1"
                  />
                  <span>
                    <strong>{s.label}</strong>{" "}
                    <span className="text-gray-600">- {s.hint}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            <fieldset className="flex flex-wrap gap-4">
              <legend className="sr-only">Format</legend>
              {FORMATS.map((f) => (
                <label key={f.id} className="flex items-center gap-1">
                  <input
                    type="radio"
                    name={`format-${draft.length}`}
                    checked={format === f.id}
                    onChange={() => setFormat(f.id)}
                  />
                  {f.label}
                </label>
              ))}
            </fieldset>
          </section>

          <section className="space-y-2">
            <h3 className="font-semibold text-boba-900">4. Logo (optional)</h3>
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Logo"
                value={logo}
                onChange={(e) => setLogo(e.target.value)}
                className="rounded border border-boba-200 bg-white px-1 py-1"
              >
                <option value="">No logo</option>
                {logos.map((l) => (
                  <option key={l} value={l}>
                    {l}
                  </option>
                ))}
              </select>
              {logo && (
                <>
                  <select
                    aria-label="Logo position"
                    value={logoPosition}
                    onChange={(e) => setLogoPosition(e.target.value as LogoPosition)}
                    className="rounded border border-boba-200 bg-white px-1 py-1"
                  >
                    {LOGO_POSITIONS.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                  <img src={assetUrl("logos", logo)} alt="" className="h-8 rounded bg-gray-300 p-0.5" />
                </>
              )}
            </div>
            <p className="text-gray-600">
              Your exact logo file is placed on the finished image by code. AI never sees or redraws it.
            </p>
          </section>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={generate}
              disabled={busy || suggesting || offerIncomplete}
              className="rounded-lg bg-boba-600 px-4 py-1.5 font-medium text-black hover:bg-boba-500 disabled:opacity-40"
            >
              {mine ? "Generating…" : "Generate concept"}
            </button>
            {mine && (
              <span className="text-gray-600">Can take up to 2 minutes</span>
            )}
            {busy && !mine && (
              <span className="text-gray-600">
                Another concept is generating
              </span>
            )}
          </div>
          {error && (
            <p className="rounded border border-red-300 bg-red-50 px-2 py-1 text-red-800">
              <strong>Error:</strong> {error}
            </p>
          )}
          {result && (
            <div>
              <img
                src={result.image}
                alt="Concept image for inspiration"
                className="max-h-[32rem] rounded border border-boba-200"
              />
              <a
                href={result.image}
                download={`wushiland-concept-${result.style}-${result.format}.png`}
                className="mt-1 inline-block rounded-lg border border-boba-300 px-3 py-1 font-medium text-boba-700 hover:bg-boba-50"
              >
                Download
              </a>
              <DecisionPanel trace={result.trace}>
                <div className="text-sm">
                  <p className="font-medium">Image prompt</p>
                  <pre className="whitespace-pre-wrap rounded bg-white p-2 text-xs">
                    {result.image_prompt}
                  </pre>
                  {result.warnings.length > 0 && (
                    <ul className="mt-1 list-disc pl-5 text-amber-800">
                      {result.warnings.map((w) => (
                        <li key={w}>{w}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </DecisionPanel>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

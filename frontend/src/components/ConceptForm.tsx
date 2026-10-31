import { useEffect, useRef, useState } from "react";
import { getOffers, makeConcept, type ConceptFormat, type ConceptResponse, type ConceptStyle, type Offer } from "../api";
import DecisionPanel from "./DecisionPanel";

const STYLES: { id: ConceptStyle; label: string; hint: string }[] = [
  { id: "hq_zen", label: "HQ zen minimal", hint: "Calm, off-white studio, stone and moss props (Matcha Series look)" },
  { id: "local_bold", label: "Local bold yellow", hint: "Loud, friendly yellow promo with glossy cups" },
  { id: "dark_premium", label: "Dark premium", hint: "Dark wood and slate, whisk and matcha powder, crafted feel" },
];
const FORMATS: { id: ConceptFormat; label: string }[] = [
  { id: "portrait", label: "Portrait 9:16" },
  { id: "landscape", label: "Landscape 16:9" },
  { id: "square", label: "Square" },
];

/** First non-empty draft line, as a starting point for the post idea. */
function firstDraftLine(draft: string): string {
  const line = draft.split("\n").map((l) => l.replace(/^\W*(\d+\.)?\s*/, "").trim()).find((l) => l.length > 0) ?? "";
  return line.replace(/^["“]|["”]$/g, "").slice(0, 500);
}

function tomorrow(iso: string): string {
  const d = new Date(`${iso}T12:00:00`);
  d.setDate(d.getDate() + 1);
  return d.toLocaleDateString("en-CA");
}

/** Event name for the headline: the draft's opening phrase, up to the first sentence end or emoji.
 * Left empty if it is long or sounds like an offer (offer wording only ever comes from the offer record). */
function suggestHeadline(draft: string): string {
  const first = firstDraftLine(draft)
    .replace(/^[^()\n]*\)\s*:?\s*/, "") // a stray ")" left over from a label such as "Draft copy (no offer):"
    .replace(/[*_`#>]+/g, "") // markdown
    .split(/[.!?]|\p{Extended_Pictographic}/u)[0]
    .replace(/^[\s"'“”‘’:()-]+|[\s"'“”‘’:()-]+$/g, "");
  return first.length > 80 || /\b(bogo|free|voucher|discount|coupon|deal|buy|get)\b|[%$]/i.test(first) ? "" : first;
}

interface Props {
  answer: string;
  draft: string;
  busy: boolean;
  setBusy: (b: boolean) => void;
}

export default function ConceptForm({ answer, draft, busy, setBusy }: Props) {
  const [open, setOpen] = useState(false);
  const [idea, setIdea] = useState(() => firstDraftLine(draft));
  const [style, setStyle] = useState<ConceptStyle>("hq_zen");
  const [format, setFormat] = useState<ConceptFormat>("portrait");
  const [headline, setHeadline] = useState(() => suggestHeadline(draft));
  const [offerId, setOfferId] = useState("");
  const [offerText, setOfferText] = useState("");
  const [offerStart, setOfferStart] = useState("");
  const [offerEnd, setOfferEnd] = useState("");
  const [serverToday, setServerToday] = useState("");
  const autoPicked = useRef(false);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [mine, setMine] = useState(false); // this form is the one with a request pending
  const [result, setResult] = useState<ConceptResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) getOffers().then((r) => {
        setOffers(r.offers);
        setServerToday(r.today);
        // The answer cites the offer it used as [offer: id]; preselect it once, if it is still active or upcoming.
        const cited = [...answer.matchAll(/\[offer:\s*([a-z0-9_]+)\]/gi)].map((m) => m[1]);
        const hit = r.offers.find((o) => cited.includes(o.id));
        if (hit && !autoPicked.current) setOfferId(hit.id);
        autoPicked.current = true;
      }).catch(() => setOffers([]));
  }, [open]);

  async function generate() {
    setBusy(true);
    setMine(true);
    setError(null);
    try {
      setResult(
        await makeConcept({
          post_idea: idea.trim(),
          caption: draft.trim().slice(0, 4000) || null,
          headline: headline.trim() || null,
          style,
          format,
          offer_id: offerId || null,
          offer_text: !offerId && offerText.trim() ? offerText.trim() : null,
          offer_start: !offerId && offerText.trim() ? offerStart || null : null,
          offer_end: !offerId && offerText.trim() ? offerEnd || null : null,
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      setMine(false);
    }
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
        <div className="mt-2 space-y-3 rounded-lg border border-boba-200 bg-boba-50/50 p-3 text-sm">
          <label className="block">
            <span className="font-medium">Post idea (what the picture should be about)</span>
            <textarea
              value={idea}
              onChange={(e) => setIdea(e.target.value.slice(0, 500))}
              rows={2}
              className="mt-1 w-full resize-none rounded border border-boba-200 bg-white px-2 py-1"
            />
          </label>
          <label className="block">
            <span className="font-medium">Headline on the image (optional)</span>
            <input
              value={headline}
              onChange={(e) => setHeadline(e.target.value.slice(0, 80))}
              placeholder="e.g. The Matcha Series is back"
              className="mt-1 w-full rounded border border-boba-200 bg-white px-2 py-1"
            />
            <span className="block text-gray-600">
              Prefilled from your draft; edit freely. Printed exactly as typed. Offer text, dates and fine print come only from the selected offer.
            </span>
          </label>
          <fieldset>
            <legend className="font-medium">Style</legend>
            {STYLES.map((s) => (
              <label key={s.id} className="flex items-start gap-2 py-0.5">
                <input type="radio" name={`style-${draft.length}`} checked={style === s.id} onChange={() => setStyle(s.id)} className="mt-1" />
                <span><strong>{s.label}</strong> <span className="text-gray-600">- {s.hint}</span></span>
              </label>
            ))}
          </fieldset>
          <fieldset className="flex flex-wrap gap-4">
            <legend className="font-medium">Format</legend>
            {FORMATS.map((f) => (
              <label key={f.id} className="flex items-center gap-1">
                <input type="radio" name={`format-${draft.length}`} checked={format === f.id} onChange={() => setFormat(f.id)} />
                {f.label}
              </label>
            ))}
          </fieldset>
          <label className="block">
            <span className="font-medium">Offer</span>
            <select value={offerId} onChange={(e) => setOfferId(e.target.value)} className="ml-2 rounded border border-boba-200 bg-white px-2 py-1">
              <option value="">No offer shown</option>
              {offers.map((o) => (
                <option key={o.id} value={o.id}>{o.name} ({o.start} to {o.end}{o.confirmed ? "" : ", unconfirmed"})</option>
              ))}
            </select>
          </label>
          {!offerId && (
            <div className="rounded border border-boba-200 bg-white p-2">
              <p className="font-medium">Or type your own offer (not on file)</p>
              <input
                value={offerText}
                onChange={(e) => setOfferText(e.target.value.slice(0, 200))}
                placeholder="e.g. Buy one get one"
                className="mt-1 w-full rounded border border-boba-200 px-2 py-1"
              />
              {offerText.trim() && (
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <label>From <input type="date" value={offerStart} onChange={(e) => setOfferStart(e.target.value)} className="rounded border border-boba-200 px-1" /></label>
                  <label>to <input type="date" value={offerEnd} min={offerStart} onChange={(e) => setOfferEnd(e.target.value)} className="rounded border border-boba-200 px-1" /></label>
                  {serverToday && (
                    <button type="button" className="text-boba-700 underline" onClick={() => { const d = tomorrow(serverToday); setOfferStart(d); setOfferEnd(d); }}>
                      Tomorrow only
                    </button>
                  )}
                </div>
              )}
              <span className="block text-gray-600">Printed exactly as typed, with the dates spelled out by code. You supply the terms, so HQ must confirm them.</span>
            </div>
          )}
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={generate}
              disabled={busy || !idea.trim() || (!offerId && !!offerText.trim() && !offerStart)}
              className="rounded-lg bg-boba-600 px-4 py-1.5 font-medium text-white hover:bg-boba-700 disabled:opacity-40"
            >
              {mine ? "Generating…" : "Generate concept"}
            </button>
            {mine && <span className="text-gray-600">Can take up to 2 minutes</span>}
            {busy && !mine && <span className="text-gray-600">Another concept is generating</span>}
          </div>
          {error && <p className="rounded border border-red-300 bg-red-50 px-2 py-1 text-red-800"><strong>Error:</strong> {error}</p>}
          {result && (
            <div>
              <img src={result.image} alt="Concept image for inspiration" className="max-h-[32rem] rounded border border-boba-200" />
              <p className="mt-1 text-gray-700">Concept for inspiration only. Any text on it is drawn by the AI and can be misspelled: check every letter, number and date. Add the real logo in Canva or with HQ.</p>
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
                  <pre className="whitespace-pre-wrap rounded bg-white p-2 text-xs">{result.image_prompt}</pre>
                  {result.warnings.length > 0 && (
                    <ul className="mt-1 list-disc pl-5 text-amber-800">
                      {result.warnings.map((w) => <li key={w}>{w}</li>)}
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

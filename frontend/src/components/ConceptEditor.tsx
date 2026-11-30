import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import {
  BLOCK_LABELS,
  getAssets,
  getAuthStatus,
  getFonts,
  imageUrl,
  saveLayers,
  setFontOverride,
  type Fonts,
  type Layer,
  type SavedImage,
  type TextLayer,
} from "../api";
import { downloadCanvas, drawConcept, loadImage, loadLogos, type Box } from "../render";

const SWATCHES = [
  { color: "#FCE300", name: "Wushiland Yellow" },
  { color: "#1C1C1A", name: "Black" },
  { color: "#FFFFFF", name: "White" },
  { color: "#F5EFE0", name: "Cream" },
  { color: "#1F3D2B", name: "Deep green" },
  { color: "#7A8F1E", name: "Olive" },
  { color: "#E3C000", name: "Gold" },
];
const MAX_FREE_LINES = 5;
const MAX_LOGOS = 2;
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

interface Drag {
  mode: "move" | "scale" | "width"; // scale: corner, both directions; width: text box edge only
  id: string;
  startX: number;
  startY: number;
  orig: Layer;
  origBox: Box;
}

interface Props {
  image: SavedImage;
  onSaved: (image: SavedImage) => void;
  onClose: () => void;
}

/** Move, resize and restyle the words and logo on a concept. The background picture itself only changes by
 * generating again. */
export default function ConceptEditor({ image, onSaved, onClose }: Props) {
  const [layers, setLayers] = useState<Layer[]>(image.layers);
  const [selected, setSelected] = useState<string | null>(image.layers[0]?.id ?? null);
  const [bg, setBg] = useState<HTMLImageElement | null>(null);
  const [logoImgs, setLogoImgs] = useState<Record<string, HTMLImageElement>>({});
  const [logoNames, setLogoNames] = useState<string[]>([]);
  const [fonts, setFonts] = useState<Fonts | null>(null);
  const [isAdmin, setIsAdmin] = useState(false);
  const [boxes, setBoxes] = useState<Box[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drag = useRef<Drag | null>(null);

  useEffect(() => {
    loadImage(imageUrl(image)).then(setBg).catch((e) => setError(e.message));
    getFonts().then(setFonts).catch(() => undefined);
    getAssets()
      .then((r) => setLogoNames(r.logos.map((l) => l.name)))
      .catch(() => undefined);
    getAuthStatus()
      .then((r) => setIsAdmin(!!r.user?.is_admin))
      .catch(() => undefined);
  }, [image]);

  useEffect(() => {
    loadLogos(layers, logoImgs).then((next) => {
      if (Object.keys(next).length !== Object.keys(logoImgs).length) setLogoImgs(next);
    });
  }, [layers, logoImgs]);

  useEffect(() => {
    const ctx = canvasRef.current?.getContext("2d");
    if (ctx && bg) setBoxes(drawConcept(ctx, bg, logoImgs, layers));
  }, [bg, logoImgs, layers]);

  const W = bg?.naturalWidth ?? 1;
  const H = bg?.naturalHeight ?? 1;
  const current = layers.find((l) => l.id === selected) ?? null;
  const box = boxes.find((b) => b.id === selected);
  const freeLines = layers.filter((l) => l.kind === "text" && !l.locked).length;
  const logoCount = layers.filter((l) => l.kind === "logo").length;
  const fontChoices = fonts ? [...fonts.allowed, ...(fonts.allow_override ? fonts.override : [])] : [];

  function update(id: string, patch: Partial<TextLayer> | Partial<Layer>) {
    setLayers((ls) => ls.map((l) => (l.id === id ? ({ ...l, ...patch } as Layer) : l)));
  }

  /** Pointer position in image pixels (the canvas is shown scaled down). */
  function toImage(e: PointerEvent) {
    const rect = canvasRef.current!.getBoundingClientRect();
    return { x: ((e.clientX - rect.left) * W) / rect.width, y: ((e.clientY - rect.top) * H) / rect.height };
  }

  function startDrag(e: PointerEvent<HTMLElement>, mode: Drag["mode"], id: string) {
    const layer = layers.find((l) => l.id === id);
    const origBox = boxes.find((b) => b.id === id);
    if (!layer || !origBox) return;
    e.stopPropagation();
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    const p = toImage(e);
    drag.current = { mode, id, startX: p.x, startY: p.y, orig: layer, origBox };
  }

  function onCanvasDown(e: PointerEvent<HTMLDivElement>) {
    const p = toImage(e);
    const hit = [...boxes].reverse().find((b) => p.x >= b.x && p.x <= b.x + b.w && p.y >= b.y && p.y <= b.y + b.h);
    setSelected(hit?.id ?? null);
    if (hit) startDrag(e, "move", hit.id);
  }

  function onMove(e: PointerEvent<HTMLDivElement>) {
    const d = drag.current;
    if (!d) return;
    const p = toImage(e);
    const dx = (p.x - d.startX) / W;
    const dy = (p.y - d.startY) / H;
    if (d.mode === "move") {
      update(d.id, { x: clamp(d.orig.x + dx, 0, 0.98), y: clamp(d.orig.y + dy, 0, 0.98) });
    } else if (d.mode === "width") {
      update(d.id, { w: clamp(d.orig.w + dx, 0.03, 1 - d.orig.x) });
    } else {
      // Corner: dragging right, down or diagonally scales the whole item, keeping its proportions.
      const b = d.origBox;
      const want = (b.w + (p.x - d.startX) + b.h + (p.y - d.startY)) / (b.w + b.h);
      const s = Math.max(want, 0.03 / d.orig.w);
      // At the right edge the item slides left to make room. A logo stops at the full image width; text keeps
      // growing in size and wraps onto more lines once its box is full width.
      const w = Math.min(d.orig.w * s, 1);
      const x = Math.min(d.orig.x, 1 - w);
      if (d.orig.kind === "logo") update(d.id, { w, x });
      else update(d.id, { w, x, size: clamp(d.orig.size * s, 0.005, 0.3) });
    }
  }

  function onKey(e: KeyboardEvent<HTMLDivElement>) {
    if (!current) return;
    const step = e.shiftKey ? 0.02 : 0.004;
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, -step],
      ArrowDown: [0, step],
    };
    const m = moves[e.key];
    if (!m) return;
    e.preventDefault();
    update(current.id, { x: clamp(current.x + m[0], 0, 0.98), y: clamp(current.y + m[1], 0, 0.98) });
  }

  function addLine() {
    const id = `t${Date.now()}`;
    setLayers((ls) => [
      ...ls,
      {
        id,
        kind: "text",
        label: "Body",
        text: "New line",
        x: 0.1,
        y: 0.45,
        w: 0.8,
        size: 0.035,
        color: "#1C1C1A",
        bold: false,
        caps: false,
        font: fonts?.default ?? "Georgia",
        align: "center",
        locked: false,
      },
    ]);
    setSelected(id);
  }

  function addLogo() {
    const id = `logo${Date.now()}`;
    setLayers((ls) => [...ls, { id, kind: "logo", name: logoNames[0], x: 0.74, y: 0.04, w: 0.22 }]);
    setSelected(id);
  }

  async function save() {
    setSaving(true);
    setError(null);
    try {
      const saved = await saveLayers(image.id, layers);
      onSaved(saved);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }

  async function toggleOverride(on: boolean) {
    try {
      setFonts(await setFontOverride(on));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  // The selection box, in percent of the shown canvas, so it follows the canvas when the window is resized.
  const outline = box && {
    left: `${(box.x / W) * 100}%`,
    top: `${(box.y / H) * 100}%`,
    width: `${(box.w / W) * 100}%`,
    height: `${(box.h / H) * 100}%`,
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-label="Edit concept">
      <div className="flex max-h-full w-full max-w-5xl flex-col overflow-hidden rounded-xl bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-boba-200 px-4 py-2">
          <h2 className="font-semibold">Edit words and logo</h2>
          <button type="button" onClick={onClose} aria-label="Close editor" className="px-2 text-lg">
            ✕
          </button>
        </div>
        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-auto p-4 md:flex-row">
          <div className="flex min-w-0 flex-1 flex-col items-center">
            <div
              className="relative touch-none select-none outline-none focus-visible:ring-2 focus-visible:ring-boba-600"
              tabIndex={0}
              onPointerDown={onCanvasDown}
              onPointerMove={onMove}
              onPointerUp={() => (drag.current = null)}
              onKeyDown={onKey}
            >
              <canvas ref={canvasRef} className="block max-h-[70vh] max-w-full cursor-move rounded border border-boba-200" />
              {outline && (
                <div className="pointer-events-none absolute border-2 border-dashed border-sky-500" style={outline}>
                  <div
                    className="pointer-events-auto absolute -bottom-2 -right-2 h-4 w-4 cursor-nwse-resize rounded-sm border-2 border-white bg-sky-500"
                    title="Drag to make bigger or smaller"
                    onPointerDown={(e) => selected && startDrag(e, "scale", selected)}
                  />
                  {current?.kind === "text" && (
                    <div
                      className="pointer-events-auto absolute -right-1.5 top-1/2 h-6 w-3 -translate-y-1/2 cursor-ew-resize rounded-sm border-2 border-white bg-sky-500"
                      title="Drag to change the box width (where the words wrap)"
                      onPointerDown={(e) => selected && startDrag(e, "width", selected)}
                    />
                  )}
                </div>
              )}
            </div>
            <p className="mt-2 text-xs text-gray-600">
              Drag to move. Drag the blue corner in any direction to make it bigger or smaller; for text, the side
              handle changes only the box width. Arrow keys nudge (Shift for bigger steps). The background
              picture only changes by generating again with a different look or idea.
            </p>
          </div>

          <div className="w-full shrink-0 space-y-3 text-sm md:w-72">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={addLine}
                disabled={freeLines >= MAX_FREE_LINES}
                className="rounded border border-boba-300 px-2 py-1 hover:bg-boba-50 disabled:opacity-40"
              >
                + Text line
              </button>
              <button
                type="button"
                onClick={addLogo}
                disabled={!logoNames.length || logoCount >= MAX_LOGOS}
                className="rounded border border-boba-300 px-2 py-1 hover:bg-boba-50 disabled:opacity-40"
              >
                + Logo
              </button>
            </div>

            {!current && <p className="text-gray-600">Click a line of text or the logo to change it.</p>}

            {current?.kind === "text" && (
              <TextControls
                layer={current}
                fonts={fontChoices}
                onChange={(p) => update(current.id, p)}
                onDelete={() => setLayers((ls) => ls.filter((l) => l.id !== current.id))}
              />
            )}

            {current?.kind === "logo" && (
              <div className="space-y-2">
                <label className="block">
                  Logo
                  <select
                    value={current.name}
                    onChange={(e) => update(current.id, { name: e.target.value })}
                    className="mt-1 w-full rounded border border-boba-200 px-1 py-1"
                  >
                    {logoNames.map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  Size
                  <input
                    type="range"
                    min={0.05}
                    max={0.6}
                    step={0.005}
                    value={current.w}
                    onChange={(e) => update(current.id, { w: Number(e.target.value) })}
                    className="w-full"
                  />
                </label>
                <p className="text-xs text-gray-600">The logo keeps its shape and colors. Only its size and place change.</p>
                <button
                  type="button"
                  onClick={() => setLayers((ls) => ls.filter((l) => l.id !== current.id))}
                  className="text-red-700 underline"
                >
                  Remove logo
                </button>
              </div>
            )}

            {isAdmin && fonts && (
              <label className="flex items-start gap-2 border-t border-boba-200 pt-3 text-xs">
                <input
                  type="checkbox"
                  checked={fonts.allow_override}
                  onChange={(e) => toggleOverride(e.target.checked)}
                  className="mt-0.5"
                />
                <span>HQ allows fonts beyond the brand fonts (admin setting, applies to everyone)</span>
              </label>
            )}

            {error && <p className="rounded bg-red-50 p-2 text-red-800">{error}</p>}
          </div>
        </div>
        <div className="flex flex-wrap justify-end gap-2 border-t border-boba-200 px-4 py-3">
          <button
            type="button"
            onClick={() => setLayers(image.layers)}
            className="rounded-lg border border-boba-300 px-3 py-1.5 hover:bg-boba-50"
          >
            Undo changes
          </button>
          <button
            type="button"
            onClick={() => canvasRef.current && downloadCanvas(canvasRef.current, `wushiland-concept-${image.style}-${image.format}.png`)}
            className="rounded-lg border border-boba-300 px-3 py-1.5 hover:bg-boba-50"
          >
            Download PNG
          </button>
          <button
            type="button"
            onClick={save}
            disabled={saving}
            className="rounded-lg bg-boba-600 px-4 py-1.5 font-medium text-black hover:bg-boba-500 disabled:opacity-50"
          >
            {saving ? "Saving…" : "Save"}
          </button>
        </div>
      </div>
    </div>
  );
}

function TextControls({
  layer,
  fonts,
  onChange,
  onDelete,
}: {
  layer: TextLayer;
  fonts: string[];
  onChange: (p: Partial<TextLayer>) => void;
  onDelete: () => void;
}) {
  const fontList = fonts.includes(layer.font) ? fonts : [layer.font, ...fonts];
  return (
    <div className="space-y-2">
      {layer.locked ? (
        <p className="rounded bg-gray-100 px-2 py-1 text-gray-700">
          {layer.label} 🔒 <span className="text-xs">Comes from the offer: restyle or move it, but not reword it.</span>
        </p>
      ) : (
        <select
          aria-label="Kind of line"
          value={layer.label}
          onChange={(e) => onChange({ label: e.target.value })}
          className="w-full rounded border border-boba-200 px-1 py-1"
        >
          {BLOCK_LABELS.map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
      )}
      <textarea
        aria-label="Text"
        value={layer.text}
        disabled={layer.locked}
        maxLength={120}
        rows={2}
        onChange={(e) => onChange({ text: e.target.value })}
        className="w-full rounded border border-boba-200 px-2 py-1 disabled:bg-gray-100"
      />
      <label className="block">
        Font
        <select
          value={layer.font}
          onChange={(e) => onChange({ font: e.target.value })}
          className="mt-1 w-full rounded border border-boba-200 px-1 py-1"
          style={{ fontFamily: layer.font }}
        >
          {fontList.map((f) => (
            <option key={f} style={{ fontFamily: f }}>
              {f}
            </option>
          ))}
        </select>
      </label>
      <label className="block">
        Size
        <input
          type="range"
          min={0.01}
          max={0.15}
          step={0.001}
          value={layer.size}
          onChange={(e) => onChange({ size: Number(e.target.value) })}
          className="w-full"
        />
      </label>
      <label className="block">
        Box width
        <input
          type="range"
          min={0.1}
          max={1}
          step={0.01}
          value={layer.w}
          onChange={(e) => onChange({ w: Number(e.target.value) })}
          className="w-full"
        />
      </label>
      <div>
        <span>Color</span>
        <div className="mt-1 flex flex-wrap items-center gap-1">
          {SWATCHES.map((s) => (
            <button
              key={s.color}
              type="button"
              title={s.name}
              aria-label={s.name}
              onClick={() => onChange({ color: s.color })}
              className={`h-6 w-6 rounded border ${layer.color.toUpperCase() === s.color ? "ring-2 ring-sky-500" : "border-gray-300"}`}
              style={{ background: s.color }}
            />
          ))}
          <input
            type="color"
            aria-label="Custom color"
            value={layer.color}
            onChange={(e) => onChange({ color: e.target.value.toUpperCase() })}
            className="h-6 w-8"
          />
        </div>
      </div>
      <div className="flex flex-wrap gap-3">
        <label className="flex items-center gap-1">
          <input type="checkbox" checked={layer.bold} onChange={(e) => onChange({ bold: e.target.checked })} /> Bold
        </label>
        <label className="flex items-center gap-1">
          <input type="checkbox" checked={layer.caps} onChange={(e) => onChange({ caps: e.target.checked })} /> ALL CAPS
        </label>
      </div>
      <div className="flex gap-1" role="group" aria-label="Alignment">
        {(["left", "center", "right"] as const).map((a) => (
          <button
            key={a}
            type="button"
            onClick={() => onChange({ align: a })}
            className={`rounded border px-2 py-0.5 capitalize ${layer.align === a ? "border-boba-700 bg-boba-100" : "border-boba-200"}`}
          >
            {a}
          </button>
        ))}
      </div>
      {!layer.locked && (
        <button type="button" onClick={onDelete} className="text-red-700 underline">
          Remove line
        </button>
      )}
    </div>
  );
}

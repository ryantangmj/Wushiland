import { assetUrl, type Layer, type TextLayer } from "./api";

/** One drawing of a concept: the text-free background, then each text and logo layer on top. Used for the chat
 * preview, the editor and the downloaded PNG, so all three always match. */

export interface Box {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

export function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(`Could not load ${src}`));
    img.src = src;
  });
}

/** The logo files the layers use, loaded once each. */
export async function loadLogos(layers: Layer[], cache: Record<string, HTMLImageElement> = {}) {
  const names = layers.flatMap((l) => (l.kind === "logo" && !cache[l.name] ? [l.name] : []));
  const loaded = await Promise.all(names.map((n) => loadImage(assetUrl("logos", n)).catch(() => null)));
  const out = { ...cache };
  names.forEach((n, i) => {
    if (loaded[i]) out[n] = loaded[i];
  });
  return out;
}

export const fontCss = (l: TextLayer, width: number) =>
  // Exact (fractional) size: scaling text and box together then never changes where the words wrap.
  `${l.bold ? "bold " : ""}${Math.max(1, l.size * width).toFixed(2)}px "${l.font}", serif`;

/** Words wrapped to fit maxWidth. A word longer than the box gets its own line. Typed line breaks are kept. */
export function wrapText(ctx: CanvasRenderingContext2D, text: string, maxWidth: number): string[] {
  const lines: string[] = [];
  for (const para of text.split("\n")) {
    let line = "";
    for (const word of para.split(/\s+/).filter(Boolean)) {
      const next = line ? `${line} ${word}` : word;
      if (line && ctx.measureText(next).width > maxWidth) {
        lines.push(line);
        line = word;
      } else {
        line = next;
      }
    }
    lines.push(line);
  }
  return lines;
}

const LINE_HEIGHT = 1.2;

export function drawConcept(
  ctx: CanvasRenderingContext2D,
  background: HTMLImageElement,
  logos: Record<string, HTMLImageElement>,
  layers: Layer[],
): Box[] {
  const W = background.naturalWidth;
  const H = background.naturalHeight;
  ctx.canvas.width = W;
  ctx.canvas.height = H;
  ctx.drawImage(background, 0, 0, W, H);
  const boxes: Box[] = [];
  for (const l of layers) {
    const x = l.x * W;
    const y = l.y * H;
    const w = l.w * W;
    if (l.kind === "logo") {
      const img = logos[l.name];
      if (!img) continue;
      const h = (w * img.naturalHeight) / img.naturalWidth; // always proportional: the logo is never stretched
      ctx.drawImage(img, x, y, w, h);
      boxes.push({ id: l.id, x, y, w, h });
      continue;
    }
    ctx.font = fontCss(l, W);
    ctx.fillStyle = l.color;
    ctx.textBaseline = "top";
    ctx.textAlign = l.align;
    const lines = wrapText(ctx, l.caps ? l.text.toUpperCase() : l.text, w);
    const lh = l.size * W * LINE_HEIGHT;
    const tx = l.align === "left" ? x : l.align === "right" ? x + w : x + w / 2;
    lines.forEach((line, i) => ctx.fillText(line, tx, y + i * lh));
    boxes.push({ id: l.id, x, y, w, h: Math.max(lh, lines.length * lh) });
  }
  return boxes;
}

export function downloadCanvas(canvas: HTMLCanvasElement, filename: string) {
  canvas.toBlob((blob) => {
    if (!blob) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }, "image/png");
}

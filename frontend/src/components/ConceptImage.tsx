import { useEffect, useRef, useState } from "react";
import { imageUrl, type SavedImage } from "../api";
import { downloadCanvas, drawConcept, loadImage, loadLogos } from "../render";
import ConceptEditor from "./ConceptEditor";
import DecisionPanel from "./DecisionPanel";

/** One saved concept image, with its prompt and warnings. Shown under the chat answer it was made from.
 * The words and logo are layers drawn over the background here, and can be changed in the editor.
 * scrollOnLoad: the image was just generated, so bring it into view once it has loaded (and has its real height). */
export default function ConceptImage({ image: initial, scrollOnLoad = false }: { image: SavedImage; scrollOnLoad?: boolean }) {
  const [image, setImage] = useState(initial);
  const [editing, setEditing] = useState(false);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const src = imageUrl(image);
  const filename = `wushiland-concept-${image.style}-${image.format}.png`;

  useEffect(() => {
    if (!image.editable) return;
    let live = true;
    Promise.all([loadImage(src), loadLogos(image.layers)]).then(([bg, logos]) => {
      const canvas = canvasRef.current;
      const ctx = canvas?.getContext("2d");
      if (!live || !canvas || !ctx) return;
      drawConcept(ctx, bg, logos, image.layers);
      if (scrollOnLoad) canvas.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
    return () => {
      live = false;
    };
  }, [image, src, scrollOnLoad]);

  const button = "mt-1 inline-block rounded-lg border border-boba-300 px-3 py-1 font-medium text-boba-700 hover:bg-boba-50";
  return (
    <div className="mt-3 text-sm">
      {scrollOnLoad && <p className="mb-1 font-medium text-green-700">Concept ready</p>}
      {image.editable ? (
        <canvas
          ref={canvasRef}
          role="img"
          aria-label="Concept image for inspiration"
          className="max-h-[32rem] max-w-full rounded border border-boba-200"
        />
      ) : (
        <img
          src={src}
          alt="Concept image for inspiration"
          className="max-h-[32rem] rounded border border-boba-200"
          onLoad={(e) => {
            if (scrollOnLoad) e.currentTarget.scrollIntoView({ behavior: "smooth", block: "nearest" });
          }}
        />
      )}
      <div className="flex flex-wrap gap-2">
        {image.editable ? (
          <>
            <button type="button" onClick={() => setEditing(true)} className={button}>
              Edit words and logo
            </button>
            <button type="button" onClick={() => canvasRef.current && downloadCanvas(canvasRef.current, filename)} className={button}>
              Download
            </button>
          </>
        ) : (
          <a href={src} download={filename} className={button}>
            Download
          </a>
        )}
      </div>
      {editing && (
        <ConceptEditor
          image={image}
          onClose={() => setEditing(false)}
          onSaved={(saved) => {
            setImage(saved);
            setEditing(false);
          }}
        />
      )}
      <DecisionPanel trace={image.trace}>
        <div className="text-sm">
          <p className="font-medium">Image prompt</p>
          <pre className="whitespace-pre-wrap rounded bg-white p-2 text-xs">{image.image_prompt}</pre>
          {image.warnings.length > 0 && (
            <ul className="mt-1 list-disc pl-5 text-amber-800">
              {image.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          )}
        </div>
      </DecisionPanel>
    </div>
  );
}

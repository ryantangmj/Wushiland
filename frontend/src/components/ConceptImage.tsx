import { imageUrl, type SavedImage } from "../api";
import DecisionPanel from "./DecisionPanel";

/** One saved concept image, with its prompt and warnings. Shown under the chat answer it was made from.
 * scrollOnLoad: the image was just generated, so bring it into view once it has loaded (and has its real height). */
export default function ConceptImage({ image, scrollOnLoad = false }: { image: SavedImage; scrollOnLoad?: boolean }) {
  const src = imageUrl(image);
  return (
    <div className="mt-3 text-sm">
      {scrollOnLoad && <p className="mb-1 font-medium text-green-700">Concept ready</p>}
      <img
        src={src}
        alt="Concept image for inspiration"
        className="max-h-[32rem] rounded border border-boba-200"
        onLoad={(e) => {
          if (scrollOnLoad) e.currentTarget.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }}
      />
      <a
        href={src}
        download={`wushiland-concept-${image.style}-${image.format}.png`}
        className="mt-1 inline-block rounded-lg border border-boba-300 px-3 py-1 font-medium text-boba-700 hover:bg-boba-50"
      >
        Download
      </a>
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

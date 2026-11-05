import { useEffect, useState } from "react";
import { getGuide, saveGuide, type GuideName } from "../api";

const GUIDES: { id: GuideName; label: string }[] = [
  { id: "brand_guide", label: "Brand voice" },
  { id: "visual_guide", label: "Visual style" },
];

export default function GuideEditor() {
  const [name, setName] = useState<GuideName>("brand_guide");
  const [text, setText] = useState("");
  const [original, setOriginal] = useState("");
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    setStatus(null);
    getGuide(name)
      .then((g) => {
        if (!current) return;
        setText(g.text);
        setOriginal(g.text);
      })
      .catch((e: Error) => current && setStatus(e.message));
    return () => {
      current = false;
    };
  }, [name]);

  async function save() {
    try {
      await saveGuide(name, text);
      setOriginal(text);
      setStatus("Saved. New answers and images will use it.");
    } catch (e) {
      setStatus((e as Error).message);
    }
  }

  return (
    <div className="space-y-2 text-sm">
      <p className="text-gray-600">These are guidelines the AI follows. Change them whenever the brand evolves.</p>
      <div className="flex gap-3">
        {GUIDES.map((g) => (
          <label key={g.id} className="flex items-center gap-1">
            <input type="radio" name="guide" checked={name === g.id} onChange={() => setName(g.id)} />
            {g.label}
          </label>
        ))}
      </div>
      <textarea
        value={text}
        aria-label="Guide text"
        onChange={(e) => { setText(e.target.value.slice(0, 50000)); setStatus(null); }}
        rows={14}
        className="w-full rounded border border-boba-200 bg-white px-2 py-1 font-mono text-xs"
      />
      <button
        type="button"
        onClick={save}
        disabled={!text.trim() || text === original}
        className="rounded-lg bg-boba-600 px-3 py-1 font-medium text-black hover:bg-boba-500 disabled:opacity-40"
      >
        Save guide
      </button>
      {status && <p className="text-gray-700">{status}</p>}
    </div>
  );
}

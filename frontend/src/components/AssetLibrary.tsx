import { useEffect, useState, type ChangeEvent } from "react";
import { assetUrl, deleteAsset, getAssets, uploadAsset, type Asset, type AssetKind } from "../api";

const KINDS: { id: AssetKind; label: string; hint: string }[] = [
  { id: "logos", label: "Logos", hint: "Approved logos only. PNG with a transparent background works best." },
  { id: "brand_kit", label: "Brand kit", hint: "Color sheets, logo rules and other brand reference pages." },
  { id: "photos", label: "Photos", hint: "Product and ingredient photography." },
  { id: "past_ads", label: "Past ads", hint: "Earlier promotions, for reference." },
];

export default function AssetLibrary() {
  const [assets, setAssets] = useState<Record<AssetKind, Asset[]> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function reload() {
    try {
      setAssets(await getAssets());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    reload();
  }, []);

  async function onUpload(kind: AssetKind, e: ChangeEvent<HTMLInputElement>) {
    const files = [...(e.target.files ?? [])];
    e.target.value = "";
    setBusy(true);
    try {
      for (const file of files) await uploadAsset(kind, file);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function onDelete(kind: AssetKind, name: string) {
    if (!window.confirm(`Delete ${name} from this computer? This can't be undone.`)) return;
    try {
      await deleteAsset(kind, name);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="space-y-3 text-sm">
      <p className="text-gray-600">Files stay in this tool's data/assets folder. The tool doesn't upload them anywhere, and only logos are used on images.</p>
      {error && <p className="text-red-700">{error}</p>}
      {KINDS.map((k) => (
        <div key={k.id}>
          <div className="flex items-center justify-between">
            <p className="font-medium">{k.label}</p>
            <label className="cursor-pointer rounded border border-boba-300 px-2 py-0.5 hover:bg-boba-50">
              {busy ? "Uploading…" : "Upload"}
              <input type="file" multiple accept="image/png,image/jpeg,image/webp" className="sr-only" disabled={busy} onChange={(e) => onUpload(k.id, e)} />
            </label>
          </div>
          <p className="text-xs text-gray-600">{k.hint}</p>
          <ul className="mt-1 grid grid-cols-[repeat(auto-fill,minmax(5.5rem,1fr))] gap-2">
            {assets?.[k.id].map((a) => (
              <li key={a.name} className={`group relative rounded border border-boba-200 p-1 ${k.id === "logos" ? "bg-gray-400" : "bg-gray-100"}`} title={a.name}>
                <a href={assetUrl(k.id, a.name)} target="_blank" rel="noreferrer">
                  <img src={assetUrl(k.id, a.name)} alt={a.name} loading="lazy" className="h-16 w-full object-contain" />
                </a>
                <button
                  type="button"
                  aria-label={`Delete ${a.name}`}
                  onClick={() => onDelete(k.id, a.name)}
                  className="absolute right-0.5 top-0.5 rounded bg-white px-1 text-xs text-red-700 opacity-0 focus:opacity-100 group-hover:opacity-100"
                >
                  ✕
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

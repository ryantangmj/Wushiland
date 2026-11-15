import { useEffect, useState } from "react";
import { checkAiKey, getAiSettings, saveAiSettings, type AiSettings as Saved } from "../api";

const QUALITIES = ["low", "medium", "high", "auto"];
const field = "w-full rounded border border-boba-200 bg-white px-2 py-1";

function withCurrent(options: string[], current: string): string[] {
  return current && !options.includes(current) ? [current, ...options] : options;
}

export default function AiSettings({ onSaved }: { onSaved: () => void }) {
  const [saved, setSaved] = useState<Saved | null>(null);
  const [key, setKey] = useState("");
  const [chat, setChat] = useState("");
  const [image, setImage] = useState("");
  const [quality, setQuality] = useState("low");
  const [options, setOptions] = useState<{ chat: string[]; image: string[] } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    getAiSettings()
      .then((s) => {
        setSaved(s);
        setChat(s.chat_model ?? "");
        setImage(s.image_model ?? "");
        setQuality(s.image_quality);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  async function check() {
    setBusy(true);
    setError(null);
    setDone(false);
    try {
      setOptions(await checkAiKey(key.trim() || null));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      setSaved(await saveAiSettings({ api_key: key.trim() || null, chat_model: chat, image_model: image || null, image_quality: quality }));
      setKey("");
      setDone(true);
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const hasKey = !!key.trim() || !!saved?.key_set;

  return (
    <div className="space-y-3 text-sm">
      <label className="block">
        <span className="font-medium">OpenRouter API key</span>
        <input
          type="password"
          autoComplete="off"
          value={key}
          onChange={(e) => { setKey(e.target.value); setOptions(null); setDone(false); }}
          placeholder={saved?.key_set ? `Saved key ending ${saved.key_hint}` : "Paste your key"}
          className={`mt-1 ${field}`}
        />
        <span className="mt-1 block text-xs text-gray-600">
          Create one at openrouter.ai. It's saved in a file on this computer, and usage is billed to that account.
        </span>
      </label>

      <button
        type="button"
        onClick={check}
        disabled={busy || !hasKey}
        className="rounded-lg border border-boba-300 px-3 py-1 font-medium hover:bg-boba-50 disabled:opacity-40"
      >
        {busy && !options ? "Checking…" : "Check key"}
      </button>

      {options && (
        <>
          <label className="block">
            <span className="font-medium">Writing model</span>
            <select value={chat} onChange={(e) => setChat(e.target.value)} className={`mt-1 ${field}`}>
              <option value="">Choose a model</option>
              {withCurrent(options.chat, chat).map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-medium">Image model</span>
            <select value={image} onChange={(e) => setImage(e.target.value)} className={`mt-1 ${field}`}>
              <option value="">None (no concept images)</option>
              {withCurrent(options.image, image).map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
            {options.image.length === 0 && (
              <span className="mt-1 block text-xs text-amber-800">This account shows no image models. Check the model and provider permissions in OpenRouter.</span>
            )}
          </label>
          <label className="block">
            <span className="font-medium">Image quality</span>
            <select value={quality} onChange={(e) => setQuality(e.target.value)} className={`mt-1 ${field}`}>
              {QUALITIES.map((q) => (
                <option key={q}>{q}</option>
              ))}
            </select>
            <span className="mt-1 block text-xs text-gray-600">Higher quality costs more per image.</span>
          </label>
          <button
            type="button"
            onClick={save}
            disabled={busy || !chat}
            className="rounded-lg bg-boba-600 px-4 py-1.5 font-medium text-black hover:bg-boba-500 disabled:opacity-40"
          >
            Save
          </button>
        </>
      )}

      {error && <p className="text-red-700">{error}</p>}
      {done && <p className="text-green-700">Saved. New answers will use these settings.</p>}
    </div>
  );
}

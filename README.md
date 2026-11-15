# Wushiland Content Planner

A planner for social posts, emails, promos and concept images. Code works out the facts (dates, school status, offers, rules) and AI writes the wording.

| I want to... | Go to |
|---|---|
| Install it for the client | [Install the app](#install-the-app) |
| Show it without an OpenRouter key | [Demo mode](#demo-mode) |
| Make new Windows and Mac zips | [Build the app](#build-the-app) |
| Change the code | [Run it for development](#run-it-for-development) |

## Install the app

No Python, Node or terminal is needed. You need:

- The zip for your computer: `Wushiland Planner Windows.zip` or `Wushiland Planner Mac.zip`. To get them, see [Build the app](#build-the-app). The Mac zip is for Apple Silicon Macs (M1 or newer).
- An OpenRouter API account with a payment method, from [openrouter.ai](https://openrouter.ai). This is separate from ChatGPT, and usage is billed to that account. You can skip this for [demo mode](#demo-mode).

### Windows

1. Unzip the file and put the `Wushiland Planner` folder somewhere like Documents. Keep everything in it together.
2. Double-click `Wushiland Planner.exe`.
3. If Windows says it protected your PC, click **More info**, then **Run anyway**.
4. The planner opens in your browser. Leave the black window open while you work.
5. Follow [First-time setup](#first-time-setup).

To stop it, click **Quit** at the top right of the planner, or close the black window.

### Mac

1. Unzip the file and drag `Wushiland Planner` into Applications.
2. Double-click it. macOS will say it can't check the app for malware, so click **Done**.
3. Open **System Settings > Privacy & Security**, scroll down and click **Open Anyway**.
4. The planner opens in your browser.
5. Follow [First-time setup](#first-time-setup).

To stop it, click **Quit** at the top right of the planner. Closing the tab doesn't stop it; go to http://localhost:8765 to get back.

### First-time setup

1. On openrouter.ai, create an API key and copy it.
2. Paste it into the planner and click **Check key**.
3. Choose a writing model and an image model, then click **Save**.

Change these later under **Brand tools > AI settings**. If no image models appear, check the model and provider permissions in OpenRouter.

### Where files are kept

| | Windows | Mac |
|---|---|---|
| Folder | Inside the `Wushiland Planner` folder | `Wushiland Planner` in your home folder |
| `data/` | Logos, photos, past ads, rules, calendars, guides | Same |
| `outputs/` | Generated concept images | Same |
| `.env` | Settings, including the OpenRouter key | Same (a hidden file) |

**Back up** by copying `data/` and `outputs/`.

**To update on Windows:** quit, copy `data/`, `outputs/` and `.env` somewhere safe, replace the folder, then copy them back over the new ones.

**To update on Mac:** quit and replace the app in Applications. Your files are kept.

**Never share a folder that has a `.env` in it**, because it holds the OpenRouter key.

## Demo mode

Demo mode shows the tool with no key and no cost. Click **Try demo mode** on the setup screen, or use **Brand tools > AI settings**. The header shows a **Demo mode** badge while it's on.

- **Canned:** chat answers are examples, so use the starter prompts. Images are gray placeholders.
- **Real:** context cards, logo placement, asset uploads, rules, guides, and `.ics`, `.csv` and `.xlsx` calendar imports.
- **Unavailable:** reading PDFs and pasted calendars, which needs AI.

Changes made in demo mode are saved like any others.

## Build the app

A package can only be built on the system it's for, so GitHub builds both.

1. Commit and push your changes.
2. Tag the commit and push the tag. Each build needs a new tag name:
   ```bash
   git tag build-1
   ```
   ```bash
   git push origin build-1
   ```
3. Open the repo's **Actions** tab on GitHub and wait for **Build packages** to finish. It runs the tests, builds each app, then starts it and checks it works.
4. Open that run and download the zips from **Artifacts**.

To build for the computer you're on instead, with the virtual environment from below, run these from the repo root. The zip lands in `dist/`.

```bash
python -m pip install -r packaging/requirements.txt
```
```bash
python packaging/build.py
```
```bash
python packaging/smoke_test.py
```

Apps are unsigned, which is why Windows and macOS warn on first launch. Removing the warnings needs a Windows code-signing certificate and a paid Apple Developer account.

## Run it for development

You need Python 3.11+ and Node 20.19+ or 22.12+. Run these from the repo root.

**1. Install the backend**

Windows:
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
```
Mac:
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
```

**2. Install the frontend**

```bash
cd frontend
npm install
```

**3. Start both, each in its own terminal**

Backend on Windows, from `backend/`:
```powershell
$env:WUSHILAND_MOCK = "1"
..\.venv\Scripts\python -m uvicorn main:app --reload
```
Backend on Mac, from `backend/`:
```bash
WUSHILAND_MOCK=1 ../.venv/bin/python -m uvicorn main:app --reload
```
Frontend, from `frontend/`:
```bash
npm run dev
```

Open http://localhost:5173. Leave out `WUSHILAND_MOCK` to use real AI; the app then asks for a key, or you can copy `backend/.env.example` to `backend/.env` and fill it in.

**Tests:** run `python -m pytest tests` from the repo root with the virtual environment active. Manual cases are in `tests/test_cases.md`.

## Reference

**Keep this repo private.** `data/` contains client materials (calendar, offers, graphics and Instagram screenshots). No file in `data/` is ever sent to an image API; only text prompts are.

**Brand assets** live in `data/assets/` (`logos`, `brand_kit`, `photos`, `past_ads`), and the app's Brand tools panel adds and removes them. They are plain local files, so the whole tool can be zipped and handed over. Picked logos are placed on finished images by code, resized proportionally and otherwise untouched.

**Calendars** are imported in the Brand tools panel: `.ics`, `.csv` and `.xlsx` are read by code; PDFs and pasted text are read by the chat model. Every date is reviewed before saving to `data/events.csv`, and school periods there override `data/calendar.csv`. Remove an old year as one unit in the same panel.

**Guidelines.** Each rule is either "Must follow" or "Guideline", and the brand and visual guides are editable in the app.

**Environment variables** (set in `backend/.env` or the shell; real environment variables win):

| Variable | Meaning |
|---|---|
| `LLM_BACKEND` | `openrouter` (default) or `openai` for direct-OpenAI rollback. |
| `OPENROUTER_API_KEY` | OpenRouter key used when `LLM_BACKEND=openrouter`. Never commit it. |
| `OPENAI_API_KEY` | OpenAI key used only when `LLM_BACKEND=openai`. Never commit it. |
| `LLM_DEFAULT`, `LLM_CHEAP`, `LLM_STRONG` | Model IDs for the named chat roles. With OpenRouter, use IDs such as `openai/gpt-4.1-mini`; direct OpenAI strips the `openai/` prefix. |
| `LLM_FALLBACKS` | Optional comma-separated OpenRouter fallback model IDs. |
| `LLM_ALLOW_FALLBACKS`, `LLM_REQUIRE_PARAMETERS`, `LLM_DATA_COLLECTION`, `LLM_ZDR` | OpenRouter provider routing controls; defaults are `true`, `true`, `deny`, and `false`. |
| `LLM_TIMEOUT_SECONDS` | Per-request timeout in seconds; default `60`. |
| `WUSHILAND_IMAGE_MODEL` | Image model name for concept images. No default; unset gives a 503 from `/api/concept-image`. |
| `WUSHILAND_IMAGE_QUALITY` | Image quality, default `low`. |
| `WUSHILAND_TODAY` | `YYYY-MM-DD` override for "today" (tests, demos). Default: today in America/New_York. |
| `WUSHILAND_MOCK` | `1` = demo mode: canned answers and a drawn placeholder concept, no network calls. |

Concept images are staff inspiration only, saved to `outputs/concepts/` (git-ignored). If you give a headline or type an offer, those exact strings (offer text, dates and fine print copied from `offers.json`) are sent to the image model to draw; the model can still misspell them, so check every letter. The images carry no banner, so label them as concepts yourself.

# Wushiland Static-Content Planner (POC)
Chat planner for posts, emails and promos. Code computes the facts; the LLM only writes the wording. 

**Backend** (Python 3.11+, from the repo root):
1. `python3.11 -m venv .venv && source .venv/bin/activate && pip install -r backend/requirements.txt`
2. Live: `export OPENAI_API_KEY=... WUSHILAND_MODEL=<openai-model-name>`, or demo without a key: `export WUSHILAND_MOCK=1`
3. `cd backend && uvicorn main:app --reload` (serves http://localhost:8000)

**Frontend** (Node 20+): `cd frontend && npm install && npm run dev`, then open http://localhost:5173

**Tests**: `pytest tests` from the repo root. Manual cases are in `tests/test_cases.md`.

**Keep this repo private.** `data/` contains client materials (calendar, offers, graphics and Instagram screenshots). No file in `data/` is ever sent to an image API; only text prompts are.

**Brand assets** live in `data/assets/` (`logos`, `brand_kit`, `photos`, `past_ads`), and the app's Brand tools panel adds and removes them. They are plain local files, so the whole tool can be zipped and handed over. Picked logos are placed on finished images by code, resized proportionally and otherwise untouched.

**Calendars** are imported in the Brand tools panel: `.ics`, `.csv` and `.xlsx` are read by code; PDFs and pasted text are read by the chat model. Every date is reviewed before saving to `data/events.csv`, and school periods there override `data/calendar.csv`. Remove an old year as one unit in the same panel.

**Guidelines.** Each rule is either "Must follow" or "Guideline", and the brand and visual guides are editable in the app.

**Environment variables** (set in `backend/.env` or the shell; real environment variables win):

| Variable | Meaning |
|---|---|
| `OPENAI_API_KEY` | OpenAI key for chat and images. Never commit it. |
| `WUSHILAND_MODEL` | Chat model name. Required unless mock mode. |
| `WUSHILAND_IMAGE_MODEL` | Image model name for concept images. No default; unset gives a 503 from `/api/concept-image`. |
| `WUSHILAND_IMAGE_QUALITY` | Image quality, default `low`. |
| `WUSHILAND_TODAY` | `YYYY-MM-DD` override for "today" (tests, demos). Default: today in America/New_York. |
| `WUSHILAND_MOCK` | `1` = canned answers and a drawn placeholder concept, no network calls. |

Concept images are staff inspiration only, saved to `outputs/concepts/` (git-ignored). If you give a headline or type an offer, those exact strings (offer text, dates and fine print copied from `offers.json`) are sent to the image model to draw; the model can still misspell them, so check every letter. The images carry no banner, so label them as concepts yourself.

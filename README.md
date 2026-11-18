# Wushiland Content Planner

A planner for social posts, emails, promos and concept images. Code works out the facts (dates, school status, offers, rules) and AI writes the wording.

| I want to... | Go to |
|---|---|
| Install it for the client | [Install the app](#install-the-app) |
| Add staff accounts | [Accounts](#accounts) |
| Show it without an OpenAI key | [Demo mode](#demo-mode) |
| Make new Windows and Mac zips | [Build the app](#build-the-app) |
| Change the code | [Run it for development](#run-it-for-development) |
| Understand or test the AI | [docs/how-the-ai-works.md](docs/how-the-ai-works.md) and [evaluation/](evaluation/README.md) |

## Install the app

No Python, Node or terminal is needed. You need:

- The zip for your computer: `Wushiland Planner Windows.zip` or `Wushiland Planner Mac.zip`. To get them, see [Build the app](#build-the-app). The Mac zip is for Apple Silicon Macs (M1 or newer).
- An OpenAI API account with a payment method, from [platform.openai.com](https://platform.openai.com). This is separate from ChatGPT, and usage is billed to that account. You can skip this for [demo mode](#demo-mode).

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

1. The planner asks you to **create the admin account**. Pick a username and password; this person manages everyone else's accounts.
2. On platform.openai.com, create an API key and copy it.
3. Paste it into the planner and click **Check key**.
4. Choose a writing model and an image model, then click **Save**.
5. Add an account for each person on the team. See [Accounts](#accounts).

Change the AI settings later from the account menu (your name at the bottom left) > **AI settings** (admins only). If no image models appear, the OpenAI organization may need verifying in OpenAI's settings.

## Accounts

Everyone signs in. Each person sees only their own chats and the concept images made from them, and these are kept: close the tab, restart the computer, and they are still in the **Chats** list on the left.

- **There is no public sign-up.** The admin opens the account menu (their name at the bottom left) > **Manage team**, types a username and a temporary password, and gives both to the person.
- At their first sign-in they must choose their own password. Anyone can change theirs later under account menu > **Settings**.
- **Forgotten password:** the admin clicks **Reset password** to set a new temporary one. That person is signed out everywhere.
- **Someone leaves:** the admin clicks **Remove**. Their chats and concept images are deleted with the account. Admins can't remove their own account.
- Tick **Admin** when creating an account to let that person manage accounts and AI settings too. Rules, guides, assets and calendars (in **Brand tools**) are shared by the whole team, and everyone can edit them.
- Sign-ins last 30 days on each browser.

### Where files are kept

| | Windows | Mac |
|---|---|---|
| Folder | Inside the `Wushiland Planner` folder | `Wushiland Planner` in your home folder |
| `data/` | Logos, photos, past ads, rules, calendars, guides | Same |
| `outputs/` | Generated concept images | Same |
| `planner.db` | Accounts and chat history | Same |
| `.env` | Settings, including the OpenAI key | Same (a hidden file) |

**Back up** by copying `data/`, `outputs/` and `planner.db` while the planner is quit.

**To update on Windows:** quit, copy `data/`, `outputs/`, `planner.db` and `.env` somewhere safe, replace the folder, then copy them back over the new ones.

**To update on Mac:** quit and replace the app in Applications. Your files are kept.

**Never share a folder that has a `.env` or `planner.db` in it.** The first holds the OpenAI key; the second holds everyone's chats (passwords are stored only as hashes).

## Demo mode

Demo mode shows the tool with no key and no cost. Click **Try demo mode** on the setup screen, or use account menu > **AI settings** (admins only). The header shows a **Demo mode** badge while it's on.

- **Canned:** chat answers are examples, so use the starter prompts. Suggested image text is a fixed example, and images are plain drawn placeholders.
- **Real:** context cards, the rule-based brand check (without the AI rewrite), logo placement, asset uploads, rules, guides, and `.ics`, `.csv` and `.xlsx` calendar imports.
- **Needs AI:** reading PDF, text and pasted calendars. With no key saved this shows an error. If a key *is* saved, these still use OpenAI and are billed, even in demo mode.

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

Open http://localhost:5173. Vite forwards `/api` to the backend on port 8000, so sign-in cookies work as in the packaged app. The first visit asks you to create the admin account; development accounts and chats go in `planner.db` at the repo root (git-ignored), so delete that file to start over. Leave out `WUSHILAND_MOCK` to use real AI; the app then asks for a key, or you can copy `backend/.env.example` to `backend/.env` and fill it in. Turning demo mode on or off in the app saves `WUSHILAND_MOCK` to `backend/.env`, so check there if the mode isn't what you expect.

**Tests:** run `python -m pytest tests` from the repo root with the virtual environment active. Manual cases are in `tests/test_cases.md`. The AI evaluation (a recorded live run, guardrails on vs off, and staff ratings) is in `evaluation/`; those scripts call the real model and are billed.

## Reference

**Keep this repo private.** `data/` contains client materials (calendar, offers, graphics and Instagram screenshots). No file in `data/` is ever sent to an image API; only text prompts are. Text from the rules, brand and visual guides and sample posts is sent to the chat model as part of its instructions.

**Brand assets** live in `data/assets/` (`logos`, `brand_kit`, `photos`, `past_ads`), and the app's Brand tools panel adds and removes them. They are plain local files, so the whole tool can be zipped and handed over. Picked logos are placed on finished images by code, resized proportionally and otherwise untouched.

**Calendars** are imported in the Brand tools panel: `.ics`, `.csv`, `.xlsx` and `.xls` are read by code; PDFs, `.txt`/`.md` files and pasted text are read by the chat model (only the first 30,000 characters), and code then checks every date. Every date is reviewed before saving to `data/events.csv`, and school periods there override `data/calendar.csv`. Remove an old year as one unit in the same panel.

**Skills.** The chat planner, brand check and concept images each have their own folder in `skills/` (the calendar-reading prompt is still in `backend/calendars.py`):

```
skills/
├── content-planner/   the chat planner
│   ├── SKILL.md            system prompt (fields like {today} and {brand_guide} are filled in by code)
│   ├── scripts/agent.py    tool loop, 6 tool definitions, offer guard, citation check, demo-mode answers
│   └── references/         few-shot.json, mock-answers/*.md (one demo answer per file)
├── brand-check/       rule-based draft check + AI rewrite
│   ├── SKILL.md            rewrite prompt
│   └── scripts/brand.py
└── concept-image/     image-prompt writer and on-graphic text
    ├── SKILL.md            image-prompt instructions
    ├── scripts/concept.py
    └── references/suggest-text.md
```

`SKILL.md` starts with frontmatter (`name` must match the folder, plus a `description`; `data` lists the files in `data/` it reads). To change what the AI is told, edit the `SKILL.md` or reference file; no Python change is needed. Modules in `scripts/` are imported by name (`import agent`) because `backend/paths.py` puts each `scripts/` folder on the path, and `backend/skills.py` loads the text. Files staff edit in the app (rules, guides, logos and photos) stay in `data/`, so skills have no `assets/` folder: `data/` is kept across updates, while `skills/` ships inside the app.

**Guidelines.** Each rule is either "Must follow" or "Guideline", and the brand and visual guides are editable in the app.

**Environment variables** (set in `backend/.env` or the shell; real environment variables win):

| Variable | Meaning |
|---|---|
| `OPENAI_API_KEY` | OpenAI key for chat and images. Never commit it. |
| `WUSHILAND_MODEL` | Chat model name. Without it the app opens its setup screen. |
| `WUSHILAND_IMAGE_MODEL` | Image model name for concept images. No default; unset gives a 503 from `/api/concept-image`. |
| `WUSHILAND_IMAGE_QUALITY` | Image quality, default `low`. |
| `WUSHILAND_TODAY` | `YYYY-MM-DD` override for "today" (tests, demos). Default: today in America/New_York. |
| `WUSHILAND_MOCK` | `1` = demo mode: canned answers and a drawn placeholder concept. No network calls, except PDF and pasted calendar imports when a key is saved. |
| `WUSHILAND_NO_BROWSER` | `1` = the packaged app doesn't open a browser when it starts (used by `packaging/smoke_test.py`). |
| `WUSHILAND_DATABASE_URL` | Where accounts and chats are kept. Default: the `planner.db` SQLite file. Any SQLAlchemy URL works, e.g. `postgresql+psycopg://user:pass@host/planner` once hosted (install that driver too). |
| `WUSHILAND_SECURE_COOKIES` | `1` = sign-in cookies are sent over HTTPS only. Set it when hosted behind an HTTPS proxy that talks plain HTTP to the app. |

Concept images are staff inspiration only, saved to `outputs/concepts/` (git-ignored) and linked to the chat answer they were made from, so only the person who made one can open it. If you add text lines or an offer, those exact strings are sent to the image model to draw (for an offer on file, the offer line, dates and fine print copied word for word from `offers.json`; for typed terms, what you typed, with no fine print); the model can still misspell them, so check every letter. The images carry no banner, so label them as concepts yourself.

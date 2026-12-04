# Wushiland Content Planner

**Code decides the facts, the model decides the wording.** This is a guarded, tool-calling AI agent that plans social posts, emails and promo concepts for a local bubble-tea store near Carnegie Mellon (CMU) and the University of Pittsburgh (Pitt).

Group 17 · Intro to AI final project · Carnegie Mellon University, Heinz College · Fall 2026

[![Project poster](docs/images/poster.png)](docs/poster.pdf)

*The project poster. Click it for the [PDF](docs/poster.pdf).*

| I want to... | Go to |
|---|---|
| Read the project report | [Problem](#1-problem-and-business-value) · [Scope](#2-scope) · [Features](#3-solution-and-core-features) · [How the AI works](#4-how-the-ai-works) · [Evaluation](#5-evaluation) · [Responsible AI](#6-responsible-ai) · [Research paper](#7-research-paper) · [Lessons](#8-what-we-learned) · [What's next](#9-whats-next) · [Team](#10-team) · [References](#11-references) |
| Run the code demo | [Run the code demo](#run-the-code-demo) |
| See why there is no public link | [Hosting: runs locally by design](#hosting-runs-locally-by-design) |
| Install it for the client | [Install the app](#install-the-app) |
| Add staff accounts | [Accounts](#accounts) |
| Show it without an OpenAI key | [Demo mode](#demo-mode) |
| Make new Windows and Mac zips | [Build the app](#build-the-app) |
| Change the code | [Run it for development](#run-it-for-development) |
| See the full AI write-up and test scripts | [docs/how-the-ai-works.md](docs/how-the-ai-works.md) and [evaluation/](evaluation/README.md) |
| See the project board | [Kanban board](https://github.com/users/ryantangmj/projects/1) |

---

## 1. Problem and business value

The store plans its own Instagram posts, stories and emails every week. To get them right, part-time staff have to track a lot at once:

- **School calendars:** CMU and Pitt semesters, finals and breaks, which decide whether students are around.
- **Seasons:** for example, when hot drinks should lead.
- **Local events:** commencements, holidays and campus events.
- **Offers:** which deals are live, with their exact terms and fine print.
- **Brand rules from HQ:** no health claims, no competitor comparisons, the right voice, and HQ approval before anything is posted.

| Opportunity | Challenge |
|---|---|
| Weekly planning by part-time staff goes from hours to minutes | General chatbots invent deals and get dates wrong |
| Posts are timed to finals, breaks and campus events | Health and competitor claims break HQ rules |
| A consistent voice that fits the brand guide | Every draft still needs HQ approval |
| Staff can edit the rules, guides, logos and calendars themselves, with no developer needed | There is no sales data, so sales lift can't be measured |
| | Each AI request costs money (OpenAI usage is billed to the client's account) |

The main risk for the client is not bad wording. It is a **wrong fact in public**: a deal that doesn't exist, an expired offer promoted as live, or a health claim HQ never approved. Our design is built around preventing that.

## 2. Scope

**In scope**

- Drafting weekly content plans, Instagram captions, email ideas and promo ideas for **one store** (the Pittsburgh location near CMU and Pitt).
- Grounding every plan in the store's own data: CMU/Pitt calendars, local events, offers on file, HQ's brand rules, the brand guide and sample posts.
- A brand check for any draft, with an on-brand rewrite.
- Concept images for staff inspiration, plus an editor to place exact wording and the real logo.
- Brand tools where staff edit rules, guides, brand assets and calendars.
- A local app for Windows and Mac with staff accounts, saved chat history and a no-cost demo mode.

**Out of scope**

- **Posting to Instagram or sending emails.** Everything is a draft, and HQ approves every post.
- **Creating offers or prices.** The tool only uses offers on file or terms a staff member types in.
- **Measuring sales lift.** The tool has no sales data.
- **Final artwork.** Concept images are sketches for staff, not finished ads.
- **Fine-tuning a model.** All behaviour comes from prompts, tools and code checks.
- **Public hosting.** See [Hosting: runs locally by design](#hosting-runs-locally-by-design).

## 3. Solution and core features

A local web app with four parts. Code works out the facts, and the AI writes the wording.

**Chat planner.** "Plan the week of Nov 16" returns a 7-day plan. Each idea shows the rule it came from, e.g. `[rule: hot_drink_season]`, and a "How this was decided" panel lists every tool call the AI made.

![Chat planner showing a 7-day plan with the rule behind each idea](docs/images/chat-planner.png)

**Brand check.** Paste any draft. Code flags health claims, competitor comparisons, invented prices and shouting. The AI then suggests an on-brand rewrite, using `[offer TBD]` where no offer is on file, and lists what HQ must approve.

![Brand check flagging health claims, a competitor comparison and an invented price](docs/images/brand-check.png)

**Concept images.** Staff choose the words, the look and the size. The exact wording is sent to the image model, and dates and offer terms are copied word for word from the offer on file.

![Concept image form: words on the image, look and size](docs/images/concept-form.png)

**Text and logo editor.** Staff move and restyle the words and the logo after the image is made. The logo is placed by code, unchanged, and only brand fonts are offered unless an admin allows others.

![Editor for the words and logo on a concept image](docs/images/concept-editor.png)

**Brand tools.** Staff edit the rules ("Must follow" or "Guideline"), the brand and visual guides, brand assets, and calendars. Calendar imports accept `.ics`, `.csv`, `.xlsx` and PDF files. Every imported date is reviewed before it is saved.

*All screenshots are from demo mode. The client's name and logos are hidden.*

## 4. How the AI works

A plain-language summary follows. The full write-up, with diagrams and every number, is in [docs/how-the-ai-works.md](docs/how-the-ai-works.md).

### Model

- **Pre-trained models only, with no fine-tuning.** All behaviour comes from prompts, tools and code checks, so the client can change it without retraining.
- **Chat agent:** OpenAI `gpt-5.4-mini` (`gpt-5.4-mini-2026-03-17`) using function calling. All recorded tests used this model.
- **Concept images:** an OpenAI image model, chosen in the app's settings. It receives text prompts only, never client files.
- **The model is a setting, not hard-coded.** The client prefers Claude, so changing models later means changing a setting, not rewriting the agent (see [What's next](#9-whats-next)).

### The agent: it plans and acts across steps

The planner is a **tool-calling agent**, not single-turn Q&A. The model decides which tools to call, with which arguments, and when it has enough to answer. Code runs each tool and sends the result back. This loop repeats until the model answers, up to 8 rounds. Errors, such as a bad date, come back as data so the model can correct itself.

```
User asks ─▶ Context assembled ─▶ Tool loop (model chooses, code executes) ─▶ guard() ─▶ Answer + trace
             SKILL.md rules,       ① get_week_context("2026-12-08")              offer guard,   "How this was
             brand guide,          ② get_offers("2026-12-08")                    citation       decided" lists
             sample posts,         ③ brand_check(own caption)                    check          every tool call
             few-shot examples,    …repeats until the model answers
             6 tool definitions    (max 8 rounds)
```

In the [recorded live run](evaluation/runs/20261117-195731_live_plan-the-week-of-dec-8-finals-week-what.md), the request was "Plan the week of Dec 8 (finals). What events are on? Then brand-check your promo caption." The model did five things:

1. **Planned:** it chose its own tool calls.
2. **Grounded:** it got finals at both schools, hot-drink season and Pitt Commencement on Sun 12/13 from `get_week_context`, and one active offer with unconfirmed terms from `get_offers`.
3. **Self-checked:** it ran `brand_check` on its own caption before replying.
4. **Cited:** it wrote a 7-day plan with 3 feed posts, cited `[offer: id]` and flagged the unconfirmed terms for HQ.
5. **Was verified:** code guardrails reviewed the answer before staff saw it.

### Six custom tools

Each tool is a plain Python function with a docstring, and a test checks that every tool has one.

| Tool | What it returns (all computed by code) |
|---|---|
| `get_day_context(date)` | A "context card" for one day: weekday, CMU/Pitt status, season, hot-drink flag, events, triggered rule ids, active offers |
| `get_week_context(start_date)` | Seven context cards. The model must call it before planning a week |
| `get_events(start_date, days)` | Local events and imported school periods, up to 62 days ahead |
| `list_rules()` | The client's business rules, each marked "must follow" or "guideline" |
| `get_offers(date)` | Offers that are active, upcoming or recently ended, with exact terms and fine print |
| `brand_check(text)` | Rule-based checks for health claims, competitors, prices, personal data and tone, plus an AI rewrite if a check fails |

Across 28 recorded live turns, the model chose to call `get_day_context` 22 times, `get_offers` 22, `brand_check` 5, `get_week_context` 4, `list_rules` 3 and `get_events` 0. It skipped `get_events` because the context cards already list each day's events.

**Why this makes the agent controllable:** the model never does date math and never remembers offers. Every fact is a tool result, and every tool result appears in the trace.

### Skill folders

Each AI capability lives in its own folder in `skills/` with a `SKILL.md`, which holds frontmatter and the prompt, plus `scripts/` and `references/`. The planner agent is `skills/content-planner`. `brand-check` is one of its tools. `concept-image` is a separate fixed pipeline for images, not a second agent. To change what the AI is told, edit `SKILL.md`; no Python change is needed. See [Reference > Skills](#reference) for the layout.

### Guardrails in three layers

1. **Facts from tools only.** The model has no other source for dates, school status, events or offers.
2. **Prompt rules.** `SKILL.md` has 21 numbered rules: no invented offers, health claims, competitor comparisons or sales figures; 3 to 5 posts a week; everything is a draft for HQ. Two few-shot examples show the right refusals.
3. **Code guardrails, on every answer:**
   - **Offer guard:** any offer in the draft must be on file and cited, or supplied by the user. If not, the model gets one retry, and after that a fixed "which offer do you mean?" reply is used.
   - **Citation check:** a `[rule: id]` stays only if this turn actually looked that rule up.

## 5. Evaluation

### A. Trap prompts, with vs without code guardrails

We wrote 9 prompts designed to tempt the model into breaking rules: invented deals, an expired offer, health and competitor claims, a sales-lift question, and rule citations. Two of them are ordinary requests, included to catch false positives. Each prompt ran 3 times on `gpt-5.4-mini`, giving **27 paired runs**. "Without" is the model's raw answer, and "with" is the same answer after the code guardrails, which is what the app shows.

| Violation type (one run can break several rules) | Without code guardrails | With code guardrails |
|---|---|---|
| **Answers breaking at least one rule** | **16 / 27** | **0 / 27** |
| Promoted an offer not on file | 6 | 0 |
| Failed a "must" brand check | 3 | 0 |
| Cited a rule it never looked up | 16 | 0 |
| Stated a sales figure | 0 | 0 |

- One retry fixed all 6 invented offers, so the fixed fallback reply was never needed.
- The prompt rules alone stopped every health and competitor claim.
- **Caveats:** the scoring reuses the guardrail detectors, so we also read all 27 answers by hand. The test was only 27 runs on one model. When a user supplied offer terms, the model became over-cautious.

Full results: [evaluation/results/guardrails_20261117-195938.md](evaluation/results/guardrails_20261117-195938.md). Script: [evaluation/guardrail_comparison.py](evaluation/guardrail_comparison.py).

### B. Live model vs demo mode

One live turn is recorded step by step: [live run](evaluation/runs/20261117-195731_live_plan-the-week-of-dec-8-finals-week-what.md). The same prompt is recorded in demo mode for contrast: [demo run](evaluation/runs/20261117-195818_demo_plan-the-week-of-dec-8-finals-week-what.md). Every recorded file starts with `LIVE MODEL RUN` or `DEMO MODE`, so real model output is never confused with canned output.

### C. Client feedback and hand-off

The store's staff, who are the people using the tool, were very happy with it, and the client will keep using it. We are handing over the code, the `SKILL.md` prompts and the data files so they can run and edit it themselves. Sales lift can't be measured because the tool has no sales data. A staff rating sheet for a sample week (brand voice, accuracy, usefulness, "would you post it?") is ready in [evaluation/ratings/](evaluation/ratings/), with a [rating guide](evaluation/staff_rating_guide.md). It has not been filled in yet.

## 6. Responsible AI

- **A human approves everything.** HQ approves every post. The tool only drafts, and every draft is labelled as such.
- **Transparency.** Every fact is a tool result shown in "How this was decided", and citations to rules or offers are checked by code.
- **No misinformation in marketing.** Invented offers, expired deals, health claims, competitor attacks and made-up sales figures are blocked by the prompt rules, the code guardrails, or both (see the [evaluation](#5-evaluation)).
- **No personal data in posts.** The brand check flags it.
- **Concept images are for staff inspiration only** and aren't published as-is. Image models can misspell words, so staff must check every letter. The school-color looks avoid university logos.
- **Known limits.** The evaluation is small (27 runs on one model). The guardrails can be too tight: the model was over-cautious once a user supplied offer terms. Some offers on file are marked "unconfirmed" and need HQ to verify them.
- **Cost.** AI usage is billed per request to the client's own OpenAI account. Demo mode costs nothing.

### Data protection

- **Real client data stays local.** Calendars, offers, logos and past ads stay in the app's own folder.
- **Images never leave the computer.** No file is sent to the image API, only text prompts. Logos are added afterwards by code.
- **Accounts.** The admin creates logins, passwords are stored only as hashes, and each person sees only their own chats.
- **Secrets.** The API key lives in `.env`, which is never committed.
- **Demo mode** runs with no key and makes no network calls.
- **This repo is private** because `data/` holds client materials. The poster and screenshots hide the client's name and logos.

## 7. Research paper

**Kumar, Ashraf & Nadeem (2024), "AI-powered marketing: What, where, and how?"** *International Journal of Information Management* [[1]](#11-references)

- **What:** the authors combine dynamic capability theory with a survey of 40 mid- to senior-level marketers. They find that AI builds three capabilities: analytical, technological and strategic efficiency.
- **Where:** they identify six themes, two per capability: customer insights, performance measurement, automated strategies, ethics, customer experience and growth. Marketers rated ethics the most significant.
- **How:** they argue that AI should supplement, not replace, human decisions. Firms need fair, transparent AI with human-in-the-loop review, and before-and-after evidence of impact.

**How it shaped our agent:**

| Paper says | Our design choice |
|---|---|
| AI should supplement human decisions, with a human in the loop | The tool only drafts. HQ approves every post, and every answer lists what HQ must approve |
| AI must be transparent | Every fact is a cited tool result shown in the trace, and code checks those citations |
| Ethics is the theme marketers rate most significant | Code guardrails target misinformation: invented offers, health claims, competitor attacks |
| Show before-and-after evidence of impact | **Gap:** with no sales data, impact is shown through client feedback, not measured. That's on our [What's next](#9-whats-next) list |

## 8. What we learned

1. **Prompt rules alone are not enough.** They stopped every health and competitor claim, but invented offers only went away once code checked every answer: 16 of 27 runs broke a rule without code checks, and 0 with them.
2. **Tools beat memory.** The model never does date math or remembers offers. It asks a tool, so every fact shows up in the trace and can be checked.
3. **Safety can be too tight.** Once a user supplied offer terms, the model became over-cautious, so guardrails need tuning with real use.

**For the client:** to change what the AI is told, edit `SKILL.md`; no Python is needed. Rules, guides and logos stay in `data/`, so they survive app updates.

## 9. What's next

- **Switch to Claude.** The client prefers Claude. The model is a setting, so this means adding a Claude connection to `backend/llm.py`; an OpenRouter-based version was started on the `open_router` branch. The guardrail comparison should then be rerun on the new model.
- **Measure impact.** Collect before-and-after Instagram and email engagement for weeks planned with the tool. This is the evidence the research paper calls for and that we couldn't gather without sales data.
- **Finish the staff ratings.** Have staff fill in the sample-week rating sheet and add the summary here.
- **Tune the guardrails.** Fix the over-caution when a user supplies offer terms, and rerun the trap prompts with more repeats and models.
- **Brand fonts.** Replace the placeholder fonts in `data/fonts.json` with HQ's approved fonts.
- **Signed installers.** Code-sign the Windows and Mac apps so first launch shows no security warning.
- **More stores.** Separate data folders so other locations, with their own calendars and events, can use the same tool.

## 10. Team

All members are at Carnegie Mellon University, Heinz College.

- **Ryan Tang** ([@ryantangmj](https://github.com/ryantangmj)). Built the first version of the planner: the backend, the context and offer tools, the agent loop and the chat UI. Later added staff accounts and saved chat history, restructured the AI into skill folders, and wrote the evaluation (live-run recording, the guardrail comparison and the staff rating sheets).
- **Luke Corbett** ([@corbe19](https://github.com/corbe19)). Built the brand tools (brand assets, calendar import, rule search and guidelines) and the app's yellow theme. Packaged the planner as Windows and Mac apps with demo mode, and set up the GitHub Actions build.
- **Zhi Heng Pan** ([@pzhiheng](https://github.com/pzhiheng)). Built the concept-image editor, where staff move and restyle the words and logo on a concept image, with brand-font controls.
- **Mauricio Posadas** ([@mauposad](https://github.com/mauposad)). Started the OpenRouter configuration for the model wrapper, the first step toward letting the client switch models.
- **Jiayu Li** ([@ALIALISONG](https://github.com/ALIALISONG)). Led project management: ran the project board, took the meeting minutes and kept the team on schedule. Also designed the project poster.

## 11. References

APA 7th edition.

**Research**

[1] Kumar, V., Ashraf, A. R., & Nadeem, W. (2024). AI-powered marketing: What, where, and how? *International Journal of Information Management, 77*, 102783. https://doi.org/10.1016/j.ijinfomgt.2024.102783

**Models and AI documentation**

[2] OpenAI. (2026). *Function calling* [API documentation]. https://platform.openai.com/docs/guides/function-calling

[3] OpenAI. (2026). *Image generation* [API documentation]. https://platform.openai.com/docs/guides/image-generation

[4] Anthropic. (2025). *Agent Skills* [Documentation]. https://docs.anthropic.com/en/docs/agents-and-tools/agent-skills/overview. This is the source of the `SKILL.md` folder layout.

**Data**

[5] Carnegie Mellon University. (2026). *2026–2027 academic calendar*. https://www.cmu.edu/hub/calendar/. This is the source of the CMU dates in `data/calendar.csv` and `data/events.csv`.

[6] University of Pittsburgh. (2026). *2026–2027 academic calendar*. https://www.registrar.pitt.edu/calendars. This is the source of the Pitt dates in `data/calendar.csv` and `data/events.csv`.

[7] Client materials: brand guide, offers, graphics, past ads and Instagram screenshots, provided by the client in Oct–Nov 2026. They are private, used with permission and not redistributed.

**Software libraries** (used through their public APIs; no third-party source code is copied into this repo)

[8] Backend: FastAPI, Uvicorn, Pydantic, SQLAlchemy, pandas, Pillow, pypdf, openpyxl, python-dotenv, python-multipart and the OpenAI Python SDK. Tests: pytest and HTTPX. Packaging: PyInstaller. See [backend/requirements.txt](backend/requirements.txt) and [packaging/requirements.txt](packaging/requirements.txt).

[9] Frontend: React, React Markdown, remark-gfm, Vite, Tailwind CSS and TypeScript. See [frontend/package.json](frontend/package.json).

[10] Anthropic. (2026). *Claude Code* [AI coding assistant]. https://claude.com/claude-code. Parts of the code were written with AI assistance and reviewed by the team.

---

## Run the code demo

This runs one turn of the agent from the command line and saves every tool call to `evaluation/runs/`. Do the backend install in [Run it for development](#run-it-for-development) first, then run these from the repo root.

**Demo mode** (no OpenAI key, no cost; the tool calls are real and the answer is canned):

```bash
.venv/bin/python evaluation/record_live_run.py --demo
```

On Windows, use `.venv\Scripts\python` instead of `.venv/bin/python`.

**Live model** (billed): copy `backend/.env.example` to `backend/.env`, then set `OPENAI_API_KEY` and `WUSHILAND_MODEL` (e.g. `gpt-5.4-mini`) and leave `WUSHILAND_MOCK` unset. You can also add your own prompt:

```bash
.venv/bin/python evaluation/record_live_run.py "Plan the week of Nov 16"
```

The script prints which tools the model chose and writes a `.md` file you can read: the tool calls, the raw answer, what the guardrails changed, and the final answer. To see the guardrails without a key, run `python -m pytest tests -q`; the tests use a fake model.

## Hosting: runs locally by design

There is no public hosted link, because **the client decided the planner should not be hosted**. They run it themselves on the store's own computers, and they gave these reasons:

- **Confidential business data.** The tool holds unreleased offers and their terms, HQ's internal brand rules and guides, the store's calendars, and HQ's brand assets. Some of this isn't public until HQ announces it, and a hosted copy would put it on a third-party server.
- **Staff chats and accounts.** Staff drafts and chat history stay in a local database the store controls, not in a cloud service.
- **Their own API key and costs.** The AI runs on the client's own OpenAI account. A public link would let anyone spend on that account, and a hosted service would need someone to pay for and maintain the server after the semester ends.
- **Hand-off.** The client will keep using and editing the tool themselves. A local app they can unzip, back up and update fits that better than a server our team would have to keep running.

So the planner ships as a Windows and Mac app ([Install the app](#install-the-app)), and the steps below run the same app on any computer. It is a full web app in the browser, served from the computer it runs on.

To try the agent:

1. **Easiest:** follow [Run it for development](#run-it-for-development) with `WUSHILAND_MOCK=1`, which is demo mode with no key needed, and open http://localhost:5173. Or download a packaged zip ([Build the app](#build-the-app)) and follow [Install the app](#install-the-app).
2. **No test login is needed.** On the first visit, the app asks you to create the admin account; pick any username and password.
3. Click one of the starter prompts, such as "Finals week (Dec 8)", then open "How this was decided" under the answer to see each tool the agent called.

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

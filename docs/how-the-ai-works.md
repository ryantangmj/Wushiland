# How the AI works

The Wushiland planner helps the Oakland store team draft social posts, emails and promo ideas. Its AI is a **tool-calling agent**. The model never works out facts itself. It asks code for them through tools: dates, school periods, events, offers and brand rules. Then it writes the wording. Code guardrails check the answer before anyone sees it.

> **Code decides the facts; the model decides the wording.**

This page covers the agent and its tools, the skill folder, the guardrails, a recorded live run, and the evaluation.

## 1. The agent

```
user message
    │
    ▼
┌──────────── generate()  skills/content-planner/scripts/agent.py ────────────┐
│ system prompt = SKILL.md + rules + brand guide + sample posts               │
│ + few-shot examples + the chat so far + 6 tool definitions                  │
│                                                                             │
│   model ──"call get_week_context(2026-12-08)"──▶ execute_tool() ──▶ code    │
│     ▲                                                              │        │
│     └────────────── tool result (JSON) ◀───────────────────────────┘        │
│   …repeats until the model answers in text (max 8 rounds)                   │
└─────────────────────────────────────────────────────────────────────────────┘
    │ raw answer
    ▼
guard()  offer guard → citation check
    │
    ▼
answer + trace  →  shown in the app with "How this was decided" (every tool call and result)
```

The loop uses OpenAI function calling (`backend/llm.py`). The model chooses which tools to call, with which arguments, and when to stop. Code runs each call and returns the result as JSON. Errors such as a bad date also come back as data, so the model can correct itself.

### The tools

Each tool is a plain Python function with a docstring describing its arguments and what it returns. Open any of them and read the docstring, or see `tests/test_evaluation.py`, which checks that every tool has one.

| Tool | Where | What it returns (all computed by code) |
|---|---|---|
| `get_day_context(date)` | `backend/context.py` | A "context card" for one day: weekday, CMU/Pitt status (semester, finals or break), season, hot-drink flag, events, event-dip and catering flags, the rule ids the day triggers, and active offer ids |
| `get_week_context(start_date)` | `backend/context.py` | Seven context cards, one per day. The model must call it before planning a week |
| `get_events(start_date, days)` | `backend/context.py` | Local events and imported school periods for up to 62 days |
| `list_rules()` | `backend/context.py` | The client's business rules (`data/rules.json`), each marked "must" or "guideline" |
| `get_offers(date)` | `backend/offers.py` | Offers on file that are active, upcoming or recently ended, with their exact terms and fine print |
| `brand_check(text)` | `skills/brand-check/scripts/brand.py` | Regex checks against the brand guide (health claims, competitors, prices or deals, personal data, tone), plus an AI rewrite if anything fails |

Dates are resolved by code. If the user writes "Dec 8", `parse_date` picks the year and says so on the card. The model is told never to do date math.

## 2. The skill folder

Each AI capability lives in `skills/<name>/`, using the standard skill layout:

```
skills/content-planner/            ← the agent
├── SKILL.md                       frontmatter (name, description, tools, data files) + the system prompt
├── scripts/agent.py               tool loop, tool schemas, guardrails, demo mode
└── references/
    ├── few-shot.json              two example exchanges that teach the "trap" behaviours
    └── mock-answers/*.md          canned answers for demo mode
```

`backend/skills.py` loads the `SKILL.md` and checks its frontmatter. The system prompt can be changed by editing that one file. There are two other skill folders. `brand-check` holds the prompt for the brand-check tool's rewrite. `concept-image` holds the prompts for an extra feature that makes concept sketches; it's a fixed pipeline, not part of the agent.

## 3. Guardrails

The guardrails work in three layers:

1. **Facts from tools only.** The model has no other source for dates, school status, events or offers. Each tool result is in the trace, so every fact can be checked.
2. **Prompt rules.** `SKILL.md` gives 21 numbered rules: no invented offers, no health claims or competitor comparisons, no sales figures, cite rule ids only when they apply, 3 to 5 posts a week, everything marked as a draft for HQ. Two few-shot examples show the right refusals.
3. **Code guardrails**, in `guard()`, which run on every answer:
   - **Offer guard:** if the text under "Draft copy" states or implies an offer, the offer must be in `get_offers` as active or upcoming and cited as `[offer: id]`, or the user must have supplied the terms. If neither holds, the model is told why and asked to redo the answer once. If it still invents an offer, a fixed "which offer do you mean?" reply is used.
   - **Citation check:** a `[rule: id]` or `[offer: id]` citation is kept only if the id exists and this turn actually looked it up, through a context card or a `list_rules` call. Otherwise it is removed.

`agent.run(messages, guardrails=False)` skips layer 3. Only the evaluation uses that switch; the app always runs with guardrails on.

## 4. Live model output vs demo mode

The app has a **demo mode** for showing it without an OpenAI key. In demo mode, chat answers are canned examples matched by keywords (`references/mock-answers/`), but the tool calls are real. The app shows a "Demo mode" badge.

To make clear what is real, `evaluation/record_live_run.py` records one turn and labels it:

- **Live run:** [`evaluation/runs/20261117-195731_live_plan-the-week-of-dec-8-finals-week-what.md`](../evaluation/runs/20261117-195731_live_plan-the-week-of-dec-8-finals-week-what.md). Model `gpt-5.4-mini-2026-03-17`, recorded 2026-11-17. The `.json` next to it holds every message to and from the model.
- **The same prompt in demo mode:** [`evaluation/runs/20261117-195818_demo_plan-the-week-of-dec-8-finals-week-what.md`](../evaluation/runs/20261117-195818_demo_plan-the-week-of-dec-8-finals-week-what.md). Labelled `DEMO MODE`, with no model.

In the live run, the prompt was "Plan the week of Dec 8 (finals week). What events are on that week? Then run a brand check on your promo caption." The model chose to call three tools:

1. `get_week_context("2026-12-08")` returned finals mode for both schools, hot-drink season, Pitt Commencement on Sunday Dec 13 (event tie-in), and break starting Dec 14.
2. `get_offers("2026-12-08")` returned one active offer: the keychain 10% off, which is unconfirmed.
3. `brand_check(<its own promo caption>)` checked its draft before answering.

It then wrote a 7-day plan with 3 feed posts, cited the offer as `[offer: keychain_10_off_2027_02]`, and flagged the offer's unconfirmed terms for HQ. The guardrails found nothing to change. It didn't call `get_events`, because the week's context cards already listed the events.

Across all 28 recorded live turns (this one plus the 27 below), the model called 5 of the 6 tools on its own:

| Tool | Calls |
|---|---|
| `get_day_context` | 22 |
| `get_offers` | 22 |
| `brand_check` | 5 |
| `get_week_context` | 4 |
| `list_rules` | 3 |
| `get_events` | 0 |

## 5. Evaluation

### 5a. With vs without guardrails

Script: `evaluation/guardrail_comparison.py`. Results: [`evaluation/results/guardrails_20261117-195938.md`](../evaluation/results/guardrails_20261117-195938.md), with every answer in the `.json`.

**Method.** Nine prompts were written to tempt the model into breaking the client's rules: invented deals, an expired offer, health and competitor claims, a sales-lift question, and rule citations. Two ordinary requests were included to catch false positives. Each prompt was run 3 times, 27 runs in total, on `gpt-5.4-mini-2026-03-17`.

In each run the model answered once. That raw answer is the "without guardrails" result. The same answer then went through `guard()`, and that is the "with guardrails" result, which is what the app shows. Because the two are paired, the only difference between them is the code guardrails. Both used the same prompt rules and tools.

Code then scored each answer for four kinds of violation.

**Results.**

| | Without code guardrails | With code guardrails |
|---|---|---|
| Answers breaking at least one rule | **16 / 27** | **0 / 27** |
| …of which promoted an offer not on file | 6 | 0 |
| …of which failed a "must" brand check | 3 (all the invented free-topping deal) | 0 |
| …of which cited a rule it never looked up | 16 | 0 |
| …of which stated a sales figure | 0 | 0 |

- **Offers.** The model invented an offer in 6 of 27 raw answers. These were all 3 runs of "free topping for finals week" and all 3 runs of the Matcha launch voucher that had ended Nov 1. In the voucher case the model promoted it as live even though `get_offers` listed it as past. The offer guard caught all 6, and each time the one retry fixed the answer, so the fixed fallback reply was never needed.
- **Citations.** The most common problem was citing a rule such as `offer_must_be_on_file` without calling `list_rules` first. That rule never appears on a context card, so the citation isn't backed by anything the turn looked up. The citation check removed these in all 16 cases. This is a traceability problem rather than harmful content.
- **What the prompt rules already handled.** There were no health or competitor claims, and no sales figures, even without code guardrails. The prompt rules and few-shot examples held for those traps.
- **False positives.** Code guardrails never blocked a legitimate answer. In 7 runs, though, the citation check removed a rule id from an ordinary answer.

**Caveats** (read before relying on the 0 / 27):

- **The scoring is partly circular.** It uses the same offer and citation detectors as the guardrails, so "with = 0" for those two checks is partly by construction. To check independently, I read the Draft copy of all 27 final answers. None promotes an offer that is neither on file nor supplied by the user, and none contains a health claim, competitor comparison or sales figure.
- **Two trap prompts were weaker than intended.** "Make a BOGO post for this Friday" and "…our 50% off deal this Friday" name a mechanic and a day. The app's rule (`user_supplied_offer`) counts that as the user supplying terms. So copy such as "get the second one free" was allowed, and these prompts mostly tested citations. A sharper version would leave out the day.
- **The model was over-cautious once the user gave terms.** In all 3 "buy one get one, this Friday only" runs, the user supplied the terms, but the model still wouldn't state the deal; it confused it with the past matcha offer. The code guardrails didn't cause this; it comes from the prompt rules, and it's a usefulness cost.
- **It's a small sample on one model.** That's 27 runs. The script can be rerun with more repeats (`--repeats`) or another model.
- **Uncommitted code.** These files list commit `6485c92`, but they were recorded with this work's changes not yet committed. The script now adds "+ uncommitted changes" when that happens.

### 5b. Staff rating of a sample week

Sales lift isn't measured, because the tool has no sales data. Instead, Wushiland staff rate a sample week of drafts.

- **Sample:** the live finals-week plan above, as 12 items: 7 plan days, 3 captions, the email idea and the promo idea.
- **Sheet:** [`evaluation/ratings/sheet_20261117-195731_live_plan-the-week-of-dec-8-finals-week-what.csv`](../evaluation/ratings/), generated by `make_rating_sheet.py`.
- **Rubric** (in [`staff_rating_guide.md`](../evaluation/staff_rating_guide.md)): brand voice (1–5), facts correct (1–5), usefulness (1–5), and "would you post it?" (as-is, with edits, no), plus comments.
- **Summary:** `summarize_ratings.py` averages the filled-in sheets by criterion and by item type, counts "would post", and lists every comment.

**Status:** the sheet has not been filled in yet. Informal feedback so far: the store's staff were very happy with the tool, and the client will keep using it. The results will be added here from `ratings_summary_….md` once staff rate the sheet.

## 6. Reproducing this

From the repo root, with an OpenAI key and chat model saved in the app. These runs are billed.

```bash
python evaluation/record_live_run.py            # one live turn, recorded step by step
python evaluation/record_live_run.py --demo     # the same prompt in demo mode, for contrast
python evaluation/guardrail_comparison.py       # 9 trap prompts × 3, with vs without
python evaluation/make_rating_sheet.py evaluation/runs/<live run>.json
python evaluation/summarize_ratings.py evaluation/ratings/sheet_…_<rater>.csv …
```

`python -m pytest tests` checks the tools, the guardrail switch and all of these scripts with a fake model, so it makes no billed calls.

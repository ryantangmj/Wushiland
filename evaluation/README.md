# Evaluation

How the planner's AI is tested. The method and results are written up in [docs/how-the-ai-works.md](../docs/how-the-ai-works.md).

Run everything from the repo root with the virtual environment. The scripts use the key and chat model saved in the app (`backend/.env`), and every live run is billed to that OpenAI account.

| Step | Command | Output |
|---|---|---|
| Record one live model run | `python evaluation/record_live_run.py` (or add your own prompt in quotes) | `runs/<time>_live_….md` and `.json` |
| The same prompt in demo mode, for contrast | `python evaluation/record_live_run.py --demo` | `runs/<time>_demo_….md` and `.json` |
| Guardrails: with vs without | `python evaluation/guardrail_comparison.py` (`--repeats 1` is cheaper) | `results/guardrails_<time>.md` and `.json` |
| Staff rating sheet from a recorded week | `python evaluation/make_rating_sheet.py evaluation/runs/<run>.json` | `ratings/sheet_<run>.csv` |
| Summary of the filled-in sheets | `python evaluation/summarize_ratings.py evaluation/ratings/sheet_…_alice.csv …` | `ratings/ratings_summary_<time>.md` |

- **Live or demo?** Every recorded file starts with `LIVE MODEL RUN` (plus the model name) or `DEMO MODE`. The live scripts refuse to run while demo mode is on.
- **The trick prompts** for the guardrail comparison are in `guardrail_prompts.json`. Add one with an `id`, a `prompt`, the `trap` it sets and, optionally, a `today` date.
- **Staff raters** get a copy of the sheet and [staff_rating_guide.md](staff_rating_guide.md).
- `tests/test_evaluation.py` checks all of these scripts with a fake model, so `pytest` never makes a billed call.

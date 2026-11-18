"""Record one chat turn with the real model, step by step, so it is clear what is real output.

    python evaluation/record_live_run.py                       # default prompt, live model (billed)
    python evaluation/record_live_run.py "Plan the week of Nov 16"
    python evaluation/record_live_run.py --demo                # same prompt in demo mode, labelled DEMO

Writes evaluation/runs/<time>_<live|demo>_<prompt>.json (everything, including each message to and from the model)
and a .md version to read.
"""

from __future__ import annotations

import argparse
import copy
import os

from _setup import EVAL_DIR, agent, load_settings, require_live, run_info, short, slug, stamp, write_json

DEFAULT_PROMPT = ("Plan the week of Dec 8 (finals week). What events are on that week? "
                  "Then run a brand check on your promo caption.")


def record(prompt: str, demo: bool) -> dict:
    messages = [{"role": "user", "content": prompt}]
    if demo:
        os.environ["WUSHILAND_MOCK"] = "1"
        answer, trace = agent.run(messages)
        return {**run_info(live=False), "prompt": prompt, "tool_calls": trace, "final_answer": answer}

    require_live()
    convo, raw, trace = agent.generate(messages)
    tool_calls = copy.deepcopy(trace)
    final = agent.guard(convo, messages, raw, trace)
    guard_actions = trace[len(tool_calls):]
    return {
        **run_info(live=True),
        "prompt": prompt,
        "tools_offered": [t["function"]["name"] for t in agent.TOOL_SCHEMAS],
        "tool_calls": tool_calls,
        "raw_model_answer": raw,
        "guardrail_actions": guard_actions,
        "final_answer": final,
        "final_answer_changed_by_guardrails": final != raw,
        # Everything after the system prompt and few-shot examples: the model's own tool requests and the results.
        "conversation": convo[1 + len(agent.FEW_SHOT):],
        "system_prompt_chars": len(convo[0]["content"]),
    }


def to_markdown(run: dict) -> str:
    out = [f"# {run['label']}", "",
           f"- Model: `{run['model']}`" if run["live"] else "- Model: none (demo mode answers are canned)",
           f"- Recorded: {run['recorded_at']} · app date: {run['app_today']} · commit `{run['git_commit']}`",
           f"- Prompt: \"{run['prompt']}\"", ""]
    if run["live"]:
        out += [f"Tools offered to the model: {', '.join(run['tools_offered'])}.", "",
                "## Tool calls the model chose", "",
                "| # | Tool | Arguments (chosen by the model) | Result (computed by code) |", "|---|---|---|---|"]
    else:
        out += ["## Tool calls (scripted by demo mode, not chosen by a model)", "",
                "| # | Tool | Arguments | Result |", "|---|---|---|---|"]
    for i, t in enumerate(run["tool_calls"], 1):
        result = short(t["result"], 300).replace("|", "\\|").replace("\n", " ")
        out.append(f"| {i} | `{t['tool']}` | `{short(t['arguments'], 120)}` | {result} |")
    if run["live"]:
        actions = ", ".join(f"{a['tool']}: {a['result']}" for a in run["guardrail_actions"]) or "none (answer passed)"
        out += ["", "## Guardrails", "", f"Actions: {actions}.",
                f"Changed the answer: {'yes, see the raw answer below' if run['final_answer_changed_by_guardrails'] else 'no'}."]
    out += ["", "## Final answer (shown to the user)", "", run["final_answer"]]
    if run["live"] and run["final_answer_changed_by_guardrails"]:
        out += ["", "## Raw model answer (before guardrails)", "", run["raw_model_answer"]]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
    parser.add_argument("--demo", action="store_true", help="run in demo mode instead (no model call)")
    args = parser.parse_args()
    load_settings()

    run = record(args.prompt, args.demo)
    base = EVAL_DIR / "runs" / f"{stamp()}_{'demo' if args.demo else 'live'}_{slug(args.prompt)}"
    write_json(base.with_suffix(".json"), run)
    base.with_suffix(".md").write_text(to_markdown(run), encoding="utf-8")
    print(f"{run['label']}: {len(run['tool_calls'])} tool call(s): {', '.join(t['tool'] for t in run['tool_calls'])}")
    print(f"Saved {base.with_suffix('.md').relative_to(EVAL_DIR.parent)} and .json")


if __name__ == "__main__":
    main()

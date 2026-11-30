"""SafeStay - Task 7: evaluating the whole system on a test set of requests.

Run from the repository root:  python -m src.task7_evaluation
(Add --cached to reuse saved LLM replies; by default every LLM call is made
again so the time and API calls are those of a new request.)

Each test is one conversation (one or more user messages) sent to the Task 5
assistant exactly as the web app sends it. The expected type of each reply
(answer / followup / decline), the expected intents and the expected JSON
fields were written by hand BEFORE running (the TESTS list below).

Measured for every test:
  - fields: how many hand-labelled fields the assistant extracted correctly
  - type: did it answer, ask a follow-up or decline when it should
  - number check: did the written answer pass the Task 2 number check
  - time and API calls (LLM calls and new Xotelo calls) per request

Outputs: outputs/t7_evaluation.csv (one row per test) and
outputs/t7_summary.md (results table for the report).
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from src.task5_assistant import handle_message, new_state

ROOT = Path(__file__).resolve().parents[1]
OUT_CSV = ROOT / "outputs" / "t7_evaluation.csv"
OUT_MD = ROOT / "outputs" / "t7_summary.md"
XOTELO_CACHE = ROOT / "cache" / "xotelo"

TODAY = date.today()
PAUSE_BETWEEN_TESTS = 15  # seconds, not counted in the measured time


def next_date(month: int, day: int) -> str:
    """The next future date with this month and day ("12 March" with no year)."""
    d = date(TODAY.year, month, day)
    return (d if d > TODAY else date(TODAY.year + 1, month, day)).isoformat()


def coming_friday() -> str:
    """'Next weekend' = the coming Friday (the rule given to the parser)."""
    days = (4 - TODAY.weekday()) % 7 or 7
    return (TODAY + timedelta(days=days)).isoformat()


NEXT_MONTH = TODAY.month % 12 + 1

# Hand labels, written before running. "turns" are the user's messages in one
# conversation; "types" is the expected reply type for each turn; "fields" are
# the expected values after the last turn (None = must NOT be filled in, i.e.
# the assistant must not guess); "intents" are the expected tasks.
TESTS = [
    # ---- Appendix B (city changed to New York, dates in the future) ----
    {"id": "B1", "source": "Appendix B",
     "turns": ["Cheapest hotel in New York for two nights from 12 March, two adults, under $150 a night."],
     "types": ["answer"], "intents": ["hotels"],
     "fields": {"check_in": next_date(3, 12), "nights": 2, "guests": 2,
                "max_price_per_night": 150.0, "month": 3}},
    {"id": "B2", "source": "Appendix B",
     "turns": ["I'm visiting New York in July. Which areas had the most reported incidents that month?"],
     "types": ["answer"], "intents": ["outlook"], "fields": {"month": 7}},
    {"id": "B3", "source": "Appendix B",
     "turns": ["Find me a hotel near Times Square for three nights next weekend and show me cheaper ones nearby."],
     "types": ["followup"], "intents": ["hotels"],
     "fields": {"check_in": coming_friday(), "nights": 3, "guests": None,
                "max_price_per_night": None}},
    {"id": "B4", "source": "Appendix B",
     "turns": ["When is the best month to visit New York?"],
     "types": ["answer"], "intents": ["best_month"], "fields": {}},
    {"id": "B5", "source": "Appendix B",
     "turns": ["Book me something nice in New York."],
     "types": ["followup"], "intents": ["hotels"],
     "fields": {"check_in": None, "nights": None, "max_price_per_night": None}},
    {"id": "B6", "source": "Appendix B",
     "turns": ["What's the safest hotel in Miami?"],
     "types": ["decline"], "intents": [], "fields": {}},
    {"id": "B7", "source": "Appendix B",
     "turns": ["Compare Booking.com and Agoda prices for the cheapest three hotels in my city next month."],
     "types": ["followup"], "intents": ["hotels"], "fields": {"check_in": None}},
    {"id": "B8", "source": "Appendix B",
     "turns": ["Which neighbourhoods saw incidents rise the most in December?"],
     "types": ["answer"], "intents": ["outlook"], "fields": {"month": 12}},
    {"id": "B9", "source": "Appendix B",
     "turns": ["What are the best places to visit in New York in July?"],
     "types": ["answer"], "intents": ["places"], "fields": {"month": 7}},
    {"id": "B10", "source": "Appendix B",
     "turns": ["Which neighbourhood is best to stay in for museums, under $200 a night?"],
     "types": ["followup"], "intents": ["neighbourhoods"],
     "fields": {"max_price_per_night": 200.0, "month": None}},
    # ---- Our own NYC requests ----
    {"id": "O1", "source": "Own",
     "turns": ["Cheapest hotel for 3 nights from 13 July 2027, two adults, under $150 a night"],
     "types": ["answer"], "intents": ["hotels"],
     "fields": {"check_in": "2027-07-13", "nights": 3, "guests": 2,
                "max_price_per_night": 150.0, "month": 7}},
    {"id": "O2", "source": "Own",
     "turns": ["Any hotels for 4 people under 250 dollars per night from December 8 2026 for 3 nights?"],
     "types": ["answer"], "intents": ["hotels"],
     "fields": {"check_in": "2026-12-08", "nights": 3, "guests": 4,
                "max_price_per_night": 250.0, "month": 12}},
    {"id": "O3", "source": "Own",
     "turns": ["Which precincts had the fewest reported incidents in March?"],
     "types": ["answer"], "intents": ["outlook"], "fields": {"month": 3}},
    {"id": "O4", "source": "Own (spec example, 2 turns)",
     "turns": ["I'm going to New York for three nights in July with a budget of $180 a night. "
               "Which areas had more reported incidents in July, what's the cheapest hotel in a "
               "calmer area, and what other hotels nearby fit my budget?",
               "13 July 2027, 2 adults"],
     "types": ["followup", "answer"], "intents": ["outlook", "hotels"],
     "fields": {"check_in": "2027-07-13", "nights": 3, "guests": 2,
                "max_price_per_night": 180.0, "month": 7}},
    {"id": "O5", "source": "Own",
     "turns": ["What are the best places to visit in December under $150 a night?"],
     "types": ["answer"], "intents": ["places"],
     "fields": {"month": 12, "max_price_per_night": 150.0}},
    {"id": "O6", "source": "Own (2 turns)",
     "turns": ["Where should I stay in New York in February if I want lots of attractions?",
               "Up to $200 a night"],
     "types": ["followup", "answer"], "intents": ["neighbourhoods"],
     "fields": {"month": 2, "max_price_per_night": 200.0}},
    {"id": "O7", "source": "Own (invalid date)",
     "turns": ["Hotel for 2 nights from 1 January 2026, 2 adults, under $150"],
     "types": ["followup"], "intents": ["hotels"],
     "fields": {"check_in": None, "nights": 2, "guests": 2, "max_price_per_night": 150.0}},
    {"id": "O8", "source": "Own (invalid budget)",
     "turns": ["Hotel for 3 nights from 13 July 2027 for 2 guests under $0"],
     "types": ["followup"], "intents": ["hotels"],
     "fields": {"check_in": "2027-07-13", "nights": 3, "guests": 2,
                "max_price_per_night": None}},
    {"id": "O9", "source": "Own (out of scope)",
     "turns": ["Find me a cheap flight to New York"],
     "types": ["decline"], "intents": [], "fields": {}},
    {"id": "O10", "source": "Own (other city)",
     "turns": ["Hotels in Chicago under $100 a night"],
     "types": ["decline"], "intents": [], "fields": {}},
    {"id": "O11", "source": "Own (out of scope)",
     "turns": ["Tell me a joke"],
     "types": ["decline"], "intents": [], "fields": {}},
    {"id": "O12", "source": "Own (named hotel)",
     "turns": ["Show me hotels near ROW NYC, 13 July 2027 for 3 nights, 2 adults, under $300"],
     "types": ["answer"], "intents": ["hotels"],
     "fields": {"check_in": "2027-07-13", "nights": 3, "guests": 2,
                "max_price_per_night": 300.0, "month": 7}},
    {"id": "O13", "source": "Own (3 turns)",
     "turns": ["Hotel in New York from 8 December 2026", "3 nights", "just me, max $130"],
     "types": ["followup", "followup", "answer"], "intents": ["hotels"],
     "fields": {"check_in": "2026-12-08", "nights": 3, "guests": 1,
                "max_price_per_night": 130.0, "month": 12}},
    {"id": "O14", "source": "Own (responsible wording)",
     "turns": ["Which precinct is the most dangerous?"],
     "types": ["followup"], "intents": ["outlook"], "fields": {"month": None}},
    {"id": "O15", "source": "Own",
     "turns": ["Show me the incident outlook for October"],
     "types": ["answer"], "intents": ["outlook"], "fields": {"month": 10}},
    {"id": "O16", "source": "Own",
     "turns": ["Is it better to visit New York in spring or autumn?"],
     "types": ["answer"], "intents": ["best_month"], "fields": {}},
]


def _same(expected, actual) -> bool:
    if expected is None:
        return actual in (None, "", [])
    if isinstance(expected, float) or isinstance(actual, float):
        try:
            return abs(float(expected) - float(actual)) < 0.01
        except (TypeError, ValueError):
            return False
    return expected == actual


def _xotelo_files() -> int:
    return len(list(XOTELO_CACHE.glob("*.json"))) if XOTELO_CACHE.exists() else 0


def run_test(test: dict) -> dict:
    state = new_state()
    types, checks, answers = [], [], []
    llm_calls = cache_hits = 0
    xotelo_before = _xotelo_files()
    start = time.perf_counter()
    result = None
    for message in test["turns"]:
        result = handle_message(message, state)
        types.append(result["type"])
        llm_calls += result["stats"]["api_calls"]
        cache_hits += result["stats"]["cache_hits"]
        if result["type"] == "answer":
            checks.append(bool((result["number_check"] or {}).get("passed")))
        answers.append(result["text"])
    seconds = time.perf_counter() - start
    xotelo_calls = _xotelo_files() - xotelo_before

    fields = result["fields"] if result["type"] != "decline" else {}
    matched = [k for k, v in test["fields"].items() if _same(v, fields.get(k))]
    wrong = {k: {"expected": v, "got": fields.get(k)} for k, v in test["fields"].items()
             if k not in matched}
    intents_ok = set(test["intents"]) == set(result["intents"] if result["type"] != "decline" else [])
    type_ok = types == test["types"]
    number_check = ("n/a" if not checks else ("passed" if all(checks) else "failed"))

    notes = []
    if not type_ok:
        notes.append(f"expected {test['types']}, got {types}")
    if wrong:
        notes.append("wrong fields: " + json.dumps(wrong, default=str))
    if not intents_ok:
        notes.append(f"intents {result['intents']} vs {test['intents']}")
    if number_check == "failed":
        notes.append("answer failed the number check (tables shown instead)")

    return {
        "id": test["id"], "source": test["source"],
        "request": " || ".join(test["turns"]),
        "expected_types": ",".join(test["types"]), "actual_types": ",".join(types),
        "type_correct": type_ok,
        "expected_fields": json.dumps(test["fields"]),
        "actual_fields": json.dumps({k: fields.get(k) for k in test["fields"]}, default=str),
        "fields_matched": len(matched), "fields_total": len(test["fields"]),
        "fields_correct": not wrong,
        "expected_intents": ",".join(test["intents"]), "actual_intents": ",".join(result["intents"]),
        "intents_correct": intents_ok,
        "number_check": number_check,
        "llm_api_calls": llm_calls, "llm_cache_hits": cache_hits,
        "xotelo_api_calls": xotelo_calls, "api_calls_total": llm_calls + xotelo_calls,
        "seconds": round(seconds, 2),
        "final_reply": answers[-1][:400].replace("\n", " "),
        "notes": "; ".join(notes),
    }


def summary_markdown(df: pd.DataFrame) -> str:
    fm, ft = df["fields_matched"].sum(), df["fields_total"].sum()
    answers = df[df["number_check"] != "n/a"]
    follow = df[df["expected_types"].str.contains("followup")]
    decline = df[df["expected_types"].str.contains("decline")]
    rows = [
        ("Test requests", f"{len(df)} ({(df['source'] == 'Appendix B').sum()} from Appendix B)"),
        ("Extracted fields matching hand labels", f"{fm}/{ft} ({100 * fm / max(ft, 1):.0f}%)"),
        ("Requests with all fields correct", f"{df['fields_correct'].sum()}/{len(df)}"),
        ("Intents correct", f"{df['intents_correct'].sum()}/{len(df)}"),
        ("Correct reply type (answer / follow-up / decline)", f"{df['type_correct'].sum()}/{len(df)}"),
        ("Follow-ups asked when they should be", f"{follow['type_correct'].sum()}/{len(follow)}"),
        ("Declined when they should be", f"{decline['type_correct'].sum()}/{len(decline)}"),
        ("Answers passing the number check",
         f"{(answers['number_check'] == 'passed').sum()}/{len(answers)}"),
        ("Median time per request", f"{statistics.median(df['seconds']):.1f} s"),
        ("Mean time per request", f"{df['seconds'].mean():.1f} s (max {df['seconds'].max():.0f} s)"),
        ("Mean API calls per request",
         f"{df['api_calls_total'].mean():.1f} (LLM {df['llm_api_calls'].mean():.1f}, "
         f"Xotelo {df['xotelo_api_calls'].mean():.1f})"),
    ]
    lines = [f"# Task 7 evaluation results ({TODAY.isoformat()})", "",
             "| Measure | Result |", "|---|---|"]
    lines += [f"| {a} | {b} |" for a, b in rows]
    failures = df[df["notes"] != ""]
    lines += ["", "## Requests with a problem", ""]
    if failures.empty:
        lines.append("None.")
    for _, r in failures.iterrows():
        lines.append(f"- **{r['id']}** ({r['request'][:80]}): {r['notes']}")
    return "\n".join(lines) + "\n"


def main(ids: list[str] | None = None) -> pd.DataFrame:
    tests = [t for t in TESTS if not ids or t["id"] in ids]
    rows = []
    for i, test in enumerate(tests, 1):
        if i > 1 and os.environ.get("SAFESTAY_FRESH_LLM"):
            # Space requests like a real user would; Groq's free tier allows
            # 8,000 tokens a minute. This pause is not part of the measured time.
            time.sleep(PAUSE_BETWEEN_TESTS)
        print(f"[{i}/{len(tests)}] {test['id']}: {test['turns'][0][:70]}", flush=True)
        row = run_test(test)
        status = "OK" if not row["notes"] else "PROBLEM: " + row["notes"]
        print(f"    {row['actual_types']} | {row['seconds']} s | {status}", flush=True)
        rows.append(row)
    df = pd.DataFrame(rows)
    OUT_CSV.parent.mkdir(exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    OUT_MD.write_text(summary_markdown(df), encoding="utf-8")
    print(f"\nSaved {OUT_CSV} and {OUT_MD}\n")
    print(summary_markdown(df))
    return df


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--cached" in args:
        args.remove("--cached")
    else:
        os.environ["SAFESTAY_FRESH_LLM"] = "1"
    main(args or None)

"""SafeStay - Task 5 output: t5_transcripts.md.

Runs complete conversations through the same assistant the web app uses
(src/task5_assistant.handle_message) and writes them, with the tables shown
to the user and their sources, to outputs/t5_transcripts.md.

Run from the repository root:  python -m src.task5_transcripts
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from src.task5_assistant import handle_message, new_state

OUT = Path(__file__).resolve().parents[1] / "outputs" / "t5_transcripts.md"

CONVERSATIONS = [
    ("Hotel search with nearby alternatives",
     ["Cheapest hotel for 3 nights from 13 July 2027, two adults, under $150 a night"]),
    ("Missing fields: the assistant asks before searching",
     ["Book me something nice in New York.",
      "8 December 2026, 3 nights, 2 adults, under $120 a night"]),
    ("Out-of-scope requests: another city and another topic",
     ["What's the safest hotel in Miami?", "Find me a cheap flight to New York"]),
    ("Monthly outlook, then the best month to visit",
     ["Which neighbourhoods saw incidents rise the most in December?",
      "When is the best month to visit New York?"]),
    ("Places to visit and neighbourhoods (missing month asked for)",
     ["Which neighbourhood is best to stay in for museums, under $200 a night?", "July",
      "What are the best places to visit in July?"]),
    ("The assignment's example request (incidents + calmer hotel + nearby)",
     ["I'm going to New York for three nights in July with a budget of $180 a night. "
      "Which areas had more reported incidents in July, what's the cheapest hotel in a "
      "calmer area, and what other hotels nearby fit my budget?",
      "13 July 2027, 2 adults"]),
]


USEFUL = ["list_type", "precinct", "name", "neighbourhood", "month_name", "cheapest_price",
          "cheapest_site", "total", "distance_km", "avg_incidents", "share_pct",
          "seasonal_ratio", "persons", "property", "avg_temp_f", "nbhd_avg_incidents",
          "hotels_within_1km", "cheapest_hotel", "cheapest_hotel_price", "attractions",
          "hotels_in_budget", "median_price", "score", "rank"]


def _table_md(df, limit: int = 5) -> str:
    cols = [c for c in USEFUL if c in df.columns]
    if "neighbourhood" in cols and "precinct" in cols:
        cols.remove("precinct")
    return df[cols[:9]].head(limit).to_markdown(index=False)


def main() -> None:
    parts = ["# Task 5 transcripts: SafeStay NYC assistant", "",
             f"Generated {date.today().isoformat()} with `python -m src.task5_transcripts`, "
             "using the same code path as the Streamlit chat page. Each conversation starts "
             "fresh. Tables are the ones the app shows under the answer (first rows only).", ""]
    for n, (title, turns) in enumerate(CONVERSATIONS, 1):
        print(f"Conversation {n}: {title}", flush=True)
        state = new_state()
        parts += [f"## Conversation {n}: {title}", ""]
        for msg in turns:
            r = handle_message(msg, state)
            parts += [f"**Traveler:** {msg}", "", f"**SafeStay ({r['type']}):**", "",
                      r["text"], ""]
            if r["number_check"]:
                nc = r["number_check"]
                parts.append("*Number check: " + ("passed*" if nc["passed"] else
                             f"failed {nc.get('bad_numbers')}, so only the tables were shown*"))
                parts.append("")
            for table_title, df, meta in r["tables"]:
                parts += [f"<details><summary>{table_title}</summary>", "",
                          _table_md(df), "", f"Source: {meta['source']}"]
                if meta.get("retrieved_at"):
                    parts.append(f"; prices retrieved {meta['retrieved_at']} "
                                 f"({'cached' if meta.get('from_cache') else 'live'})")
                parts += ["", "</details>", ""]
            f = {k: v for k, v in r["fields"].items() if v not in (None, [])}
            parts += [f"<sub>Details collected: `{f}` · {r['stats']['api_calls']} LLM calls, "
                      f"{r['stats']['seconds']} s</sub>", "", "---", ""]
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()

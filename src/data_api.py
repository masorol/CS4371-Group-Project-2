"""The one place where the assistant and the app get their facts.

Each function calls the real task module written by a teammate and renames its
columns to the shapes in INTERFACES.md, so the assistant (Task 5) and the
evaluation (Task 7) never depend on one person's column names:

  Task 2  src/task2_outlook.py      load_data, complete_month_grid,
                                    calculate_outlook, assign_rankings
  Task 4  src/task4_hotels.py       search_hotels, find_nearby
  Task 6  src/task6_best_months.py  score_months (or outputs/t6_best_months.csv)
  Task 8  src/task8_attractions.py  fetch_attractions_raw, parse_attractions,
                                    add_context, score_attractions,
                                    build_neighbourhoods, score_neighbourhoods

If a real module fails (missing file, API down with nothing cached), the
function falls back to src/placeholders.py and marks the result PLACEHOLDER so
the app never shows fake numbers as real.

Every function returns (DataFrame, meta) with meta =
{"source", "placeholder", "note"} plus, for hotels, "retrieved_at" and
"from_cache".
"""
from __future__ import annotations

import math
import os
import zipfile
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

import pandas as pd

from src import placeholders

ROOT = Path(__file__).resolve().parents[1]
INCIDENTS_PARQUET = ROOT / "data" / "processed" / "neighbourhood_month.parquet"
HOTELS_CSV = ROOT / "outputs" / "t4_hotels.csv"
BEST_MONTHS_CSV = ROOT / "outputs" / "t6_best_months.csv"
T3_COMPARISON_CSV = ROOT / "outputs" / "t3_comparison.csv"
T3_METRICS_TXT = ROOT / "outputs" / "t3_metrics.txt"

SOURCES = {
    "outlook": "NYPD Complaint Data Historic (NYC Open Data, qgea-i56i), "
               "occurrences 2022-2024, aggregated with Spark (Tasks 1-2)",
    "hotels": "Xotelo hotel rates API (location g60763), prices per booking site (Task 4)",
    "best_months": "city_temperature.csv (Homework 2/4), 2020-2024, plus Task 1 "
                   "incident totals 2022-2024 (Task 6)",
    "attractions": "(c) OpenStreetMap contributors via Overpass API, with Task 2 "
                   "incident averages and Task 4 hotels (Task 8)",
    "llm_check": "Task 3: Groq gpt-oss-120b and Gemini estimates compared with Task 1 data",
}

_STATUS: dict[str, bool] = {}   # function name -> last call used real data


def _real(kind: str, note: str = "") -> dict:
    return {"source": SOURCES[kind], "placeholder": False, "note": note}


def _fallback(name: str, kind: str, exc: Exception) -> dict:
    _STATUS[name] = False
    return {"source": "PLACEHOLDER data (real module failed) - " + SOURCES[kind],
            "placeholder": True, "note": f"{name}: {type(exc).__name__}: {exc}"}


def precinct_name(p) -> str | None:
    """Precinct number -> "Precinct 14" (the name used everywhere in the app)."""
    if p is None or (isinstance(p, float) and math.isnan(p)) or p is pd.NA:
        return None
    try:
        return f"Precinct {int(p)}"
    except (TypeError, ValueError):
        return None


def ensure_incidents_parquet() -> Path:
    """Task 1's output is committed zipped; unzip it the first time it's needed."""
    if not INCIDENTS_PARQUET.exists():
        zip_path = INCIDENTS_PARQUET.with_name(INCIDENTS_PARQUET.name + ".zip")
        if not zip_path.exists():
            raise FileNotFoundError(f"{INCIDENTS_PARQUET} (or {zip_path.name}) not found")
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(INCIDENTS_PARQUET.parent)
    return INCIDENTS_PARQUET


def status() -> dict:
    """Which functions are real (True) or fell back to placeholders (False)."""
    names = ["get_outlook", "search_hotels", "nearby_hotels", "best_months",
             "top_attractions", "top_neighbourhoods"]
    return {n: _STATUS.get(n, True) for n in names}


# ------------------------------------------------------------------ Task 2
@lru_cache(maxsize=1)
def _incident_grid() -> pd.DataFrame:
    from src import task2_outlook as t2
    ensure_incidents_parquet()
    df = t2.load_data()
    df = df[df["precinct"] != 116].copy()   # same exclusion as Task 2's main()
    return t2.complete_month_grid(df)


@lru_cache(maxsize=12)
def _outlook(month: int) -> pd.DataFrame:
    from src import task2_outlook as t2
    ranked = t2.assign_rankings(t2.calculate_outlook(_incident_grid(), month))
    parts = []
    for list_type, col in (("most", "top_incidents_rank"),
                           ("largest_rise", "seasonal_increase_rank"),
                           ("fewest", "fewest_incidents_rank")):
        part = ranked[ranked[col].notna()].copy()
        part["_order"] = part[col].astype(int)
        parts.append(part.sort_values("_order").assign(list_type=list_type))
    out = pd.concat(parts, ignore_index=True)
    return pd.DataFrame({
        "month": month,
        "list_type": out["list_type"],
        "precinct": out["precinct"].map(precinct_name),
        "avg_incidents": out["avg_monthly_incidents"].round(1),
        "share_pct": out["city_share_pct"].round(2),
        "seasonal_ratio": out["seasonal_ratio"].round(3),
        "persons": out["avg_crimes_against_persons"].round(1),
        "property": out["avg_crimes_against_property"].round(1),
        "other": out["avg_other"].round(1),
    })


def get_outlook(month: int):
    """Task 2: 15 rows (5 most, 5 largest seasonal rise, 5 fewest) for a month."""
    try:
        df = _outlook(int(month)).copy()
        _STATUS["get_outlook"] = True
        return df, _real("outlook")
    except Exception as exc:  # noqa: BLE001 - any failure -> labelled placeholder
        return placeholders.get_outlook(month), _fallback("get_outlook", "outlook", exc)


# ------------------------------------------------------------------ Task 4
_HOTEL_TABLES: dict[tuple, tuple[pd.DataFrame, dict]] = {}
LIVE_HOTEL_COUNT = 20   # live searches use 20 hotels so they finish in about a minute


def _hotels_to_interface(raw: pd.DataFrame) -> pd.DataFrame:
    """Task 4 columns -> INTERFACES.md columns (extra columns are kept)."""
    # Drop hotels whose Xotelo coordinates fall outside every NYC precinct: they are
    # wrong locations (e.g. "Umbrella Hotel Brooklyn" at -2.6, 29.7 in Rwanda), so
    # they would show on the wrong continent and have no precinct to compare.
    df = raw[raw["precinct"].notna()].copy()
    df["neighbourhood"] = df["precinct"].map(precinct_name)
    df["cheapest_price"] = df["cheapest_nightly"].astype(float)
    df["total"] = df["total_stay"].astype(float)
    df["from_cache"] = df["source"] != "live"
    # drop booking sites with no price for any of these hotels
    empty = [c for c in df.columns if c.startswith("price_") and df[c].isna().all()]
    df = df.drop(columns=empty)
    return df.sort_values("cheapest_price", ignore_index=True)


def _age_hours(retrieved_at: str | None) -> float | None:
    if not retrieved_at:
        return None
    t = datetime.fromisoformat(str(retrieved_at).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return round((datetime.now(timezone.utc) - t).total_seconds() / 3600, 1)


def _stay_for(check_in: date, nights: int) -> int | None:
    """The Task 4 batch stay (month key) that matches these dates exactly, if any."""
    from src.task4_hotels import STAYS
    for month, (chk_in, chk_out) in STAYS.items():
        if (chk_in == check_in.isoformat()
                and (date.fromisoformat(chk_out) - check_in).days == nights):
            return month
    return None


def _batch_hotels(month: int) -> pd.DataFrame:
    """Task 4's saved batch run (800 hotels) for one stay month."""
    df = pd.read_csv(HOTELS_CSV)
    return df[df["stay_month"] == month].reset_index(drop=True)


def _hotel_table(check_in: date, nights: int, guests: int, live: bool):
    key = (check_in, nights, guests, live)
    if key in _HOTEL_TABLES:
        return _HOTEL_TABLES[key]

    from src import task4_hotels as t4
    note = ""
    batch_month = None if live else _stay_for(check_in, nights)
    if batch_month is not None:
        # Same dates as Task 4's batch run: reuse its saved prices (no API calls).
        raw = _batch_hotels(batch_month)
        note = "Prices from the Task 4 cached batch run."
    else:
        try:
            raw, sources_text = t4.search_hotels(check_in.isoformat(), nights, math.inf,
                                                 guests=guests, n_hotels=LIVE_HOTEL_COUNT,
                                                 live=live)
            note = sources_text
        except RuntimeError as exc:
            # Xotelo down and nothing cached for these dates: fall back to the
            # closest cached batch run and say so.
            stays = list(t4.STAYS)
            nearest = min(stays, key=lambda m: min(abs(m - check_in.month),
                                                   12 - abs(m - check_in.month)))
            raw = _batch_hotels(nearest)
            note = (f"Hotel price service unavailable ({exc}). Showing CACHED prices for "
                    f"check-in {t4.STAYS[nearest][0]} instead of your dates.")
    df = _hotels_to_interface(raw)
    meta = _real("hotels", note)
    if len(df):
        meta["retrieved_at"] = str(df["retrieved_at"].min())
        meta["from_cache"] = bool(df["from_cache"].all())
        meta["age_hours"] = _age_hours(meta["retrieved_at"])
        meta["hotel_check_in"] = str(df["check_in"].iloc[0]) if "check_in" in df else check_in.isoformat()
    _HOTEL_TABLES[key] = (df, meta)
    return df, meta


def search_hotels(check_in: date, nights: int, guests: int = 2,
                  max_price: float | None = None, live: bool = False):
    """Task 4: all hotels found for these dates, cheapest first (the caller filters
    by budget). live=False reuses cached prices; live=True asks Xotelo again."""
    try:
        df, meta = _hotel_table(check_in, int(nights), int(guests), bool(live))
        _STATUS["search_hotels"] = True
        return df.copy(), dict(meta)
    except Exception as exc:  # noqa: BLE001
        return (placeholders.search_hotels(check_in, nights, guests, max_price, live),
                _fallback("search_hotels", "hotels", exc))


def nearby_hotels(hotel_key: str, check_in: date, nights: int, guests: int = 2,
                  radius_km: float = 2.0, live: bool = False):
    """Task 4: other hotels within radius_km of the chosen one, cheapest first."""
    try:
        from src import task4_hotels as t4
        df, meta = _hotel_table(check_in, int(nights), int(guests), bool(live))
        near = t4.find_nearby(df, hotel_key, radius_km)
        near = near.merge(df[["hotel_key", "retrieved_at"]].drop_duplicates("hotel_key"),
                          on="hotel_key", how="left")
        out = pd.DataFrame({
            "hotel_key": near["hotel_key"],
            "name": near["name"],
            "neighbourhood": near["precinct"].map(precinct_name),
            "cheapest_price": near["cheapest_nightly"],
            "cheapest_site": near["cheapest_site"],
            "distance_km": near["distance_km"],
            "savings_per_night": near["savings_per_night"],
            "retrieved_at": near["retrieved_at"],
        })
        _STATUS["nearby_hotels"] = True
        return out.reset_index(drop=True), dict(meta)
    except Exception as exc:  # noqa: BLE001
        return (placeholders.nearby_hotels(hotel_key, check_in, nights, guests, radius_km),
                _fallback("nearby_hotels", "hotels", exc))


def hotels_for_month(month: int):
    """Hotels for the map page: the cached Task 4 batch stay closest to `month`
    (no API calls, so the map loads instantly)."""
    from src.task4_hotels import STAYS
    nearest = min(STAYS, key=lambda m: min(abs(m - month), 12 - abs(m - month)))
    chk_in, chk_out = STAYS[nearest]
    nights = (date.fromisoformat(chk_out) - date.fromisoformat(chk_in)).days
    df, meta = search_hotels(date.fromisoformat(chk_in), nights, 2, None, False)
    meta = dict(meta)
    meta["stay"] = f"{chk_in} to {chk_out} ({nights} nights)"
    return df, meta


# ------------------------------------------------------------------ Task 6
@lru_cache(maxsize=1)
def _best_months() -> tuple[pd.DataFrame, str]:
    from src import task6_best_months as t6
    note = ""
    try:
        df = t6.score_months().reset_index()
    except FileNotFoundError:
        df = pd.read_csv(BEST_MONTHS_CSV)
        note = "Read from outputs/t6_best_months.csv."
    # "safety" is renamed: the system talks about reported incidents, not safety.
    df = df.rename(columns={"Month": "month", "distance_from_70f": "temp_distance",
                            "avg_monthly_incidents": "avg_incidents",
                            "safety_score": "low_incident_score"})
    df = df.sort_values("rank", ignore_index=True)
    first = ["month", "month_name", "avg_temp_f", "temp_distance", "avg_incidents",
             "score", "rank"]
    return df[first + [c for c in df.columns if c not in first]], note


def best_months():
    """Task 6: all 12 months, best first."""
    try:
        df, note = _best_months()
        _STATUS["best_months"] = True
        return df.copy(), _real("best_months", note)
    except Exception as exc:  # noqa: BLE001
        return placeholders.best_months(), _fallback("best_months", "best_months", exc)


# ------------------------------------------------------------------ Task 8
T8_BASE_COLS = ["osm_type", "osm_id", "name", "lat", "lon", "category",
                "has_wikipedia", "precinct"]


@lru_cache(maxsize=1)
def _attractions_base() -> pd.DataFrame:
    """Task 8's cleaned attractions with their precinct (from Task 8's ray-casting).
    Ray-casting ~3,600 OpenStreetMap elements in pure Python takes minutes, so
    reuse the precincts Task 8 already saved; parse the cache only if no output exists."""
    from src import task8_attractions as t8
    for path in sorted((ROOT / "outputs").glob("t8_attractions_*.csv")):
        df = pd.read_csv(path)
        if set(T8_BASE_COLS) <= set(df.columns):
            df = df[T8_BASE_COLS].copy()
            df["precinct"] = df["precinct"].astype(int)
            return df
    from src.geo_utils import load_precincts
    record, _ = t8.fetch_attractions_raw(live=False)
    return t8.parse_attractions(record, load_precincts())


@lru_cache(maxsize=12)
def _attractions(month: int) -> pd.DataFrame:
    from src import task8_attractions as t8
    scored = t8.score_attractions(t8.add_context(_attractions_base(), month))
    return pd.DataFrame({
        "name": scored["name"],
        "lat": scored["lat"],
        "lon": scored["lon"],
        "category": scored.get("category"),
        "neighbourhood": scored["precinct"].map(precinct_name),
        "has_wikipedia": scored["has_wikipedia"],
        "nbhd_avg_incidents": scored["incidents_avg"],
        "hotels_within_1km": scored["hotels_within_1km"],
        "cheapest_hotel": scored["cheapest_hotel_name"],
        "cheapest_hotel_price": scored["cheapest_hotel_nightly"],
        "score": scored["score"],
        "rank": scored["rank"],
    })


@lru_cache(maxsize=48)
def _neighbourhoods(month: int, max_price: float) -> pd.DataFrame:
    from src import task8_attractions as t8
    scored = t8.score_neighbourhoods(t8.build_neighbourhoods(_attractions_base(), month,
                                                             max_price))
    return pd.DataFrame({
        "neighbourhood": scored["precinct"].map(precinct_name),
        "attractions": scored["n_attractions"],
        "avg_incidents": scored["incidents_avg"],
        "hotels_in_budget": scored["hotels_in_budget"],
        "median_price": scored["median_nightly"],
        "score": scored["score"],
        "rank": scored["rank"],
    })


def _t8_note(month: int) -> str:
    from src.task4_hotels import STAYS
    if month in STAYS:
        return ""
    return ("Hotel counts and prices come from the closest cached Task 4 stay "
            f"({', '.join(STAYS[m][0] for m in STAYS)}).")


def top_attractions(month: int, max_price: float | None = None):
    """Task 8: all ranked attractions, best first (tables show the top 10)."""
    try:
        df = _attractions(int(month)).copy()
        _STATUS["top_attractions"] = True
        return df, _real("attractions", _t8_note(int(month)))
    except Exception as exc:  # noqa: BLE001
        return (placeholders.top_attractions(month, max_price),
                _fallback("top_attractions", "attractions", exc))


def top_neighbourhoods(month: int, max_price: float | None = None):
    """Task 8: neighbourhoods ranked best first for a month and nightly budget."""
    try:
        from src.task8_attractions import MAX_PRICE_DEFAULT
        budget = float(max_price) if max_price else float(MAX_PRICE_DEFAULT)
        df = _neighbourhoods(int(month), budget).copy()
        _STATUS["top_neighbourhoods"] = True
        return df, _real("attractions", _t8_note(int(month)))
    except Exception as exc:  # noqa: BLE001
        return (placeholders.top_neighbourhoods(month, max_price),
                _fallback("top_neighbourhoods", "attractions", exc))


# ------------------------------------------------------------------ Task 3
def llm_comparison():
    """Task 3 results for the app: (comparison table, metrics text, meta)."""
    df = pd.read_csv(T3_COMPARISON_CSV)
    df["precinct"] = df["precinct"].map(precinct_name)
    metrics = T3_METRICS_TXT.read_text(encoding="utf-8") if T3_METRICS_TXT.exists() else ""
    return df, metrics, _real("llm_check")


# ------------------------------------------------------------------ helpers
def df_records(df: pd.DataFrame, limit: int | None = None,
               drop_missing_prices: bool = False) -> list[dict]:
    """DataFrame -> JSON-safe list of dicts (NaN becomes None).
    drop_missing_prices=True leaves out price_<site> keys with no price, so the
    LLM prompt stays small (Groq's free tier allows 8,000 tokens a minute)."""
    if limit is not None:
        df = df.head(limit)
    out = []
    for row in df.to_dict(orient="records"):
        clean = {}
        for k, v in row.items():
            if v is pd.NA or (isinstance(v, float) and v != v):
                v = None
            elif hasattr(v, "item"):
                v = v.item()
            if v is None and drop_missing_prices and str(k).startswith("price_"):
                continue
            clean[k] = v
        out.append(clean)
    return out

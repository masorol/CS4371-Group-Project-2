"""SafeStay NYC - Streamlit web app (Task 5).

Run with:  streamlit run app.py

Pages: Chat (the assistant), Map (Task 4 hotels + Task 8 attractions),
Hotels (Task 4 search and nearby alternatives), Insights (Tasks 2, 6 and 3).
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from datetime import date
from functools import lru_cache
from pathlib import Path

import pandas as pd
import streamlit as st

from src import data_api
from src.task5_assistant import MONTHS, handle_message, new_state
from src.utils import age_text, get_key

st.set_page_config(page_title="SafeStay NYC", page_icon=":material/local_taxi:", layout="wide",
                   initial_sidebar_state="expanded")

MONTH_LABELS = [m.title() for m in MONTHS]
HOTEL_COLOUR = "#0039A6"       # subway blue (A/C/E lines)
ATTRACTION_COLOUR = "#FF6319"  # subway orange (B/D/F/M lines)
SKYLINE_PHOTO = Path(__file__).parent / "assets" / "nyc_skyline.png"

EXAMPLES = [
    "Cheapest hotel for 3 nights from 13 July 2027, two adults, under $150 a night",
    "Which areas had the most reported incidents in July?",
    "When is the best month to visit New York?",
    "What are the best places to visit in December?",
]

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Inter:wght@400;500;600;700&display=swap');
:root {--taxi:#F6B90E; --taxi-dark:#D99F00; --night:#0E1A2B; --ink:#16181D;
       --paper:#F7F4EE; --card:#FFFDF8; --line:#E2D9C7;}
#MainMenu, footer, [data-testid="stMainMenu"], [data-testid="stAppDeployButton"] {
        visibility: hidden;}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stExpandSidebarButton"] {visibility: visible; background: var(--taxi);
        color: var(--ink); border-radius: 8px;}
.block-container {padding-top: 1.6rem; max-width: 1200px;}
h1, h2, h3, [data-testid="stHeading"] * {font-family: 'Bebas Neue', 'Inter', sans-serif !important;
       font-weight: 400 !important; letter-spacing: .04em;}
[data-testid="stHeading"] h3 {font-size: 1.75rem;}

/* banner: night-sky navy, the skyline photo fading in on the right, taxi checker stripe */
.hero {position: relative; overflow: hidden; border-radius: 16px; min-height: 200px;
       margin-bottom: 1.4rem; background: var(--night); color: #F4EFE6;}
.hero .photo {position: absolute; top: 0; bottom: 0; right: 0; width: 62%;
       background-size: cover; background-position: center 35%;
       -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 45%);
       mask-image: linear-gradient(90deg, transparent 0%, #000 45%);}
.hero .text {position: relative; z-index: 1; padding: 30px 34px 42px; max-width: 58%;}
.hero .eyebrow {font-size: .72rem; letter-spacing: .24em; text-transform: uppercase;
       color: var(--taxi); font-weight: 600; margin-bottom: .5rem;}
.hero .title {font-family: 'Bebas Neue', sans-serif; font-size: 3.1rem; line-height: .95;
       letter-spacing: .03em; color: #fff; margin-bottom: .55rem;}
.hero .sub {opacity: .86; font-size: 1rem; line-height: 1.45;}
.checker {position: absolute; left: 0; right: 0; bottom: 0; height: 12px;
       background: repeating-conic-gradient(var(--ink) 0 25%, var(--taxi) 0 50%) 0 0 / 12px 12px;}
@media (max-width: 700px) {
  .hero .text {max-width: 100%; padding: 24px 18px 36px;}
  .hero .photo {width: 100%; opacity: .3; -webkit-mask-image: none; mask-image: none;}
  .hero .title {font-size: 2.3rem;}
}

/* sidebar: brand and a subway-style page list */
[data-testid="stSidebar"] {border-right: 4px solid var(--taxi);}
.brand {display: flex; align-items: flex-end; gap: 10px; margin: .2rem 0 .1rem;
        font-family: 'Bebas Neue', sans-serif; font-size: 2.1rem; line-height: .9;
        letter-spacing: .05em; color: #fff;}
.brand span {color: var(--taxi);}
.brand-sub {font-size: .78rem; opacity: .7; margin-bottom: .8rem;}
.st-key-nav [role="radiogroup"] {gap: 2px;}
.st-key-nav [role="radiogroup"] label {width: 100%; padding: 8px 12px; border-radius: 8px;
        margin: 0; transition: background .15s;}
.st-key-nav [role="radiogroup"] label > div:first-child {display: none;}
.st-key-nav [role="radiogroup"] label:hover {background: rgba(246,185,14,.12);}
.st-key-nav [role="radiogroup"] label:has(input:checked) {background: var(--taxi);}
.st-key-nav [role="radiogroup"] label:has(input:checked) * {color: var(--ink) !important;
        font-weight: 600;}

/* buttons, cards, chips */
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primary"] * {
        color: var(--ink) !important; font-weight: 600;}
[data-testid="stBaseButton-primary"]:hover {background: var(--taxi-dark) !important;
        border-color: var(--taxi-dark) !important;}
[class*="st-key-ex"] button {justify-content: flex-start; text-align: left;
        background: var(--card); border: 1px solid var(--line); border-left: 4px solid var(--taxi);}
[class*="st-key-ex"] button:hover {border-color: var(--taxi); color: var(--ink);}
[data-testid="stMetric"] {background: var(--card); border: 1px solid var(--line);
        border-left: 4px solid var(--taxi); border-radius: 10px; padding: 12px 16px;}
[data-testid="stMetricValue"] {font-size: 1.5rem;}
.chip {display: inline-block; padding: 2px 12px; margin: 2px 4px 2px 0;
       border-radius: 999px; font-size: .85rem;
       background: rgba(246,185,14,.18); border: 1px solid rgba(217,159,0,.55);}
.legend-dot {display:inline-block; width:11px; height:11px; border-radius:50%;
             margin: 0 6px 0 14px; vertical-align: middle;}

/* loading: a yellow cab driving on a moving road */
.taxi-loader {display: flex; align-items: center; gap: 16px; padding: 6px 2px;}
.taxi-road {position: relative; width: 150px; height: 58px; overflow: hidden; flex: none;}
.taxi-road .taxi {position: absolute; left: 22px; bottom: 7px; width: 112px;
       animation: taxi-bob .4s ease-in-out infinite alternate;}
.taxi-road::after {content: ""; position: absolute; left: 0; right: 0; bottom: 2px; height: 3px;
       background: repeating-linear-gradient(90deg, var(--ink) 0 16px, transparent 16px 28px);
       animation: taxi-road .45s linear infinite;}
.taxi-road::before {content: ""; position: absolute; left: 0; top: 24px; width: 20px; height: 15px;
       opacity: .35; background: repeating-linear-gradient(180deg, var(--ink) 0 2px, transparent 2px 6px);}
.taxi .wheel {transform-box: fill-box; transform-origin: center;
       animation: taxi-spin .45s linear infinite;}
.taxi-text {font-weight: 600;}
.taxi-text small {display: block; font-weight: 400; opacity: .65;}
@keyframes taxi-road {to {background-position: -28px 0;}}
@keyframes taxi-bob {to {transform: translateY(-2px);}}
@keyframes taxi-spin {to {transform: rotate(360deg);}}
@media (prefers-reduced-motion: reduce) {
  .taxi-road .taxi, .taxi-road::after, .taxi .wheel {animation: none;}
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- tables
RENAME = {
    "name": "Name", "neighbourhood": "Precinct", "precinct": "Precinct",
    "cheapest_price": "Cheapest / night", "cheapest_site": "Cheapest site",
    "total": "Total stay", "distance_km": "Distance (km)",
    "savings_per_night": "Saving / night", "list_type": "List",
    "avg_incidents": "Avg reported incidents", "share_pct": "Share of city (%)",
    "seasonal_ratio": "Seasonal ratio", "persons": "Against persons",
    "property": "Against property", "other": "Other",
    "category": "Type", "has_wikipedia": "Wikipedia",
    "nbhd_avg_incidents": "Precinct avg incidents", "hotels_within_1km": "Hotels within 1 km",
    "cheapest_hotel": "Cheapest nearby hotel", "cheapest_hotel_price": "Its price / night",
    "attractions": "Attractions", "hotels_in_budget": "Hotels in budget",
    "median_price": "Median price / night", "month_name": "Month",
    "avg_temp_f": "Avg temp (°F)", "temp_distance": "Distance from 70 °F",
    "avg_incidents_per_day": "Incidents / day", "comfort_score": "Comfort score",
    "safety_score": "Low-incident score", "low_incident_score": "Low-incident score",
    "score": "Score", "rank": "Rank", "rating": "Rating",
}
HIDE = {"hotel_key", "lat", "lon", "osm_type", "osm_id", "source", "from_cache",
        "retrieved_at", "price_age_hours", "stay_month", "check_in", "nights", "type",
        "review_count", "is_hostel", "month", "total_stay", "cheapest_nightly",
        "chosen_hotel", "chosen_nightly", "total_savings"}
MONEY = {"Cheapest / night", "Total stay", "Saving / night", "Its price / night",
         "Median price / night"}


def pretty(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Friendly column names, technical columns hidden, prices formatted as $."""
    hide = set(HIDE)
    if "neighbourhood" in df.columns:
        hide.add("precinct")  # same thing as a number; keep the "Precinct 14" name
    # booking sites with no price for any hotel in this table
    hide |= {c for c in df.columns if c.startswith("price_") and df[c].isna().all()}
    out = df.drop(columns=[c for c in df.columns if c in hide], errors="ignore").copy()
    # Unit switch (sidebar): exact conversions of our own numbers, nothing new.
    if "distance_km" in out and not metric_units():
        out["distance_km"] = (out["distance_km"] * 0.621371).round(2)
    if metric_units():
        if "avg_temp_f" in out:
            out["avg_temp_f"] = ((out["avg_temp_f"] - 32) * 5 / 9).round(1)
        if "temp_distance" in out:
            out["temp_distance"] = (out["temp_distance"] * 5 / 9).round(1)
    first =[c for c in ("name", "neighbourhood", "cheapest_price", "cheapest_site", "total",
                         "distance_km") if c in out.columns]
    out = out[first + [c for c in out.columns if c not in first]]
    units = ({"distance_km": "Distance (km)", "avg_temp_f": "Avg temp (°C)",
              "temp_distance": "Distance from 21 °C"} if metric_units() else
             {"distance_km": "Distance (mi)"})
    out = out.rename(columns=lambda c: c[6:] if c.startswith("price_")
                     else units.get(c, RENAME.get(c, c)))
    sites = [c[6:] for c in df.columns if c.startswith("price_")]
    config = {c: st.column_config.NumberColumn(format="$%.0f")
              for c in out.columns if c in MONEY or c in sites}
    return out, config


def source_caption(meta: dict) -> str:
    text = f"Source: {meta.get('source', 'unknown')}"
    if meta.get("retrieved_at"):
        how = "cached" if meta.get("from_cache") else "live"
        text += (f" · Prices retrieved {meta['retrieved_at'][:16].replace('T', ' ')} UTC "
                 f"({how}, {age_text(meta['retrieved_at'])})")
    return text


def show_table(df: pd.DataFrame, meta: dict, title: str | None = None,
               expanded: bool = True) -> None:
    """A clean table with its source underneath (in an expander when titled)."""
    def body():
        if meta.get("placeholder"):
            st.warning("PLACEHOLDER data: the real module failed to load, so these "
                       "numbers are not real.")
        table, config = pretty(df)
        st.dataframe(table, hide_index=True, width="stretch", column_config=config)
        st.caption(source_caption(meta))
        if meta.get("note"):
            st.caption(f":material/info: {meta['note']}")
    if title:
        with st.expander(title, expanded=expanded):
            body()
    else:
        body()


@lru_cache(maxsize=1)
def skyline_photo_css() -> str:
    """The skyline photo as an inline CSS background (empty if the file is missing)."""
    try:
        data = base64.b64encode(SKYLINE_PHOTO.read_bytes()).decode()
    except OSError:
        return ""
    return f"background-image: url(data:image/png;base64,{data});"


def hero(title: str, subtitle: str, eyebrow: str = "New York City") -> None:
    st.markdown(
        f"<div class='hero'><div class='photo' style='{skyline_photo_css()}'></div>"
        f"<div class='text'><div class='eyebrow'>{eyebrow}</div>"
        f"<div class='title'>{title}</div><div class='sub'>{subtitle}</div></div>"
        "<div class='checker'></div></div>",
        unsafe_allow_html=True)


# Empire State Building mark for the sidebar brand.
EMPIRE_SVG = ("<svg viewBox='0 0 24 48' width='22' height='44' fill='#F6B90E' "
              "xmlns='http://www.w3.org/2000/svg'><rect x='11.4' y='0' width='1.2' height='9'/>"
              "<rect x='10' y='8' width='4' height='5'/><rect x='8.5' y='12' width='7' height='6'/>"
              "<rect x='7' y='17' width='10' height='8'/><rect x='5' y='24' width='14' height='24'/>"
              "</svg>")

# A side-view yellow cab, drawn here so it needs no image file.
_CHECKS = "".join(f"<rect x='{x}' y='{31 + 3 * (i % 2)}' width='3' height='3' fill='#16181D'/>"
                  f"<rect x='{x}' y='{34 - 3 * (i % 2)}' width='3' height='3' fill='#F6B90E'/>"
                  for i, x in enumerate(range(10, 108, 3)))
_WHEEL = ("<g class='wheel'><circle cx='{cx}' cy='44' r='9' fill='#16181D'/>"
          "<rect x='{sx}' y='36' width='1.6' height='16' fill='#6B6B6B'/>"
          "<circle cx='{cx}' cy='44' r='3.5' fill='#D9D4C7'/></g>")
TAXI_SVG = ("<svg class='taxi' viewBox='0 0 120 56' xmlns='http://www.w3.org/2000/svg'>"
            "<rect x='51' y='2' width='20' height='8' rx='2' fill='#16181D'/>"
            "<text x='61' y='8.3' font-size='5.6' font-family='Inter,Arial' font-weight='700' "
            "fill='#F6B90E' text-anchor='middle'>TAXI</text>"
            "<path d='M28 23 L41 11 H82 L96 23 Z' fill='#F6B90E'/>"
            "<path d='M37 22 L44.5 14 H59 V22 Z' fill='#CFE6F2'/>"
            "<path d='M63 22 V14 H79 L88 22 Z' fill='#CFE6F2'/>"
            "<rect x='4' y='22' width='112' height='21' rx='7' fill='#F6B90E'/>"
            + _CHECKS +
            "<line x1='61' y1='23' x2='61' y2='42' stroke='#C99400' stroke-width='1'/>"
            "<rect x='110' y='26' width='6' height='5' rx='1.5' fill='#FFF6C8'/>"
            "<rect x='4' y='26' width='4' height='5' rx='1.5' fill='#EE352E'/>"
            + _WHEEL.format(cx=30, sx=29.2) + _WHEEL.format(cx=90, sx=89.2) +
            "</svg>")


@contextmanager
def taxi_loading(text: str, detail: str = ""):
    """Shows a driving taxi while the block runs (used instead of st.spinner)."""
    slot = st.empty()
    small = f"<small>{detail}</small>" if detail else ""
    slot.markdown(f"<div class='taxi-loader'><div class='taxi-road'>{TAXI_SVG}</div>"
                  f"<div class='taxi-text'>{text}{small}</div></div>",
                  unsafe_allow_html=True)
    try:
        yield
    finally:
        slot.empty()


# ---------------------------------------------------------------- units
def metric_units() -> bool:
    return st.session_state.get("units", "US") == "Metric"


def km_label(km: float) -> str:
    return f"{km:g} km" if metric_units() else f"{km * 0.621371:.1f} mi"


def temp_label(f: float) -> str:
    return f"{(f - 32) * 5 / 9:.0f} °C" if metric_units() else f"{f:.0f} °F"


# ---------------------------------------------------------------- cached data
@st.cache_data(ttl=3600, show_spinner=False)
def cached_map_data(month: int, budget: float):
    hotels, hmeta = data_api.hotels_for_month(month)
    attractions, ameta = data_api.top_attractions(month, budget)
    neighbourhoods, nmeta = data_api.top_neighbourhoods(month, budget)
    return hotels, hmeta, attractions, ameta, neighbourhoods, nmeta


@st.cache_data(ttl=3600, show_spinner=False)
def cached_outlook(month: int):
    return data_api.get_outlook(month)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_best_months():
    return data_api.best_months()


@st.cache_data(ttl=3600, show_spinner=False)
def cached_llm_comparison():
    return data_api.llm_comparison()


# ---------------------------------------------------------------- state
if "conv" not in st.session_state:
    st.session_state.conv = new_state()
    st.session_state.messages = []

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown(f"<div class='brand'>{EMPIRE_SVG}<div>SafeStay <span>NYC</span></div></div>"
                "<div class='brand-sub'>Plan a New York stay from open city data.</div>",
                unsafe_allow_html=True)
    with st.container(key="nav"):
        page = st.radio("Page", [":material/forum: Chat", ":material/map: Map",
                                 ":material/hotel: Hotels", ":material/luggage: Trip planner",
                                 ":material/insights: Insights"],
                        label_visibility="collapsed")
    st.divider()
    if st.button("New conversation", icon=":material/refresh:", width="stretch"):
        st.session_state.conv = new_state()
        st.session_state.messages = []
        st.rerun()
    st.radio("Units", ["US", "Metric"], horizontal=True, key="units",
             captions=["miles · °F", "km · °C"],
             help="Changes distances and temperatures in the tables. Prices stay in USD, "
                  "as returned by the hotel price service.")
    live = st.toggle("Live hotel prices", value=False,
                     help="Off: reuse cached prices, labelled with their age. "
                          "On: ask Xotelo now (about 20 hotels, up to a minute).")
    if not (get_key("GROQ_API_KEY") or get_key("OPENROUTER_API_KEY")):
        st.error("No GROQ_API_KEY in .env: only cached answers will work.")
    st.divider()
    with st.expander("About the data"):
        st.caption("Reported incidents: NYPD Complaint Data 2022-2024 (NYC Open Data). "
                   "Hotels: Xotelo. Places: © OpenStreetMap contributors. "
                   "Temperatures: city_temperature.csv. Answers are written by "
                   "gpt-oss-120b on Groq from this data only, and every number is "
                   "checked against it.")
        st.caption("Reported incidents are not a measure of personal risk. SafeStay "
                   "compares prices only; it never books or takes payments.")
        for name, real in data_api.status().items():
            st.caption(f"{':green[●]' if real else ':orange[●]'} {name}")


# ---------------------------------------------------------------- chat page
def render_message(msg: dict) -> None:
    avatar = ":material/person:" if msg["role"] == "user" else ":material/local_taxi:"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["text"])
        for i, (title, df, meta) in enumerate(msg.get("tables", [])):
            show_table(df, meta, title, expanded=(msg.get("checked") is False and i == 0))
        nc = msg.get("number_check")
        if nc and nc.get("passed"):
            st.caption(":green[:material/verified:] Every number checked against the data")


def details_chips(fields: dict) -> str:
    labels = {"check_in": "Check-in", "nights": "Nights", "guests": "Guests",
              "max_price_per_night": "Budget", "month": "Month", "preferences": "Wishes"}
    chips = []
    for key, label in labels.items():
        v = fields.get(key)
        if v in (None, [], ""):
            continue
        if key == "max_price_per_night":
            v = f"${v:g}/night"
        elif key == "month":
            v = MONTH_LABELS[v - 1]
        elif key == "preferences":
            v = ", ".join(v)
        chips.append(f"<span class='chip'><b>{label}</b> {v}</span>")
    return "".join(chips)


def chat_page() -> None:
    hero("Plan your New York stay",
         "Ask about hotel prices, reported incidents by month, the best month to visit, "
         "or places to see.", eyebrow="Trip assistant")

    if not st.session_state.messages:
        st.markdown("**Try one of these:**")
        cols = st.columns(2)
        for i, example in enumerate(EXAMPLES):
            if cols[i % 2].button(example, key=f"ex{i}", width="stretch"):
                st.session_state.queued = example
                st.rerun()

    for msg in st.session_state.messages:
        render_message(msg)

    chips = details_chips(st.session_state.conv["fields"])
    if chips and st.session_state.conv.get("pending_question"):
        st.markdown("Details so far: " + chips, unsafe_allow_html=True)

    prompt = st.chat_input("Ask about your New York trip...") or st.session_state.pop("queued", None)
    if prompt:
        user_msg = {"role": "user", "text": prompt}
        st.session_state.messages.append(user_msg)
        render_message(user_msg)
        with taxi_loading("Hailing a cab to the data...",
                          "Reading your question and checking the numbers"):
            result = handle_message(prompt, st.session_state.conv, live_prices=live)
        st.session_state.messages.append({
            "role": "assistant", "text": result["text"], "type": result["type"],
            "tables": result["tables"], "number_check": result["number_check"],
            "checked": (result["number_check"] or {}).get("passed"),
            "stats": result["stats"]})  # kept for Task 7, not shown on screen
        st.rerun()


# ---------------------------------------------------------------- map page
def _rgb(hex_colour: str) -> list[int]:
    h = hex_colour.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [220]


def _money(v) -> str:
    return f"${v:,.0f}" if pd.notna(v) else "no price"


def map_deck(hotels: pd.DataFrame, attractions: pd.DataFrame):
    """pydeck map with hover tooltips: name, kind and nightly price."""
    import pydeck as pdk

    h = hotels.dropna(subset=["lat", "lon"])
    h = pd.DataFrame({
        "lat": h["lat"], "lon": h["lon"], "name": h["name"], "kind": "Hotel",
        "price": [f"{_money(p)}/night" + (f" on {s}" if pd.notna(s) else "")
                  for p, s in zip(h["cheapest_price"],
                                  h.get("cheapest_site", pd.Series(pd.NA, index=h.index)))],
        "color": [_rgb(HOTEL_COLOUR)] * len(h), "radius": 70})
    a = attractions.dropna(subset=["lat", "lon"])
    a = pd.DataFrame({
        "lat": a["lat"], "lon": a["lon"], "name": a["name"],
        "kind": a.get("category", "place").astype(str).str.replace("_", " ").str.title(),
        "price": [f"Cheapest hotel within 1 km: {_money(p)}/night" if pd.notna(p)
                  else "No hotel price within 1 km"
                  for p in a.get("cheapest_hotel_nightly", pd.Series(pd.NA, index=a.index))],
        "color": [_rgb(ATTRACTION_COLOUR)] * len(a), "radius": 55})
    points = pd.concat([a, h], ignore_index=True)  # hotels last, so drawn on top

    layer = pdk.Layer("ScatterplotLayer", points, get_position="[lon, lat]",
                      get_fill_color="color", get_radius="radius", radius_min_pixels=4,
                      radius_max_pixels=10, stroked=True, get_line_color=[255, 255, 255],
                      line_width_min_pixels=1, pickable=True, auto_highlight=True)
    # Centre on the middle of the points (median ignores outer-borough outliers).
    centre = points if len(points) else pd.DataFrame({"lat": [40.75], "lon": [-73.98]})
    view = pdk.ViewState(latitude=float(centre["lat"].median()),
                         longitude=float(centre["lon"].median()), zoom=12.2)
    tooltip = {"html": "<b>{name}</b><br/><span style='opacity:.75'>{kind}</span><br/>{price}",
               "style": {"backgroundColor": "#0E1A2B", "color": "white",
                         "fontFamily": "Inter, sans-serif", "fontSize": "13px",
                         "padding": "8px 10px", "borderRadius": "6px"}}
    return pdk.Deck(layers=[layer], initial_view_state=view, tooltip=tooltip,
                    map_style=None)


def map_page() -> None:
    hero("Hotels and places to visit",
         "Pick a month and a nightly budget to see hotels and the best-ranked places.",
         eyebrow="Map")
    c1, c2 = st.columns(2)
    month_label = c1.selectbox("Month", MONTH_LABELS, index=6)
    budget = c2.number_input("Max price per night (USD)", min_value=20, max_value=2000,
                             value=200, step=10)
    month = MONTH_LABELS.index(month_label) + 1

    with taxi_loading("Loading hotels and places..."):
        hotels, hmeta, attractions, ameta, nbhds, nmeta = cached_map_data(month, float(budget))
    in_budget = hotels[hotels["cheapest_price"] <= budget]

    m1, m2, m3 = st.columns(3)
    m1.metric("Hotels within budget", f"{len(in_budget)}")
    m2_slot = m2.empty()  # filled once the slider below is read
    if len(nbhds):
        m3.metric("Top neighbourhood", nbhds.iloc[0]["neighbourhood"])

    f1, f2 = st.columns([3, 2], vertical_alignment="bottom")
    show = f1.segmented_control("Show on map", ["Hotels and places", "Hotels only",
                                                "Places only"],
                                default="Hotels and places", key="map_filter") \
        or "Hotels and places"
    show_hotels = show != "Places only"
    show_places = show != "Hotels only"
    top_n = f2.slider("Top-ranked places to show", 10, 200, 50, step=10, key="map_top_n",
                      disabled=not show_places)
    places = attractions.head(top_n)  # already ranked best first
    m2_slot.metric("Places on the map", f"{len(places) if show_places else 0}",
                   help=f"Best-ranked of {len(attractions):,} places for {month_label}")
    st.pydeck_chart(map_deck(in_budget if show_hotels else in_budget.iloc[0:0],
                             places if show_places else places.iloc[0:0]),
                    height=520)
    legend = []
    if show_hotels:
        legend.append(f"<span class='legend-dot' style='background:{HOTEL_COLOUR}'></span>"
                      f"Hotels within ${budget}")
    if show_places:
        legend.append(f"<span class='legend-dot' style='background:{ATTRACTION_COLOUR}'>"
                      f"</span>Top {top_n} places to visit")
    legend[0] = legend[0].replace("class='legend-dot' style='", "class='legend-dot' style='margin-left:0;")
    st.markdown("".join(legend) + "<span style='opacity:.65;margin-left:14px'>"
                "Hover over a dot to see its name and price</span>", unsafe_allow_html=True)
    st.caption("Map data © OpenStreetMap contributors (ODbL). Hotel prices: cached Task 4 "
               f"prices for the stay {hmeta.get('stay', '')}. " + source_caption(hmeta))

    left, right = st.columns([3, 2])
    with left:
        st.subheader(f"Top 10 places in {month_label}")
        show_table(attractions.head(10), ameta)
    with right:
        st.subheader(f"Top 5 neighbourhoods in {month_label}")
        show_table(nbhds.head(5), nmeta)


# ---------------------------------------------------------------- hotels page
def hotels_page() -> None:
    hero("Hotel search", "Compare prices by booking site and find cheaper hotels nearby.",
         eyebrow="Hotels")
    c1, c2, c3, c4 = st.columns(4)
    check_in = c1.date_input("Check-in", value=date(2027, 7, 13), min_value=date.today())
    nights = c2.number_input("Nights", min_value=1, max_value=14, value=3)
    guests = c3.number_input("Guests", min_value=1, max_value=6, value=2)
    budget = c4.number_input("Max price per night (USD)", min_value=20, max_value=2000,
                             value=150, step=10)
    c1, c2 = st.columns([3, 1])
    mode = c1.radio("Prices", ["Cached", "Live (asks Xotelo now, about 20 hotels)"],
                    horizontal=True)
    if c2.button("Search hotels", type="primary", icon=":material/search:", width="stretch"):
        st.session_state.hotel_search = (check_in, int(nights), int(guests),
                                         mode.startswith("Live"))
    if "hotel_search" not in st.session_state:
        st.info("Choose dates and press **Search hotels**. Cached prices exist for "
                "13-16 July 2027 and 8-11 December 2026 (3 nights).")
        return

    s_in, s_nights, s_guests, s_live = st.session_state.hotel_search
    with (taxi_loading("Fetching live prices from Xotelo...", "This can take a couple of minutes")
          if s_live else taxi_loading("Loading cached prices...")):
        hotels, meta = data_api.search_hotels(s_in, s_nights, s_guests, None, s_live)
    in_budget = hotels[hotels["cheapest_price"] <= budget]

    if meta.get("from_cache"):
        st.caption(f":material/inventory_2: CACHED prices, retrieved "
                   f"{age_text(meta.get('retrieved_at'))}")
    else:
        st.caption(":material/bolt: LIVE prices, just retrieved from Xotelo")

    outlook, _ = cached_outlook(s_in.month)
    top5 = set(outlook[outlook["list_type"] == "most"]["precinct"])
    calmer = in_budget[~in_budget["neighbourhood"].isin(top5)]
    m1, m2, m3 = st.columns(3)
    m1.metric("Hotels within budget", f"{len(in_budget)} of {len(hotels)}")
    if len(in_budget):
        h = in_budget.iloc[0]
        m2.metric("Cheapest within budget", f"${h['cheapest_price']:.0f}/night",
                  f"{h['name']} · {h['neighbourhood']}", delta_color="off")
    if len(calmer):
        h = calmer.iloc[0]
        m3.metric("Cheapest outside the top-5 incident precincts",
                  f"${h['cheapest_price']:.0f}/night",
                  f"{h['name']} · {h['neighbourhood']}", delta_color="off")

    st.subheader("Hotels within budget, cheapest first")
    st.caption("Nightly price including tax on each booking site; total is for the whole stay.")
    show_table(in_budget, meta)

    st.subheader(f"Nearby alternatives (within {km_label(2)})")
    if hotels.empty:
        return
    pick = st.selectbox("Pick a hotel", hotels["name"].tolist())
    chosen = hotels[hotels["name"] == pick].iloc[0]
    near, nmeta = data_api.nearby_hotels(chosen["hotel_key"], s_in, s_nights, s_guests,
                                         2.0, s_live)
    show_table(near, nmeta)


# ---------------------------------------------------------------- trip planner page
def trip_page() -> None:
    """Extras built on Tasks 4 and 8: trip cost summary and a walking day plan."""
    hero("Trip planner",
         "See what your stay costs in total, then the best places within walking "
         "distance of your hotel.", eyebrow="Trip planner")
    c1, c2, c3, c4 = st.columns(4)
    check_in = c1.date_input("Check-in", value=date(2027, 7, 13), min_value=date.today(),
                             key="trip_in")
    nights = c2.number_input("Nights", min_value=1, max_value=14, value=3, key="trip_nights")
    guests = c3.number_input("Guests", min_value=1, max_value=6, value=2, key="trip_guests")
    budget = c4.number_input("Max price per night (USD)", min_value=20, max_value=2000,
                             value=150, step=10, key="trip_budget")
    if st.button("Plan my trip", type="primary", icon=":material/route:"):
        st.session_state.trip_search = (check_in, int(nights), int(guests), float(budget))
    if "trip_search" not in st.session_state:
        st.info("Choose your stay and press **Plan my trip**. Cached prices exist for "
                "13-16 July 2027 and 8-11 December 2026 (3 nights); other dates fetch live "
                "prices and take a couple of minutes.")
        return

    s_in, s_nights, s_guests, s_budget = st.session_state.trip_search
    with taxi_loading("Loading hotel prices..."):
        hotels, meta = data_api.search_hotels(s_in, s_nights, s_guests, None, live)
    in_budget = hotels[hotels["cheapest_price"] <= s_budget]
    outlook, _ = cached_outlook(s_in.month)
    top5 = set(outlook[outlook["list_type"] == "most"]["precinct"])
    calmer = in_budget[~in_budget["neighbourhood"].isin(top5)]

    if in_budget.empty:
        st.warning(f"No hotels within ${s_budget:g}/night for these dates. Try a higher budget.")
        choices = hotels
    else:
        trip_cost_card(in_budget.iloc[0], calmer.iloc[0] if len(calmer) else None,
                       s_nights, s_guests, meta)
        choices = in_budget
    if choices.empty:
        return

    st.divider()
    pick = st.selectbox("Your hotel (within budget, cheapest first)", choices["name"].tolist(),
                        key="trip_hotel")
    day_plan(choices[choices["name"] == pick].iloc[0], s_in.month)


WALK_KM = 1.0          # "walking distance" = within 1 km (the Task 8 radius)
WALK_SPEED_KMH = 5.0   # typical walking pace, used only to show minutes


def trip_cost_card(cheapest, calmer, nights: int, guests: int, meta: dict) -> None:
    """Trip cost summary from the Task 4 prices: total for the stay, and what the
    cheapest hotel outside the month's top-5 incident precincts costs by comparison."""
    st.subheader("Trip cost summary")
    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.markdown(f"**Cheapest overall:** {cheapest['name']} ({cheapest['neighbourhood']})")
        st.metric(f"Total for {nights} nights", f"${cheapest['total']:,.0f}",
                  f"${cheapest['cheapest_price']:,.0f}/night on {cheapest['cheapest_site']}",
                  delta_color="off")
        if guests > 1:
            st.caption(f"About ${cheapest['total'] / guests:,.0f} per guest if you split it "
                       f"{guests} ways.")
    with c2.container(border=True):
        if calmer is None:
            st.markdown("**Outside the top-5 incident precincts:** no hotel within budget.")
        else:
            st.markdown(f"**Cheapest outside the top-5 incident precincts:** "
                        f"{calmer['name']} ({calmer['neighbourhood']})")
            diff = calmer["total"] - cheapest["total"]
            if diff <= 0:
                note, delta = "Same price as the cheapest overall", "no extra cost"
            else:
                note = f"${diff / nights:,.0f}/night more than the cheapest overall"
                delta = f"+${diff:,.0f} for the stay"
            st.metric(f"Total for {nights} nights", f"${calmer['total']:,.0f}", delta,
                      delta_color="off" if diff <= 0 else "inverse")
            st.caption(note)
    st.caption("Totals = cheapest nightly price incl. tax × nights, from the Task 4 prices "
               "above. " + source_caption(meta))


@st.cache_data(ttl=3600, show_spinner=False)
def cached_attractions(month: int):
    return data_api.top_attractions(month)


def day_plan(hotel, month: int) -> None:
    """Day plan: the best-ranked Task 8 places within walking distance of a hotel,
    with distances from the Task 4 haversine function."""
    from src.geo_utils import haversine_km
    st.subheader(f"Day plan near {hotel['name']}")
    attractions, ameta = cached_attractions(month)
    df = attractions.copy()
    df["distance_km"] = [round(haversine_km(hotel["lat"], hotel["lon"], lat, lon), 2)
                         for lat, lon in zip(df["lat"], df["lon"])]
    walk = df[df["distance_km"] <= WALK_KM].sort_values("rank").head(8)
    if walk.empty:
        st.info(f"No ranked places within {km_label(WALK_KM)} of this hotel. Try another hotel.")
        return
    walk["walk_min"] = (walk["distance_km"] / WALK_SPEED_KMH * 60).round().astype(int)
    st.caption(f"The best-ranked places to visit in {MONTH_LABELS[month - 1]} within "
               f"{km_label(WALK_KM)} (about a {int(WALK_KM / WALK_SPEED_KMH * 60)}-minute walk), "
               "best first. Walking minutes assume 5 km/h.")
    left, right = st.columns([3, 2])
    with left:
        plan = walk[["rank", "name", "category", "distance_km", "walk_min", "has_wikipedia"]]
        table, config = pretty(plan.rename(columns={"walk_min": "Walk (min)"}))
        table = table[["Rank"] + [c for c in table.columns if c != "Rank"]]
        st.dataframe(table, hide_index=True, width="stretch", column_config=config)
        st.caption(source_caption(ameta))
    with right:
        points = pd.concat([
            pd.DataFrame({"lat": [hotel["lat"]], "lon": [hotel["lon"]],
                          "color": HOTEL_COLOUR, "size": 60}),
            pd.DataFrame({"lat": walk["lat"], "lon": walk["lon"],
                          "color": ATTRACTION_COLOUR, "size": 40}),
        ], ignore_index=True)
        st.map(points, latitude="lat", longitude="lon", color="color", size="size",
               height=260, zoom=14)
        st.caption("Blue: your hotel · Orange: places. Map © OpenStreetMap contributors.")


# ---------------------------------------------------------------- insights page
def insights_page() -> None:
    hero("Insights from the data",
         "Reported incidents by month, the best month to visit, and how far LLMs can be trusted.",
         eyebrow="Insights")
    tab2, tab6, tab3 = st.tabs([":material/calendar_month: Monthly outlook",
                                ":material/wb_sunny: Best month",
                                ":material/smart_toy: LLM vs data"])
    with tab2:
        month_label = st.selectbox("Month", MONTH_LABELS, index=6, key="outlook_month")
        month = MONTH_LABELS.index(month_label) + 1
        with taxi_loading("Computing the outlook..."):
            df, meta = cached_outlook(month)
        st.caption(f"Average reported incidents per precinct in {month_label}, 2022-2024. "
                   "Reported incidents are not a measure of personal risk.")
        most = df[df["list_type"] == "most"]
        st.bar_chart(most.set_index("precinct")["avg_incidents"], horizontal=True,
                     color=HOTEL_COLOUR, height=220)
        for list_type, title in (("most", "Most reported incidents"),
                                 ("largest_rise", "Largest seasonal rise (ratio above 1 = more than usual)"),
                                 ("fewest", "Fewest reported incidents")):
            st.markdown(f"**{title}**")
            show_table(df[df["list_type"] == list_type], meta)
    with tab6:
        df, meta = cached_best_months()
        c = st.columns(3)
        for i in range(3):
            row = df.iloc[i]
            c[i].metric(f"#{i + 1}", row["month_name"],
                        f"{temp_label(row['avg_temp_f'])} average", delta_color="off")
        st.caption(f"Score = 0.6 × temperature comfort (closeness to {temp_label(70)}) + "
                   "0.4 × few reported incidents per day, both scaled 0-1.")
        show_table(df, meta)
    with tab3:
        df, metrics, meta = cached_llm_comparison()
        st.caption("Without data, the LLMs guessed from memory; with data, they were given "
                   "the Task 1 averages. LLM numbers are LLM estimates. This is why SafeStay "
                   "answers from the data, not the LLM's memory.")
        c1, c2 = st.columns(2)
        model = c1.selectbox("Model", sorted(df["model"].unique()))
        cond = c2.selectbox("Condition", sorted(df["condition"].unique()))
        sub = df[(df["model"] == model) & (df["condition"] == cond)].rename(columns={
            "actual_monthly_avg": "Actual monthly avg", "rating": "LLM rating (1-5)",
            "estimated_monthly_incidents": "LLM estimate / month",
            "percentage_error": "Error (%)", "total_incidents": "Total incidents 2022-2024",
            "prediction_status": "Status"}).drop(columns=["model", "condition"])
        st.dataframe(sub, hide_index=True, width="stretch", column_config={
            "Actual monthly avg": st.column_config.NumberColumn(format="%.0f"),
            "Error (%)": st.column_config.NumberColumn(format="%.0f%%")})
        st.caption(source_caption(meta))
        with st.expander("All Task 3 metrics"):
            st.text(metrics)


if page.endswith("Chat"):
    chat_page()
elif page.endswith("Map"):
    map_page()
elif page.endswith("Hotels"):
    hotels_page()
elif page.endswith("Trip planner"):
    trip_page()
else:
    insights_page()

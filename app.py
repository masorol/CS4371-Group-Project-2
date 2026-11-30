"""SafeStay NYC - Streamlit web app (Task 5).

Run with:  streamlit run app.py

Pages: Chat (the assistant), Map (Task 4 hotels + Task 8 attractions),
Hotels (Task 4 search and nearby alternatives), Insights (Tasks 2, 6 and 3).
"""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from src import data_api
from src.task5_assistant import MONTHS, handle_message, new_state
from src.utils import age_text, get_key

st.set_page_config(page_title="SafeStay NYC", page_icon="🗽", layout="wide")

MONTH_LABELS = [m.title() for m in MONTHS]
HOTEL_COLOUR = "#3B82F6"       # blue
ATTRACTION_COLOUR = "#F59E0B"  # amber

EXAMPLES = [
    "Cheapest hotel for 3 nights from 13 July 2027, two adults, under $150 a night",
    "Which areas had the most reported incidents in July?",
    "When is the best month to visit New York?",
    "What are the best places to visit in December?",
]

st.markdown("""
<style>
#MainMenu, footer, [data-testid="stToolbar"] {visibility: hidden;}
.block-container {padding-top: 2rem; max-width: 1200px;}
.hero {position: relative; overflow: hidden; border-radius: 18px;
       padding: 28px 32px 30px; margin-bottom: 1.2rem; color: #fff;
       background: linear-gradient(135deg, #1e3a8a 0%, #6d28d9 55%, #db2777 100%);}
.hero h1 {font-size: 2.1rem; margin: 0 0 .3rem; color: #fff; position: relative; z-index: 1;}
.hero p {margin: 0; max-width: 60%; opacity: .92; position: relative; z-index: 1;}
.hero svg {position: absolute; right: 0; bottom: 0; height: 100%; opacity: .55;}
@media (max-width: 700px) {.hero p {max-width: 100%;} .hero svg {opacity: .2;}}
.chip {display: inline-block; padding: 2px 12px; margin: 2px 4px 2px 0;
       border-radius: 999px; font-size: .85rem;
       background: rgba(59,130,246,.12); border: 1px solid rgba(59,130,246,.35);}
.verified {font-size: .8rem; opacity: .7;}
.legend-dot {display:inline-block; width:11px; height:11px; border-radius:50%;
             margin: 0 6px 0 14px; vertical-align: middle;}
[data-testid="stMetricValue"] {font-size: 1.5rem;}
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
            st.caption(f"ℹ️ {meta['note']}")
    if title:
        with st.expander(title, expanded=expanded):
            body()
    else:
        body()


# Our own simple Manhattan skyline drawing (no external images needed offline).
SKYLINE_SVG = """<svg viewBox="0 0 420 160" preserveAspectRatio="xMaxYMax meet"
 xmlns="http://www.w3.org/2000/svg" fill="#0b1026">
<rect x="0" y="105" width="34" height="55"/><rect x="38" y="80" width="28" height="80"/>
<rect x="70" y="95" width="36" height="65"/><rect x="110" y="60" width="26" height="100"/>
<polygon points="140,160 140,50 152,38 164,50 164,160"/><rect x="151" y="18" width="2" height="22"/>
<rect x="168" y="88" width="30" height="72"/>
<polygon points="204,160 204,62 212,62 212,48 220,48 220,34 228,34 228,48 236,48 236,62 244,62 244,160"/>
<rect x="223" y="6" width="3" height="30"/>
<rect x="248" y="92" width="32" height="68"/><rect x="284" y="70" width="24" height="90"/>
<polygon points="312,160 312,58 324,40 336,58 336,160"/><rect x="323" y="26" width="2" height="16"/>
<rect x="340" y="100" width="34" height="60"/><rect x="378" y="84" width="42" height="76"/>
<g fill="#fde68a" opacity=".7"><rect x="44" y="90" width="4" height="4"/><rect x="56" y="104" width="4" height="4"/>
<rect x="116" y="74" width="4" height="4"/><rect x="126" y="96" width="4" height="4"/>
<rect x="214" y="80" width="4" height="4"/><rect x="230" y="100" width="4" height="4"/>
<rect x="290" y="86" width="4" height="4"/><rect x="298" y="110" width="4" height="4"/>
<rect x="386" y="98" width="4" height="4"/><rect x="404" y="118" width="4" height="4"/></g>
</svg>"""


def hero(title: str, subtitle: str) -> None:
    st.markdown(f"<div class='hero'>{SKYLINE_SVG}<h1>{title}</h1><p>{subtitle}</p></div>",
                unsafe_allow_html=True)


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
    st.markdown("## 🗽 SafeStay NYC")
    st.caption("Plan a New York stay from open city data.")
    page = st.radio("Page", ["💬 Chat", "🗺️ Map", "🏨 Hotels", "🧳 Trip planner",
                             "📊 Insights"],
                    label_visibility="collapsed")
    st.divider()
    if st.button("New conversation", icon="🔄", width="stretch"):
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
            st.caption(f"{'✅' if real else '🟡'} {name}")


# ---------------------------------------------------------------- chat page
def render_message(msg: dict) -> None:
    with st.chat_message(msg["role"], avatar="🧳" if msg["role"] == "user" else "🗽"):
        st.markdown(msg["text"])
        for i, (title, df, meta) in enumerate(msg.get("tables", [])):
            show_table(df, meta, title, expanded=(msg.get("checked") is False and i == 0))
        nc = msg.get("number_check")
        if nc and nc.get("passed"):
            st.markdown("<span class='verified'>✓ Every number checked against the data</span>",
                        unsafe_allow_html=True)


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
         "or places to see.")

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
        with st.spinner("Looking that up..."):
            result = handle_message(prompt, st.session_state.conv, live_prices=live)
        st.session_state.messages.append({
            "role": "assistant", "text": result["text"], "type": result["type"],
            "tables": result["tables"], "number_check": result["number_check"],
            "checked": (result["number_check"] or {}).get("passed"),
            "stats": result["stats"]})  # kept for Task 7, not shown on screen
        st.rerun()


# ---------------------------------------------------------------- map page
def map_page() -> None:
    hero("Map: hotels and places to visit",
         "Pick a month and a nightly budget to see hotels and the best-ranked places.")
    c1, c2 = st.columns(2)
    month_label = c1.selectbox("Month", MONTH_LABELS, index=6)
    budget = c2.number_input("Max price per night (USD)", min_value=20, max_value=2000,
                             value=200, step=10)
    month = MONTH_LABELS.index(month_label) + 1

    with st.spinner("Loading hotels and attractions..."):
        hotels, hmeta, attractions, ameta, nbhds, nmeta = cached_map_data(month, float(budget))
    in_budget = hotels[hotels["cheapest_price"] <= budget]

    m1, m2, m3 = st.columns(3)
    m1.metric("Hotels within budget", f"{len(in_budget)}")
    m2.metric("Places to visit", f"{len(attractions)}")
    if len(nbhds):
        m3.metric("Top neighbourhood", nbhds.iloc[0]["neighbourhood"])

    points = pd.concat([
        pd.DataFrame({"lat": in_budget["lat"], "lon": in_budget["lon"],
                      "color": HOTEL_COLOUR, "size": 45}),
        pd.DataFrame({"lat": attractions["lat"], "lon": attractions["lon"],
                      "color": ATTRACTION_COLOUR, "size": 35}),
    ], ignore_index=True)
    st.map(points, latitude="lat", longitude="lon", color="color", size="size", height=480)
    st.markdown(
        f"<span class='legend-dot' style='background:{HOTEL_COLOUR};margin-left:0'></span>"
        f"Hotels within ${budget}"
        f"<span class='legend-dot' style='background:{ATTRACTION_COLOUR}'></span>Places to visit",
        unsafe_allow_html=True)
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
    hero("Hotel search", "Compare prices by booking site and find cheaper hotels nearby.")
    c1, c2, c3, c4 = st.columns(4)
    check_in = c1.date_input("Check-in", value=date(2027, 7, 13), min_value=date.today())
    nights = c2.number_input("Nights", min_value=1, max_value=14, value=3)
    guests = c3.number_input("Guests", min_value=1, max_value=6, value=2)
    budget = c4.number_input("Max price per night (USD)", min_value=20, max_value=2000,
                             value=150, step=10)
    c1, c2 = st.columns([3, 1])
    mode = c1.radio("Prices", ["Cached", "Live (asks Xotelo now, about 20 hotels)"],
                    horizontal=True)
    if c2.button("Search hotels", type="primary", icon="🔎", width="stretch"):
        st.session_state.hotel_search = (check_in, int(nights), int(guests),
                                         mode.startswith("Live"))
    if "hotel_search" not in st.session_state:
        st.info("Choose dates and press **Search hotels**. Cached prices exist for "
                "13-16 July 2027 and 8-11 December 2026 (3 nights).")
        return

    s_in, s_nights, s_guests, s_live = st.session_state.hotel_search
    with st.spinner("Fetching live prices from Xotelo..." if s_live else "Loading cached prices..."):
        hotels, meta = data_api.search_hotels(s_in, s_nights, s_guests, None, s_live)
    in_budget = hotels[hotels["cheapest_price"] <= budget]

    if meta.get("from_cache"):
        st.caption(f"🗂️ CACHED prices, retrieved {age_text(meta.get('retrieved_at'))}")
    else:
        st.caption("⚡ LIVE prices, just retrieved from Xotelo")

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
         "distance of your hotel.")
    c1, c2, c3, c4 = st.columns(4)
    check_in = c1.date_input("Check-in", value=date(2027, 7, 13), min_value=date.today(),
                             key="trip_in")
    nights = c2.number_input("Nights", min_value=1, max_value=14, value=3, key="trip_nights")
    guests = c3.number_input("Guests", min_value=1, max_value=6, value=2, key="trip_guests")
    budget = c4.number_input("Max price per night (USD)", min_value=20, max_value=2000,
                             value=150, step=10, key="trip_budget")
    if st.button("Plan my trip", type="primary", icon="🧳"):
        st.session_state.trip_search = (check_in, int(nights), int(guests), float(budget))
    if "trip_search" not in st.session_state:
        st.info("Choose your stay and press **Plan my trip**. Cached prices exist for "
                "13-16 July 2027 and 8-11 December 2026 (3 nights); other dates fetch live "
                "prices and take a couple of minutes.")
        return

    s_in, s_nights, s_guests, s_budget = st.session_state.trip_search
    with st.spinner("Loading hotel prices..."):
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
    st.subheader("🧾 Trip cost summary")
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
    st.subheader(f"🚶 Day plan near {hotel['name']}")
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
        st.caption("Blue: your hotel · Amber: places. Map © OpenStreetMap contributors.")


# ---------------------------------------------------------------- insights page
def insights_page() -> None:
    hero("Insights from the data",
         "Reported incidents by month, the best month to visit, and how far LLMs can be trusted.")
    tab2, tab6, tab3 = st.tabs(["📅 Monthly outlook", "🌤️ Best month", "🤖 LLM vs data"])
    with tab2:
        month_label = st.selectbox("Month", MONTH_LABELS, index=6, key="outlook_month")
        month = MONTH_LABELS.index(month_label) + 1
        with st.spinner("Computing the outlook..."):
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

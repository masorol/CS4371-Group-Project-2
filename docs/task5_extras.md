# Task 5 Extras: Methods and Calculations

Task 5 required a natural-language assistant. This document covers the features we added
**on top of** that requirement: what each one does, how it is calculated, and its limits.

None of the extras creates new data. Each one reuses outputs from Tasks 2, 3, 4, 6 and 8
and applies simple, documented arithmetic. Only the Chat page calls the LLM; every extra
below runs without any LLM call.

| Extra | Page | Built on | Code |
|---|---|---|---|
| [Trip cost summary](#1-trip-cost-summary) | Trip planner | Task 4 prices, Task 2 top-5 list | `app.py`: `trip_page`, `trip_cost_card` |
| [Walking day plan](#2-walking-day-plan) | Trip planner | Task 8 ranking, Task 4 haversine | `app.py`: `day_plan` |
| [Miles/km and °F/°C switch](#3-units-switch) | Sidebar, all tables | Any distance or temperature column | `app.py`: `pretty`, `km_label`, `temp_label` |
| [Hotel location check](#4-hotel-location-check) | All hotel views | Task 4 precinct lookup | `src/data_api.py`: `_hotels_to_interface` |
| [Live / cached price switch](#5-live-or-cached-prices) | Sidebar, Hotels | Task 4 cache | `src/data_api.py`: `_hotel_table` |
| [Map and Insights pages](#6-map-and-insights-pages) | Map, Insights | Tasks 2, 3, 4, 6, 8 | `app.py`: `map_page`, `insights_page` |
| [NYC visual theme](#7-nyc-visual-theme) | Whole app | (design only) | `app.py`, `.streamlit/config.toml` |

---

## 1. Trip cost summary

**What it answers:** "What will my whole stay cost, and how much more would it cost to stay
outside the busiest areas?"

**Inputs:** check-in date, nights, guests, maximum price per night.

**Method**

1. Load the Task 4 hotel prices for the dates.
2. Keep hotels whose cheapest nightly price is within the budget, sorted cheapest first.
3. Take the 5 precincts with the most reported incidents in the check-in month from
   Task 2 (`list_type == "most"`).
4. Pick two hotels:
   - **Cheapest overall:** the first hotel in the within-budget list.
   - **Cheapest outside the top-5 incident precincts:** the first within-budget hotel
     whose precinct is not in that top-5 list.
5. Calculate the totals below.

**Calculations**

| Value | Formula |
|---|---|
| Nightly price | lowest price across booking sites, **including tax** (`rate + tax`, from Task 4) |
| Total for the stay | nightly price × nights |
| Per guest | total ÷ guests (shown only when guests > 1) |
| Extra cost of the calmer hotel | calmer total − cheapest total |
| Extra cost per night | (calmer total − cheapest total) ÷ nights |

If the difference is 0 or less, the app shows "no extra cost".

**Worked example** (13 July 2027, 3 nights, 2 guests, budget $150/night, cached prices):

- Top-5 precincts in July (Task 2): 14, 40, 43, 44, 75.
- Cheapest overall: HI New York City Hostel (Precinct 24), $70/night on Agoda.com.
- Total = $70 × 3 = **$210**; per guest = $210 ÷ 2 = **$105**.
- Precinct 24 is not in the top 5, so the cheapest overall hotel is also the cheapest
  calmer hotel: **no extra cost**.

**Limitations**

- "Outside the top-5 incident precincts" means fewer *reported* incidents in that
  precinct. It is not a measure of personal risk.
- Hostels are included. A hostel's price may be for a shared dorm bed, not a private room.
- The price is per room per night as returned by the booking site.

---

## 2. Walking day plan

**What it answers:** "What are the best places I can walk to from my hotel?"

**Inputs:** the chosen hotel and the check-in month.

**Method**

1. Load the Task 8 ranked places for the month.
2. Calculate the distance from the hotel to every place with the haversine formula
   (Task 4's `haversine_km` in `src/geo_utils.py`).
3. Keep places within **1 km**, the same radius Task 8 uses for "nearby".
4. Sort by Task 8 rank (best first) and show the top 8, with a small map.

**Calculations**

Haversine distance between hotel (φ₁, λ₁) and place (φ₂, λ₂), in radians, with Earth
radius R = 6,371 km:

```
a = sin²((φ₂ − φ₁)/2) + cos φ₁ · cos φ₂ · sin²((λ₂ − λ₁)/2)
distance_km = 2 · R · asin(√a)
```

```
walking minutes = distance_km ÷ 5 km/h × 60      (rounded to a whole minute)
```

5 km/h is a typical walking pace and is used only to show minutes.

**How Task 8 ranks places** (for reference; this is Task 8's method, reused here). Each place
scores 0 to 5:

| Part | Points |
|---|---|
| Has a Wikipedia page (a well-known place) | 2 |
| Fewer reported incidents in its precinct (min-max scaled, inverted) | 0 to 2 |
| At least one hotel within 1 km | 1 |

**Worked example** (from HI New York City Hostel, July):

| Rank | Place | Distance | Walk |
|---|---|---|---|
| 7 | Blockhouse No. 1 | 0.87 km | 0.87 ÷ 5 × 60 = 10.4 → **10 min** |
| 19 | Cathedral of Saint John the Divine | 0.70 km | 0.70 ÷ 5 × 60 = 8.4 → **8 min** |
| 23 | Riverside Park | 0.92 km | 0.92 ÷ 5 × 60 = 11.0 → **11 min** |

**Limitations**

- Distance is a straight line, not a street route, so real walks are somewhat longer.
- If no ranked place is within 1 km, the app says so and suggests another hotel.

---

## 3. Units switch

**What it does:** a sidebar switch between **US** (miles, °F) and **Metric** (km, °C). It
changes every distance and temperature in the tables, labels and captions. It never changes
the underlying data; it converts only what is displayed.

| Value | Conversion |
|---|---|
| Distance | miles = km × 0.621371 |
| Temperature | °C = (°F − 32) × 5 ÷ 9 |
| Temperature difference (Task 6 "distance from 70 °F") | °C difference = °F difference × 5 ÷ 9 (no −32, because it is a difference) |
| Task 6 comfort target | 70 °F is shown as 21 °C |
| Prices | not converted: they stay in USD, as returned by the price service |

---

## 4. Hotel location check

**Problem found:** Xotelo returned wrong coordinates for two hotels. "Umbrella Hotel
Brooklyn" was placed at (−2.61, 29.74), in Rwanda, and "City Rooms NYC - Soho" at
(13.08, 80.27), in Chennai, India. They appeared as dots on other continents and made the
map zoom out to the whole world.

**Method:** Task 4 already looks up each hotel's NYPD precinct from its coordinates
(point-in-polygon on the precinct boundaries). A hotel with **no precinct** is outside New
York City, so the app drops it when loading hotels:

```
keep hotel  if  precinct is not missing
```

**Result:** exactly those two hotels were removed. July goes from 398 to 397 hotels and
December from 325 to 323, and no remaining hotel lies outside NYC. Because the check is in
one place (`_hotels_to_interface`), it applies to the Map, Hotels, Trip planner and Chat.

**Note:** Task 4's own output file (`outputs/t4_hotels.csv`) is unchanged and still contains
these two rows. The filter is applied only when the app loads hotels.

---

## 5. Live or cached prices

**What it does:** a sidebar switch, plus a choice on the Hotels page.

| Setting | Behaviour |
|---|---|
| Off / Cached (default) | Reuses saved Task 4 prices. Instant. Each table is labelled CACHED with the retrieval time and its age. |
| On / Live | Asks Xotelo now for 20 hotels. Takes up to a couple of minutes. Labelled LIVE. |

**Price age:** `age = now − retrieved_at`, shown in hours or days under each table.

**Fallback:** if Xotelo is down and nothing is cached for the chosen dates, the app shows
the cached batch run whose month is closest to the check-in month (counting around the
year, so December is next to January), and says clearly that these are not the requested
dates.

---

## 6. Map and Insights pages

These pages only **display** results from the other tasks. They add no new calculation.

| Page | Shows | Source |
|---|---|---|
| Map | Hotels within budget (subway blue) and ranked places (subway orange); top 10 places; top 5 neighbourhoods | Tasks 4 and 8 |
| Insights: Monthly outlook | Precincts with the most reported incidents, the largest seasonal rise, and the fewest | Task 2 |
| Insights: Best month | Months ranked by 0.6 × temperature comfort + 0.4 × low-incident score, both scaled 0 to 1 | Task 6 |
| Insights: LLM vs data | LLM estimates of incident counts compared with the actual averages | Task 3 |

The Map page uses the cached batch stay closest to the chosen month, so it loads without
any API call.

---

## 7. NYC visual theme

Design only; there is no calculation here.

- **Colours:** taxi yellow (`#F6B90E`) for buttons and highlights, night-sky navy
  (`#0E1A2B`) for the sidebar and banner, and NYC subway line colours for the map and
  charts (A/C/E blue `#0039A6`, B/D/F/M orange `#FF6319`).
- **Fonts:** Bebas Neue for headings (in the style of Broadway signs) and Inter for body text
  (close to the Helvetica on subway signs), loaded from Google Fonts.
- **Banner:** a New York skyline photo (`assets/nyc_skyline.png`) fading into the navy,
  with a taxi checker stripe.
- **Loading indicator:** an animated yellow cab, drawn in SVG, replaces the default spinner.
  It respects the browser's "reduce motion" setting.
- **No emojis:** page names, buttons, tabs and avatars use Material line icons.

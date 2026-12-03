# SafeStay NYC (CS4371 Group Project 2)

An LLM-assisted trip planner for New York City built on NYPD complaint data,
Xotelo hotel prices, OpenStreetMap attractions and the Homework 2/4 temperatures.

## Install

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

## API keys

Copy `.env.example` to `.env` and fill in your keys. `.env` is git-ignored; never commit it.

| Variable             | Used for                                  | Where to get it       |
| -------------------- | ----------------------------------------- | --------------------- |
| `GROQ_API_KEY`       | main LLM (gpt-oss-120b), Tasks 2, 3, 5, 8 | console.groq.com      |
| `GEMINI_API_KEY`     | second model, Task 3                      | Google AI Studio      |
| `OPENROUTER_API_KEY` | backup LLM if Groq is down                | openrouter.ai         |
| `SOCRATA_APP_TOKEN`  | NYC Open Data downloads, Task 1           | data.cityofnewyork.us |
| `SERPAPI_KEY`        | backup hotel prices, Task 4               | serpapi.com           |

## Run the web app (Task 5)

```bash
streamlit run app.py
```

It opens in your browser at **http://localhost:8501**.

| Page                | What it does                                                                                                          |
| ------------------- | --------------------------------------------------------------------------------------------------------------------- |
| 💬 **Chat**         | Ask about your NYC trip in plain English. If details are missing, it asks you. It says no to other cities and topics. |
| 🗺️ **Map**          | Pick a month and budget. See hotels (blue) and places to visit (orange), plus the top 10 places and top 5 areas.      |
| 🏨 **Hotels**       | Search hotels for your dates. Compare prices by booking site. See cheaper hotels within 2 km.                         |
| 🧳 **Trip planner** | See the total cost of your stay, and the best places you can walk to from your hotel.                                 |
| 📊 **Insights**     | Reported incidents by month, the best month to visit, and AI guesses vs. real data.                                   |

**Try these in Chat:**

- _Cheapest hotel for 3 nights from 13 July 2027, two adults, under $150 a night_
- _Which areas had the most reported incidents in July?_
- _Book me something nice in New York_ (it will ask for your dates and budget)

**Good to know:**

- Prices for **13-16 July 2027** and **8-11 December 2026** are saved, so they load fast.
  Other dates get live prices and take **2-3 minutes**.
- The sidebar has a **Live hotel prices** switch and a **miles / km** switch.
- The app only compares prices. It never books anything.

## Task 5 and 7 files

```
app.py                    the web app
src/task5_assistant.py    reads the question, asks for missing details, writes the answer
src/data_api.py           gets the results from Tasks 2, 4, 6 and 8 for the app
src/utils.py              AI calls, saved API answers (cache), number check
src/task5_transcripts.py  saves example chats to outputs/t5_transcripts.md
src/task7_evaluation.py   tests the app with 26 questions (Task 7)
```

## How the assistant works (Task 5)

1. The AI reads the question and pulls out the details: dates, nights, guests, budget, month.
2. Our code checks each detail. For example, the date must be in the future.
3. If a detail is missing or wrong, the app asks the user for it.
4. The app gets the real results from Tasks 2, 4, 6 and 8.
5. The AI writes the answer using **only** those results.
6. Our code checks that every number in the answer is in the results. If not, the app
   shows the tables instead.

## Run each task

<!-- Each owner: add the command for your task here. -->

- Task 1: `docker compose run --rm app python src/task1_dataset.py`
  - Requires Docker Desktop to be running and `SOCRATA_APP_TOKEN` configured in `.env`.
  - Downloads and processes NYPD complaint records from 2022–2024 using PySpark.
  - Saves the cleaned monthly dataset to `data/processed/neighbourhood_month.parquet`.
  - Add `--limit 1000` to run a smaller sample instead of the full dataset.

- Task 2: `docker compose run --rm app python src/task2_outlook.py`
  - Requires Task 1 to be completed and `GROQ_API_KEY` configured in `.env`.
  - Analyzes July and December by default, generating precinct rankings and traveler-friendly LLM summaries.
  - Saves results to `outputs/t2_outlook_<month>.csv` and `reports/t2_summary_<month>.md`.
  - Add `--months 7 12` to specify months, or `--months 7` to analyze only July.

- Task 3: `python -m src.task3_llm_comparison`
  - Asks Groq (`gpt-oss-120b`) and Gemini (`gemini-3.5-flash-lite`) to rate all 77 precincts and estimate monthly incidents, with and without the real Task 1 data (needs `GROQ_API_KEY` and `GEMINI_API_KEY` in `.env`).
  - Saves `outputs/t3_llm_answers.json`, `outputs/t3_comparison.csv` and `outputs/t3_metrics.txt`.
  - Add `--offline` to reuse the cached API responses in `cache/t3/` (no API calls).
  - Add `--self-test` to test the validation and metrics without any API calls.

- Task 4: `python -m src.task4_hotels`
  - Fetches up to 800 NYC hotels and their nightly prices by booking site from the free Xotelo API (no key needed) for the July and December stays, assigns each hotel a precinct with the ray-casting code, finds the cheapest options in and outside Task 2's top-5 precincts, and lists nearby alternatives within 2 km.
  - Saves `outputs/t4_hotels.csv` and `outputs/t4_nearby.csv`.
  - Only fetches what is missing from `cache/xotelo/`, so an interrupted or rate-limited run can simply be rerun; the committed cache covers both stays, so the outputs can be rebuilt without calling Xotelo at all.
  - Prices are for 1 adult; `retrieved_at` records when each price was fetched.
 
- Task 5: `streamlit run app.py` (save example chats: `python -m src.task5_transcripts`)

- Task 6: `python -m src.task6_best_months`
  - Combines `data/city_temperature.csv` with the Task 1 incident table to rank all 12 months by comfort (distance from 70 °F) and reported incident levels, and recommends the top three. No API calls.
  - Saves `outputs/t6_best_months.csv` (one row per month, best first).

- Task 7: `python -m src.task7_evaluation`
  - Sends 26 test questions to the app and checks the answers.
  - Saves `outputs/t7_evaluation.csv` and `outputs/t7_summary.md`.
  - Takes about 12 minutes (it waits between questions because of Groq's free limit).
  - Add `--cached` to reuse saved AI answers (fast, but the times are not real).
 
- Task 8: `python -m src.task8_attractions`
  - Needs `outputs/t4_hotels.csv` to exist first (run Task 4 if it is missing) and `GROQ_API_KEY` in `.env`.
  - Fetches NYC attractions from the Overpass API (reuses `cache/overpass/` after the first run), scores places and precincts for July and December, and asks Groq for a number-checked summary.
  - Saves `outputs/t8_attractions_<7|12>.csv`, `outputs/t8_neighbourhoods_<7|12>.csv` and `outputs/t8_summary_<7|12>.md`.

## Task Documentation

Detailed implementation and testing instructions
for each task are available in the `docs/` folder.

| Task | Description                    | Documentation                                                                               |
| ---- | ------------------------------ | ------------------------------------------------------------------------------------------- |
| 1    | Incident Data Pipeline         | [Task 1](docs/task1.md)                                                                     |
| 2    | Monthly Incident Outlook       | [Task 2](docs/task2.md)                                                                     |
| 3    | LLM Crime Accuracy Comparison  | [Task 3](docs/task3.md)                                                                     |
| 4    | Hotel Search                   | [Task 4](docs/task4.md)                                                                     |
| 5    | Natural-Language Assistant     | [Task 5](#run-the-web-app-task-5), [Extras: methods and calculations](docs/task5_extras.md) |
| 6    | Best Month to Visit            | [Task 6](docs/task6.md)                                                                     |
| 7    | System Evaluation              | [Task 7](#run-each-task)                                                                    |
| 8    | Attractions and Neighbourhoods | [Task 8](docs/task8.md)                                                                     |

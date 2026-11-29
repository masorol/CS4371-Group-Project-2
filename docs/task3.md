# Task 3 — LLM Crime Accuracy Comparison

## Overview

Task 3 evaluates how accurately two Large Language Models (LLMs) estimate reported crime incident levels across New York City police precincts compared to actual NYPD incident data from 2022–2024.

**Models Used:**
- Groq: `openai/gpt-oss-120b`
- Google: `gemini-3.5-flash-lite`

**4 Experiments are Conducted:**
1. Groq without actual incident data
2. Gemini without actual incident data
3. Groq with actual incident data
4. Gemini with actual incident data

## Required Files

**Input:**
- `data/processed/neighbourhood_month.parquet.zip` (Task 1's output, committed zipped; extracted automatically)

**Implementation:**
- `src/task3_llm_comparison.py`
- Reused: `src/incidents.py` (`load_incidents`, `EXCLUDED_PRECINCTS`)

**Generated Outputs:**
- `outputs/t3_llm_answers.json`
- `outputs/t3_comparison.csv`
- `outputs/t3_metrics.txt`

**Cached API Responses:**
- `cache/t3/`

## Setup Instructions

Run all commands from the project's root directory.

### 1. Create a Virtual Environment

**Windows:**
```bash
python -m venv .venv
```

**macOS / Linux:**
```bash
python3 -m venv .venv
```

### 2. Activate the Virtual Environment

**Windows:**
```bash
.venv\Scripts\activate
```

**macOS / Linux:**
```bash
source .venv/bin/activate
```

### 3. Install Dependencies

**Windows / macOS / Linux:**
```bash
python -m pip install -r requirements.txt
```

### 4. Configure API Keys

Copy `.env.example` to `.env`.

**Windows:**
```bash
copy .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Open `.env` and add your API keys:

```dotenv
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key
```

API keys remain private (are not committed to GitHub).

### 5. The Incident Dataset

Task 1's output is committed zipped at `data/processed/neighbourhood_month.parquet.zip` (`data/processed/` is otherwise gitignored). `load_actual()` extracts it automatically the first time it's needed, via `src.incidents.load_incidents()` — no manual unzip step required.

The dataset contains aggregated monthly NYPD incident counts by precinct for 2022–2024.

#### Precinct 116 is excluded

`load_incidents()` (in `src/incidents.py`) excludes `EXCLUDED_PRECINCTS = {116}` by default, and `load_actual()` uses it as-is. The team decided to exclude precinct 116 from the dataset and all rankings: it was newly created from parts of precincts 105 and 113 near the end of 2022–2024, so its few reported incidents reflect when it started, not the area, and would otherwise be the only precinct with incomplete monthly coverage (13 of 36 months missing). With it excluded, every remaining precinct has the full 36 months; `load_actual()` still raises `ValueError: Incomplete precinct coverage` if that ever stops being true, rather than silently filling gaps with zero, so any future gap gets investigated instead of assumed away.

## Running Task 3

### 1. Run the LLM Comparison

**Windows / macOS / Linux:**
```bash
python -m src.task3_llm_comparison
```

This script:
- Loads and validates the processed NYPD incident data.
- Calculates actual monthly incident averages by precinct.
- Queries Groq and Gemini with and without actual data.
- Validates the returned JSON predictions.
- Calculates evaluation metrics.
- Generates the three required output files.

### 2. Run the Self-Test

Tests the validation and metric calculations without making API calls.

**Windows / macOS / Linux:**
```bash
python -m src.task3_llm_comparison --self-test
```

### 3. Run Using Cached API Responses

Regenerates the outputs using previously cached responses without making new API requests.

**Windows / macOS / Linux:**
```bash
python -m src.task3_llm_comparison --offline
```

**Note:** The offline command requires cached responses from a previous successful run with the same models and prompts.

## Evaluation Metrics

Each of the 4 experiments is evaluated using:

1. **Spearman Rank Correlation:** Measures the relationship between the LLM's incident-level ratings and actual monthly incident averages.
2. **Top-5 Overlap:** Counts how many of the actual five highest-incident precincts appear in the LLM's predicted top five.
3. **Median Percentage Error:** Measures the median relative error between estimated and actual monthly incident counts.
4. **Missing/Invented Precincts:** Identifies precincts omitted, invented, duplicated, or returned with invalid predictions.

## Output Files

All generated results are saved to `outputs/`.

| File | Description |
|---|---|
| `t3_llm_answers.json` | LLM responses, prompts, experiment metadata, and validation diagnostics |
| `t3_comparison.csv` | Actual vs. estimated incident counts, ratings, and percentage errors for each experiment |
| `t3_metrics.txt` | Evaluation metrics and overall comparison summary |

## Notes

- The NYPD dataset uses **police precincts** rather than named neighbourhoods.
- LLM-generated incident counts are estimates unless grounded in actual data.
- API responses are cached to avoid unnecessary repeated requests.
- 77 precincts are evaluated (precinct 116 excluded; see "Precinct 116 is excluded" above). Each remaining precinct should have complete monthly records for 2022–2024; incomplete data must be investigated before analysis.
- Reported incident counts should not be interpreted as direct measures of individual visitor safety.
- The final conclusions must be written based on the actual experimental results.

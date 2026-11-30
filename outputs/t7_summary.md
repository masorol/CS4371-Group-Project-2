# Task 7 evaluation results (2026-11-29)

| Measure | Result |
|---|---|
| Test requests | 26 (10 from Appendix B) |
| Extracted fields matching hand labels | 57/58 (98%) |
| Requests with all fields correct | 25/26 |
| Intents correct | 26/26 |
| Correct reply type (answer / follow-up / decline) | 26/26 |
| Follow-ups asked when they should be | 10/10 |
| Declined when they should be | 4/4 |
| Answers passing the number check | 15/15 |
| Median time per request | 0.0 s |
| Mean time per request | 0.5 s (max 7 s) |
| Mean API calls per request | 0.0 (LLM 0.0, Xotelo 0.0) |

## Requests with a problem

- **B3** (Find me a hotel near Times Square for three nights next weekend and show me chea): wrong fields: {"check_in": {"expected": "2026-12-04", "got": "2026-12-02"}}

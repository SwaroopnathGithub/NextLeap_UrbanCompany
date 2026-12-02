# Urban Company: AI Discovery Engine (NextLeap Phase 2)

Collects public customer feedback about Urban Company, tags each post against a codebook built from the
Phase 1 driver tree, corrects for sampling bias, and ranks opportunities for improving 90-day repeat use.

## What's here

| Path | What it is |
|---|---|
| `app.py` | Streamlit engine page: overview, opportunity ranking, themes and drivers, post browser, "ask the data" (Groq) |
| `scripts/` | Collection (Play Store, App Store, consumercomplaints.in), cleaning and de-identification, golden-set selection, LLM tagging, analysis |
| `codebook/codebook.yaml` | Tagging codebook v1 |
| `data/clean/` | Cleaned, de-identified posts (`posts.csv` = analysis sample with weights) |
| `data/tagged/` | LLM tags (`posts_tagged_gemini.csv` is used for analysis; Groq tags are a cross-check) |
| `data/analysis/` | Theme and driver counts, H1-H8 scorecard, opportunity ranking, 1-star trend (`summary.md`) |
| `golden/` | 20-post golden set for human labelling, and the labelling guide |
| `evidence_log.md` | Sources, volumes, method, privacy, limitations, model versions |

## Run locally

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env      # add GEMINI_API_KEY / GROQ_API_KEY
.venv\Scripts\streamlit run app.py
```

On Streamlit Community Cloud, set `GROQ_API_KEY` under the app's Secrets. Only public data was used; usernames
are never stored and personal details are redacted (see `evidence_log.md`).

# Evidence Log v1 (draft) — UC AI Discovery Engine

_Draft started 2026-12-01. Sections marked **TODO** are filled after tagging and the golden-set comparison._

## 1. Sources, volumes and access

| Source | Access method | Raw rows | After cleaning | Date range | Status |
|---|---|---|---|---|---|
| Google Play reviews (UC app `com.urbanclap.urbanclap`, India, English) | `google-play-scraper`, newest first | 21,813 (full 12 months) | 10,533 full (8+ words); **1,783 in analysis sample** | 2025-11-27 to 2026-11-26 | Collected |
| Apple App Store reviews (app id 1032480595, India) | Public apps.apple.com reviews page (Apple's RSS feed now returns empty for all apps) | 10 | 10 | 2019-03 to 2026-11 | Collected, very small |
| consumercomplaints.in (Urban Company page) | Public company + complaint pages allowed by robots.txt, 2.5 s between requests | 44 | 42 | 2024-12-10 to 2026-11-03 | Collected (all complaints in last 24 months) |
| Reddit (city subs + r/india) | Public JSON search | 0 | 0 | — | **Not used.** Reddit blocks unauthenticated scripts (HTTP 403 on www, old and api hosts). Owner decided on 2026-12-01 not to pursue it. |
| YouTube comments | YouTube Data API | 0 | 0 | — | **Not used.** Owner decided on 2026-12-01 not to pursue it. |
| Trustpilot | — | 0 | 0 | — | **Not used.** robots.txt disallows all bots (`User-agent: * / Disallow: /`); page returns 403. |
| UC shareholder letters / earnings calls | Read in the primer | 3–4 docs | — | — | Context only, not customer voice |

**Analysis dataset:** `data/clean/posts.csv`, 1,835 posts (1,783 Play Store + 10 App Store + 42 complaints).

## 2. Sampling and bias corrections

- **Play Store sample:** stratified per calendar month (Dec 2025 – Nov 2026): 50 posts each at 1★, 2–4★ and 5★, only reviews with 8+ words, fixed seed. A `weight` column (true band share in the cleaned full pull ÷ band share in the sample, per month) re-weights results back to the real star mix.
- **Long reviews skew negative:** among 8+ word reviews, 59% are 1★, against 35% across all reviews. Short 5★ reviews ("good") carry no signal and are excluded; star-weighted counts must be read as "among people who wrote something substantive".
- **Complaints** are kept as a separate source and reported separately (complaint-heavy by design).
- **TODO:** "nothing went wrong" theme ranking; churner subset.

## 3. Privacy

- No usernames or author names stored; source ids are one-way hashed.
- Redaction pass on all text (`scripts/clean_combine.py`): names in greetings, sign-offs, signatures, after Mr/Ms, and in forwarded-email headers; emails, phone numbers, order/transaction ids, PIN codes and address blocks. Counts only in `data/clean/redaction_log.txt`.
- Known gap: a name in the middle of a sentence with no cue word can still get through.

## 4. Limitations

1. **No "what people do instead" source.** Reddit and YouTube were dropped, so evidence on alternatives (local providers, WhatsApp groups, going direct to the pro) comes only from app reviews and complaints, where it's rarely stated. Expect low counts for drivers 1b, 2a–2b, 3d and themes T02, T04, T23. Interviews have to fill this gap.
2. **App-store voice dominates** (97% of posts). These are mostly people who are still users; silent churners are under-represented.
3. **iOS is barely represented** (10 posts).
4. **Complaints skew to UC Native products** (RO purifier, smart lock) and support.

## 5. Golden set — TODO

- 20 posts (`golden/golden_set.csv`), seed 20261127: 16 Play Store (6 × 1★, 5 × 2–4★, 5 × 5★), 1 App Store, 3 complaints, 2 Hinglish.
- Human labels: **TODO** (to be done blind, before looking at `golden/golden_engine.csv`).
- Agreement on category / driver / primary theme / something_went_wrong: **TODO** (target ≥ 80% on driver and primary theme).

## 6. AI corrections — TODO

2–3 cases where AI output was rejected or corrected, and why.

## 7. Versions (for repeating the run)

- Codebook: `codebook/codebook.yaml` **v1**
- Tagging prompt: `scripts/tag_posts.py` **p2** (compact codebook: codes + one-line definitions, 3 short examples, evidence quote up to 15 words). Model, prompt version and prompt hash are logged per run in `data/tagged/run_log.jsonl` and per row in the tagged files.
- **Model used for the analysis: Gemini `gemini-3.5-flash-lite`** (free tier), temperature 0, JSON output, batches of 15. 1,833 of 1,835 posts tagged validly (2 failed validation twice and are excluded). File: `data/tagged/posts_tagged_gemini.csv`.
- What happened on the way (1–2 Dec 2026):
  1. Gemini 3.8 / 3.7 Flash returned 503 "high demand" (later also 429 quota) for every full batch; Flash-Lite worked.
  2. The owner approved Groq (`openai/gpt-oss-120b`) as a stand-in. It tagged the 480 newest posts (454 valid) and then hit Groq's free daily token cap (~200k tokens/day), which would have needed 3–4 more days.
  3. Gemini 3.5 Flash-Lite became usable again and tagged all posts, including Groq's 454, so the whole dataset uses **one model**. Groq tags are kept in `data/tagged/posts_tagged.csv` as a cross-check only.
- Engine-to-engine check on the 20 golden posts (Groq vs Gemini, before human labels): category 80%, something_went_wrong 95%, alternative_mentioned 85%, repeat_signal 60%, primary_theme 50%, drivers 18% overlap. Driver and primary-theme tags are the least stable; the human golden labels decide which to trust.
- Logged corrections: evidence quotes over 25 words cut to their first 25 words (still verbatim, flagged `quote_trimmed`); batches with invalid records retried once, then re-tagged with `--retry-invalid`; a batch whose output could not be parsed is split and tagged post by post.

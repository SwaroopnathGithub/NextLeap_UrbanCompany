# AI Evidence Log v1: Urban Company Discovery Engine

_NextLeap PM graduation project, Phase 2 · 10 December 2026_

**Engine:** https://nl-urbancompany-discovery.streamlit.app/ · **Code and data:** https://github.com/SwaroopnathGithub/NextLeap_UrbanCompany

This log shows what the AI discovery engine analysed, how well its tags match a human-labelled golden set, and where AI output was rejected or corrected. Every number below comes from the project's data files.

## 1. Sources and volume

| Source | How it was collected | Collected | Used in the analysis | Dates |
|---|---|---|---|---|
| Google Play reviews (Urban Company app, India, English) | google-play-scraper, newest first, 12 months | 21,813 | 10,533 with 8+ words; stratified sample of **1,783** (50 × 1★, 50 × 2–4★, 50 × 5★ per month, re-weighted to the real star mix) | Dec 2025 – Nov 2026 |
| Apple App Store reviews (India) | Public App Store reviews page (Apple's review RSS feed now returns nothing) | 10 | **10** | 2019 – Nov 2026 |
| consumercomplaints.in (Urban Company page) | Public pages allowed by robots.txt, 2.5 s between requests | 44 | **42** (every complaint from the last 24 months) | Dec 2024 – Nov 2026 |
| Reddit, YouTube | Not used: Reddit blocks unauthenticated scripts (HTTP 403); both dropped by decision on 1 Dec 2026 | 0 | 0 | – |
| Trustpilot | Not used: robots.txt disallows all bots | 0 | 0 | – |

**Analysis dataset: 1,835 posts, of which 1,833 were tagged validly** (2 failed validation twice and were left out).

## 2. How the engine works

- **Cleaning and privacy:** duplicates and posts under 8 words removed. Usernames are never stored, and post ids are one-way hashed. Emails, phone numbers, order IDs, PIN codes, addresses and person names are replaced with markers such as [name]. Names were found with rules plus a model-assisted pass that was reviewed by hand (364 candidate names checked one by one).
- **Tagging:** Gemini 3.5 Flash-Lite, temperature 0, against codebook v1 (13 service categories, 11 drivers from the Phase 1 tree, 24 themes, plus fields for "something went wrong", repeat signal and alternatives).
- **Validation:** every AI record is checked against the codebook: allowed codes only, 1–3 themes, main theme inside the themes, and an evidence quote copied word for word from the post. Failing records are re-tagged.
- **Bias correction:** star-weighting of the Play Store sample. Posts where something went wrong are ranked separately from posts where nothing did, and complaint-site posts are reported separately.
- **Numbers come from the data, not the AI:** the "Ask the data" box computes counts with code, and the AI only writes the prose. On 12 test questions with known answers it scored 10 correct and 2 partly correct, with no wrong numbers.

## 3. Golden set: human labels vs AI tags

**How it was built:** 20 posts across sources and star ratings: 17 Google Play (6 × 1★, 6 × 2–4★, 5 × 5★), 1 App Store, 2 consumercomplaints.in and 3 Hinglish. The set covers complaints, posts where nothing went wrong and loyalty to a particular professional. InstaHelp posts are excluded because InstaHelp is outside the project metric. The project owner labelled all 20 by hand on 10 Dec 2026 **without seeing the AI's tags**, on 5 fields.

| Field | Gemini (analysis model), 20 posts | Groq gpt-oss-120b (cross-check), 13 posts |
|---|---|---|
| Something went wrong (Yes/No) | **19/20 = 95%** (kappa 0.87) | 13/13 = 100% (kappa 1.00) |
| Service category | **16/20 = 80%** (13/15 = 87% excluding posts the human marked "unclear") | 10/13 = 77% |
| Main theme, exact match | **13/20 = 65%** | 4/13 = 31% |
| Main theme is one of the AI's 1–3 themes | **16/20 = 80%** | 4/13 = 31% |
| Loyalty to a particular professional (Yes/No) | **16/20 = 80%** (kappa 0.47) | 11/13 = 85% |
| Leans towards rebooking (Yes/No)* | 11/20 = 55% | 8/13 = 62% |

_*The human answered rebooking as "does the post lean towards booking again?" (Yes/No). The codebook only counts rebooking when the reviewer says so. 8 of the 9 Gemini disagreements on this field are of that kind, so it reflects a difference in the question, not a tagging error._

**Why they disagreed (Gemini, 25 disagreements):** 5 were AI errors. 12 were cases where the post or the legend allows both answers (for example a post that is about both a cancellation fee and poor work). 8 came from the rebooking question above. **Reading:** the AI is reliable on whether something went wrong and on service category. Its main theme is right or among its top three 80% of the time. Its clearest weakness is under-tagging praise for a particular professional, the first correction below. Groq often fell back to "other" (T24), which supports using Gemini for the analysis.

## 4. Three corrections to the AI's output (from the golden set)

### Correction 1: Praise for a particular professional was filed as plain "satisfied"

- **What the AI did:** golden post G05 ("I guarantee for the Bathroom cleaning service of Mr.[name]. Good Job") was tagged main theme T20 "satisfied, no further need", with no loyalty to a professional. The human labelled it T19 "loyal to a particular professional". Groq made the same mistake on G05 and on G10.
- **What we changed:** searched all 1,833 tagged posts for the same pattern: satisfied posts that name or single out a particular professional ("Mr [name] came…", "[name] did…", "thanks to [name]") but carry no T19. Each of the **14 matches** was reviewed by hand, and all 14 were changed to main theme T19.
- **Why it matters:** trusted-professional loyalty is a core repeat driver in the Phase 1 tree. After the fix, posts showing loyalty to a professional rise from 76 to 90, and **"Rebook my preferred professional" moves from #6 to #3** in the opportunity ranking (score 16 → 17, share of posts 4.4% → 5.0%). Codebook v2 rule: when a satisfied post praises a particular professional, the main theme is T19.

### Correction 2: AC work was filed as "appliance repair"

- **What the AI did:** golden post G18 (Hinglish: the technician put the wrong gas in the AC and burnt its PCB) was categorised appliance_repair. The human, and the codebook, put AC work under ac_service_repair.
- **What we changed:** reviewed every post categorised appliance_repair that mentions an AC (4 posts).
  - G18 changed to ac_service_repair.
  - 2 posts that cover both an AC and a washing machine changed to "multiple".
  - 1 post about an air cooler, not an AC, was left as it was.
- **Why it matters:** category comparisons, such as AC service's "won't use again" rate, depend on AC posts being counted as AC. Codebook v2 rule: anything about an AC (servicing, gas, cooling, PCB) is ac_service_repair. When another appliance is also named, the category is "multiple".

### Correction 3: "Bypassed UC to book the same professional" was over-applied

- **What the AI did:** golden post G07 ("technicians… promote third party services run privately by them") was tagged T04 "bypasses UC to the same professional", with loyalty to a professional = Yes. The reviewer never booked anyone directly. The human labelled loyalty = No.
- **What we changed:** reviewed all **9 posts** tagged T04.
  - Removed it from 2 where no customer bypass happens: G07, and a post about two maids' work quality.
  - Kept it on the 4 where the customer did go to the professional directly, and on the 3 where the professional offered to work off the app.
- **Why it matters:** hypothesis H4 (customers bypass UC to rebook the same professional) depends on this tag. Its evidence drops from 10 to 8 posts, so H4 stays "weak" on an honest count. Codebook v2 rule: T04 is for a customer, or a professional who offers to, moving the booking off the app, not for complaints about professionals in general.

All 35 changed fields are logged with the AI's original value and the corrected value in `data/tagged/manual_corrections.csv`. The AI's untouched output is kept in `data/tagged/posts_tagged_gemini_original.csv`, and the golden-set scores above are measured against that original.

## 5. Other places where AI output was rejected

- **"Didn't know UC offers it" was really "UC doesn't offer it here":** at least 10 of the 25 posts the AI tagged T01 ask for a service that isn't available in their area. That's coverage, not awareness, so H1 is reported as having essentially no public evidence.
- **"No reminder" was really "too many notifications":** all 3 posts tagged with the reminder driver complain about promotional notifications, so H3 is reported as no public evidence.
- **Two models disagreed, so one model was used throughout:** Groq and Gemini agreed only 50% on main theme across the golden posts. All posts were therefore tagged by one model (Gemini) to avoid mixing models across time periods.

## 6. Limitations

- There is no source for what people do instead of UC (Reddit and YouTube were not used), so evidence on local providers, WhatsApp groups and going direct to the professional is thin.
- Public reviews skew negative, and customers who quietly stop using UC are absent. H8 ("most non-returners had nothing go wrong") cannot be tested from reviews; all 324 "won't use again" posts describe a problem.
- iOS is barely represented (10 posts). City, household type and acquisition channel are almost never stated (34, 24 and 4 posts).
- The golden set is small (20 posts, one labeller). Agreement figures are indicative, not precise.
- Name removal is model-assisted and reviewed by hand, but a name with no cue around it could still slip through.

## 7. Versions (to repeat the run)

- Codebook v1 (`codebook/codebook.yaml`); tagging prompt p2 (`scripts/tag_posts.py`); model gemini-3.5-flash-lite, temperature 0, batches of 15. Model, prompt version and prompt fingerprint are logged per run in `data/tagged/run_log.jsonl`.
- Golden set and scoring: `golden/labelling_sheet_filled.csv`, `scripts/golden_agreement.py`, and every disagreement with its reason in `golden/agreement_results.md`.
- Analysis: `scripts/analyse.py` (outputs in `data/analysis/`). Answers to the brief's 8 questions: `data/analysis/brief_answers.md`.

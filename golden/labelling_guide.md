# Golden set labelling guide (codebook v1)

You are labelling 20 posts in `golden_set.csv` by hand. Your labels are the "right answers" we will check the AI tagger against, so consistency matters more than speed. Allow ~45–60 minutes.

**The one rule: only tag what the text says. Never guess.** If the post doesn't say it, choose the "not stated" option (`unclear`, `not_stated`, `none_stated`, or leave blank). The star rating is context only; tag from the words.

Full definitions and examples for every option are in `codebook/codebook.yaml`. Copy option names exactly as written there (e.g. `T13_pro_late_or_no_show`).

## How to fill each column

| Column | What to put | Tips |
|---|---|---|
| `human_category` | **One** service: `womens_salon_spa`, `mens_grooming`, `massage`, `cleaning`, `ac_service_repair`, `appliance_repair`, `plumbing_electrical_carpentry`, `pest_control`, `painting_revamp`, `native_ro_lock`, `instahelp`, `multiple`, `unclear` | UC's own RO purifier / smart lock = `native_ro_lock`. Post only about app, fees or support with no service named = `unclear`. |
| `human_drivers` | Zero or more driver codes, separated by `;` e.g. `3c_price_perception; 4a_booking_completes_qualifies` | Tag a driver if the post gives evidence about it, good or bad. A no-show or poor job is `4a`. Price complaints are `3c`. Going to the pro directly is `3d`. Leave blank if none. |
| `human_themes` | Up to **3** theme codes, `;`-separated, most important first | Pick the most specific: extra parts charges = `T11`, not `T10`. |
| `human_primary_theme` | The **one** most important theme | Must also be in `human_themes`. |
| `human_theme_other_description` | ≤5 words, only if you used `T24_other` | e.g. "wants language preference option". |
| `human_something_went_wrong` | `yes` / `no` / `unclear` | A feature request with no failure is usually `no`. |
| `human_repeat_signal` | `loyal_repeat` / `rebooked_uc` / `will_not_use_again` / `intends_bypass` / `not_stated` | Only if they say it: "never using again" = `will_not_use_again`. "I always book UC" = `loyal_repeat`. |
| `human_alternative_mentioned` | `local_provider` / `uc_pro_directly` / `friends_neighbours_whatsapp` / `brand_service_centre` / `other_app` / `diy_or_house_help` / `none_stated` | Mentioning a brand like Whirlpool as the appliance maker is **not** `brand_service_centre`; only tick it if they used or would use the brand's service. |
| `human_city` | City name if written, else blank | Never infer from language or area names you recognise. |
| `human_household_cue` | e.g. "elderly parents", "working couple", "tenant", if written | Blank if not stated. |
| `human_acquisition_channel` | How they found UC, if written ("friend told me", "Instagram ad") | Usually blank. |
| `human_evidence_quote` | ≤25 words **copied exactly** from the post that best supports your primary theme | Keep the original spelling and Hinglish. Don't paraphrase. |

## Worked example

> "Booked AC service, technician came 3 hours late and then charged ₹1,200 extra for gas. Never using UC again, our local AC guy is cheaper."

- category: `ac_service_repair`
- drivers: `4a_booking_completes_qualifies; 3c_price_perception`
- themes: `T11_extra_or_hidden_charges; T13_pro_late_or_no_show; T02_defaults_to_local_provider` · primary: `T11_extra_or_hidden_charges`
- something_went_wrong: `yes` · repeat_signal: `will_not_use_again` · alternative: `local_provider`
- city / household / channel: blank
- evidence_quote: `charged ₹1,200 extra for gas. Never using UC again`

## Tips

- Unsure between two themes? Choose the one the reviewer spends the most words on.
- `[name]`, `[email]`, `[id]` are privacy redactions. Ignore them.
- Long complaints (the `cc_` rows) often touch many themes. Still keep it to 3.
- If a post really fits nothing, use `T24_other` with a short description. Don't force a fit.
- Write any doubts in a note to yourself. Disagreements are useful for improving codebook v2.

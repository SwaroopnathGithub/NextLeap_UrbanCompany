"""Analyse tagged posts -> data/analysis/ (no LLM calls).

Outputs
  theme_counts.csv, driver_counts.csv     raw + weighted, overall and split by
                                          something_went_wrong / category / source
  hypotheses.csv                          H1-H8 scorecard with evidence quotes
  opportunities.csv                       6-10 opportunities scored 1-5 on 4 criteria
  one_star_shift.csv                      what drives the rising 1-star share
  summary.md                              human-readable summary of all of the above

Weights: Play Store rows carry the stratified-sample weight (restores the real star
mix within each month); App Store and complaint rows weigh 1.0. "share" columns are
weighted shares of the posts in that slice.
"""
import os
import re

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS = os.path.join(ROOT, "data", "clean", "posts.csv")
TAGGED = os.path.join(ROOT, "data", "tagged", "posts_tagged.csv")  # Groq gpt-oss-120b
TAGGED_GEMINI = os.path.join(ROOT, "data", "tagged", "posts_tagged_gemini.csv")  # Gemini 3.5 Flash-Lite
FULL = os.path.join(ROOT, "data", "clean", "playstore_full_clean.csv")
RAW_FULL = os.path.join(ROOT, "data", "raw", "playstore_full.csv")
OUT = os.path.join(ROOT, "data", "analysis")
SEED = 7


def load():
    p = pd.read_csv(POSTS)
    parts = []
    for path in (TAGGED_GEMINI,):  # single model for the whole dataset; Groq tags kept as a cross-check only
        if os.path.exists(path):
            x = pd.read_csv(path)
            parts.append(x[x["valid"].astype(str) == "True"])
    t = pd.concat(parts, ignore_index=True).drop_duplicates("post_id", keep="first")
    d = p.merge(t, on="post_id", how="inner")
    d["weight"] = d["weight"].fillna(1.0)
    for c in ["themes", "drivers"]:
        d[c + "_list"] = d[c].fillna("").map(lambda s: [x.strip() for x in s.split(";") if x.strip()])
    d["month"] = d["date"].str[:7]
    return d


# ------------------------------------------------------------------ counts
def count_table(d, list_col, by=None):
    e = d[["post_id", "weight", list_col] + ([by] if by else [])].explode(list_col).dropna(subset=[list_col])
    keys = ([by] if by else []) + [list_col]
    out = e.groupby(keys).agg(posts=("post_id", "nunique"), weighted=("weight", "sum")).reset_index()
    tot = d.groupby(by)["weight"].sum() if by else d["weight"].sum()
    out["share"] = (out["weighted"] / (out[by].map(tot) if by else tot)).round(4)
    out["weighted"] = out["weighted"].round(1)
    return out.sort_values(keys[:-1] + ["weighted"], ascending=[True] * (len(keys) - 1) + [False])


def counts(d):
    frames = {}
    for name, col in [("theme", "themes_list"), ("driver", "drivers_list")]:
        parts = [count_table(d, col).assign(split="all", group="all")]
        for by in ["something_went_wrong", "category", "source"]:
            t = count_table(d, col, by).rename(columns={by: "group"}).assign(split=by)
            parts.append(t)
        f = pd.concat(parts, ignore_index=True)[["split", "group", col, "posts", "weighted", "share"]]
        f = f.rename(columns={col: name})
        f.to_csv(os.path.join(OUT, f"{name}_counts.csv"), index=False)
        frames[name] = f
    prim = count_table(d.assign(p=d["primary_theme"].map(lambda x: [x])), "p", "something_went_wrong")
    prim.rename(columns={"p": "primary_theme"}).to_csv(os.path.join(OUT, "primary_theme_by_wrong.csv"), index=False)
    return frames


# ------------------------------------------------------------------ hypotheses
def has_theme(d, *codes):
    return d["themes_list"].map(lambda ts: any(t.startswith(c) for t in ts for c in codes))


def has_driver(d, *codes):
    return d["drivers_list"].map(lambda ts: any(t.startswith(c) for t in ts for c in codes))


def rx(d, pattern):
    return d["text"].str.contains(pattern, case=False, regex=True, na=False)


def quotes(d, mask, n=3):
    s = d[mask & d["evidence_quote"].notna()]
    if s.empty:
        return ""
    s = s.sort_values("word_count", ascending=False).head(12).sample(min(n, len(s.head(12))), random_state=SEED)
    return " || ".join(f'"{q}" [{pid}]' for q, pid in zip(s["evidence_quote"], s["post_id"]))


def status(n, share):
    if n >= 20 and share >= 0.02:
        return "supported"
    if n >= 3:
        return "weak"
    return "no public evidence"


def hypotheses(d):
    W = d["weight"].sum()
    H = [
        ("H1", "Customers don't know UC offers the service",
         has_theme(d, "T01") | (has_driver(d, "2a") & rx(d, r"didn'?t know|did not know|wasn'?t aware|not aware|no idea (?:that|uc|urban)"))),
        ("H2", "Defaults to a local provider for small jobs",
         has_theme(d, "T02", "T09") | (d["alternative_mentioned"] == "local_provider")),
        ("H3", "No idea when upkeep is due",
         has_theme(d, "T03") | has_driver(d, "2c")),
        ("H4", "Bypasses UC to book the same pro directly",
         has_theme(d, "T04") | has_driver(d, "3d") | (d["alternative_mentioned"] == "uc_pro_directly")
         | (d["repeat_signal"] == "intends_bypass")),
        ("H5", "Seasonal repeats fall outside the 90-day window",
         has_theme(d, "T06")),
        ("H6", "InstaHelp-first users don't try core services",
         (d["category"] == "instahelp") & rx(d, r"only (?:use|book|for) insta|just insta|never (?:tried|used|booked) (?:any )?other")),
        ("H7", "One household member does all the booking",
         d["household_cue"].notna() & rx(d, r"my (?:wife|husband|mother|mom|father|dad|parents|son|daughter|family)")),
    ]
    rows = []
    for hid, label, m in H:
        n = int(m.sum())
        share = d.loc[m, "weight"].sum() / W
        rows.append({"id": hid, "hypothesis": label, "supporting_posts": n, "weighted_share": round(share, 4),
                     "status": status(n, share), "evidence": quotes(d, m)})
    # H8: among stated non-returners, how many had nothing go wrong?
    leave = d["repeat_signal"] == "will_not_use_again"
    nothing = leave & (d["something_went_wrong"] == "no")
    n_leave, n_nothing = int(leave.sum()), int(nothing.sum())
    share8 = (d.loc[nothing, "weight"].sum() / d.loc[leave, "weight"].sum()) if n_leave else 0
    st8 = ("supported" if share8 > 0.5 else "not supported (most non-returners report a problem)") if n_leave >= 20 \
        else "no public evidence"
    rows.append({"id": "H8", "hypothesis": "Most non-returners had nothing go wrong",
                 "supporting_posts": n_nothing, "weighted_share": round(share8, 4),
                 "status": f"{st8}; {n_nothing} of {n_leave} 'will not use again' posts had nothing go wrong",
                 "evidence": quotes(d, nothing) or quotes(d, leave)})
    h = pd.DataFrame(rows)
    h.to_csv(os.path.join(OUT, "hypotheses.csv"), index=False)
    return h


# ------------------------------------------------------------------ opportunities
# (id, name, themes, customer-side addressability 1-5, why, is it a repeat mechanic?)
OPPS = [
    ("O1", "Rebook my preferred professional", ["T05", "T19", "T04"], 5,
     "App-side: rebook / favourite-pro flow, availability visibility", True),
    ("O2", "Remind me when the next service is due", ["T03", "T06", "T07"], 5,
     "App-side: due-date reminders, seasonal nudges", True),
    ("O3", "Make other services discoverable", ["T01", "T02", "T09"], 4,
     "App-side: cross-category discovery, small-job bundles", True),
    ("O4", "Reach a human and get refunds resolved", ["T15", "T16"], 4,
     "Customer support channel and refund flow", False),
    ("O5", "Reliable slots: no-shows, late arrivals, cancellations", ["T13", "T14"], 2,
     "Partly customer-side (live tracking, auto-rebook); root cause is pro management (off-limits)", False),
    ("O6", "No surprise charges", ["T11"], 2,
     "Quote transparency is customer-side; the price itself is off-limits", False),
    ("O7", "Better booking and app experience", ["T22"], 4,
     "App UX: slots, payments, add-ons, language", False),
    ("O8", "Native product reliability and after-sales", ["T17"], 3,
     "Product + service process; partly hardware", False),
    ("O9", "InstaHelp experience", ["T21"], 3,
     "Product design of InstaHelp; partly supply", False),
    ("O10", "Professional quality and safety", ["T12", "T18"], 1,
     "Pro training/management: off-limits", False),
    ("O11", "Overall price level", ["T10"], 1,
     "Pricing: off-limits", False),
]


def band(v, cuts):
    for score, c in zip([5, 4, 3, 2], cuts):
        if v >= c:
            return score
    return 1


def opportunities(d):
    W = d["weight"].sum()
    rows = []
    for oid, name, codes, addr, why, repeat_mech in OPPS:
        m = has_theme(d, *codes)
        n = int(m.sum())
        share = d.loc[m, "weight"].sum() / W
        churn = (d.loc[m, "repeat_signal"] == "will_not_use_again").mean() if n else 0
        n_src = d.loc[m, "source"].nunique()
        freq = band(share, [0.15, 0.08, 0.04, 0.015])
        impact = band(churn, [0.30, 0.20, 0.10, 0.05])
        if repeat_mech:  # directly governs whether the next booking happens
            impact = max(impact, 4)
        evid = band(n, [100, 50, 20, 8])
        if evid >= 4 and n_src < 2:
            evid -= 1
        rows.append({"id": oid, "opportunity": name, "themes": "+".join(codes), "posts": n,
                     "weighted_share": round(share, 4), "will_not_use_again_rate": round(churn, 3),
                     "sources": n_src, "frequency": freq, "impact_90d_repeat": impact,
                     "addressability": addr, "evidence_strength": evid,
                     "total": freq + impact + addr + evid, "addressability_note": why,
                     "example": quotes(d, m, 1)})
    o = pd.DataFrame(rows).sort_values(["total", "weighted_share"], ascending=False)
    o.insert(0, "rank", range(1, len(o) + 1))
    o.to_csv(os.path.join(OUT, "opportunities.csv"), index=False)
    return o


# ------------------------------------------------------------------ 1-star shift
def one_star_shift(d):
    full = pd.read_csv(FULL)
    full["month"] = full["date"].str[:7]
    raw = pd.read_csv(RAW_FULL, usecols=["date", "rating"])
    raw["month"] = raw["date"].str[:7]
    monthly = pd.DataFrame({
        "one_star_share_all": raw.groupby("month")["rating"].apply(lambda r: round((r == 1).mean(), 3)),
        "one_star_share_8plus_words": full.groupby("month")["rating"].apply(lambda r: round((r == 1).mean(), 3)),
        "reviews_all": raw.groupby("month").size(),
    })
    monthly.index.name = "month"
    monthly.to_csv(os.path.join(OUT, "one_star_by_month.csv"))
    ps = d[(d["source"] == "playstore") & (d["band"].astype(str) == "1")].copy()
    ps["period"] = ps["month"].map(lambda m: "Dec-Jan" if m in ("2025-12", "2026-01") else
                                   ("Apr-Nov" if m >= "2026-04" else "Feb-Mar"))
    ps = ps[ps["period"] != "Feb-Mar"]
    rows = []
    for kind, col in [("theme", "themes_list"), ("category", "category")]:
        e = ps.explode(col) if kind == "theme" else ps
        tab = e.groupby(["period", col]).size().unstack(0).fillna(0)
        n = ps.groupby("period").size()
        share = (tab / n).round(3).reindex(columns=["Dec-Jan", "Apr-Nov"], fill_value=0)
        share["change_pts"] = ((share.get("Apr-Nov", 0) - share.get("Dec-Jan", 0)) * 100).round(1)
        share = share.reset_index().rename(columns={col: "value"}).assign(kind=kind)
        rows.append(share)
    shift = pd.concat(rows, ignore_index=True).sort_values("change_pts", ascending=False)
    shift.to_csv(os.path.join(OUT, "one_star_shift.csv"), index=False)
    return monthly, shift, ps.groupby("period").size().to_dict()


# ------------------------------------------------------------------ summary
def md_table(df, cols):
    out = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for _, r in df[cols].iterrows():
        out += "| " + " | ".join(str(r[c]) for c in cols) + " |\n"
    return out


MIN_CAT_POSTS = 25  # a category needs this many tagged posts before its rate is compared


def opp_quotes(d, codes, n=3):
    """Quotes from posts whose PRIMARY theme is one of the opportunity's themes, spread
    across sources where possible, 6-25 words, fixed seed."""
    prim = d["primary_theme"].fillna("").map(lambda t: any(t.startswith(c) for c in codes))
    q = d[prim & d["evidence_quote"].notna()].copy()
    q["qlen"] = q["evidence_quote"].str.split().str.len()
    q = q[q["qlen"].between(6, 25)]
    if q.empty:
        return ""
    picks = []
    for src in ["playstore", "consumercomplaints", "appstore"]:
        s = q[q["source"] == src]
        if not s.empty and len(picks) < n:
            picks.append(s.sample(1, random_state=SEED))
    rest = q.drop(pd.concat(picks).index) if picks else q
    if len(picks) < n and not rest.empty:
        picks.append(rest.sample(min(n - len(picks), len(rest)), random_state=SEED))
    s = pd.concat(picks).head(n)
    return " || ".join(f'"{x}" [{pid}]' for x, pid in zip(s["evidence_quote"], s["post_id"]))


def opportunity_segments(d, o):
    """Where each opportunity is strongest: weighted rate per category (share of that
    category's posts that raise the opportunity, vs the overall rate), cities named in
    those posts, and 3 example quotes."""
    cat_tot = d.groupby("category")["weight"].sum()
    cat_n = d.groupby("category").size()
    rows, long_rows = [], []
    W = d["weight"].sum()
    for _, r in o.iterrows():
        codes = [c for name_codes in [r["themes"].split("+")] for c in name_codes]
        m = has_theme(d, *codes)
        overall = d.loc[m, "weight"].sum() / W
        cat_hit = d[m].groupby("category")["weight"].sum()
        rate = (cat_hit / cat_tot).fillna(0)
        rate = rate[cat_n.reindex(rate.index).fillna(0) >= MIN_CAT_POSTS]
        rate = rate[rate.index != "unclear"].sort_values(ascending=False)
        for cat, v in rate.items():
            long_rows.append({"id": r["id"], "opportunity": r["opportunity"], "category": cat,
                              "category_posts": int(cat_n[cat]), "posts_with_opportunity": int((m & (d["category"] == cat)).sum()),
                              "weighted_rate": round(v, 3), "lift_vs_overall": round(v / overall, 2) if overall else None})
        top = [f"{c} ({v:.0%}, {v / overall:.1f}x)" for c, v in rate.head(3).items()] if overall else []
        cities = (d.loc[m, "city"].dropna().astype(str).str.strip().str.title()
                  .replace({"Bengaluru": "Bangalore", "Gurugram": "Gurgaon", "New Delhi": "Delhi"}))
        city_counts = cities[cities != ""].value_counts().head(4)
        rows.append({"rank": r["rank"], "id": r["id"], "opportunity": r["opportunity"], "posts": int(m.sum()),
                     "overall_rate": round(overall, 3),
                     "strongest_categories": "; ".join(top),
                     "cities_named": "; ".join(f"{c} ({n})" for c, n in city_counts.items()) or "none stated",
                     "posts_naming_a_city": int(cities.ne("").sum()),
                     "quotes": opp_quotes(d, codes)})
    seg = pd.DataFrame(rows)
    seg.to_csv(os.path.join(OUT, "opportunity_segments.csv"), index=False)
    pd.DataFrame(long_rows).to_csv(os.path.join(OUT, "opportunity_by_category.csv"), index=False)
    return seg


def main():
    os.makedirs(OUT, exist_ok=True)
    d = load()
    frames = counts(d)
    h = hypotheses(d)
    o = opportunities(d)
    seg = opportunity_segments(d, o)
    monthly, shift, nper = one_star_shift(d)

    th = frames["theme"]
    lines = ["# Analysis summary", "",
             f"Tagged posts analysed: {len(d):,} ({d['source'].value_counts().to_dict()})",
             f"Models: {d['model'].value_counts().to_dict()}", ""]
    for g in ["no", "yes"]:
        t = th[(th["split"] == "something_went_wrong") & (th["group"] == g)].head(10)
        lines += [f"## Top 10 weighted themes: something_went_wrong = {g} ({int((d['something_went_wrong'] == g).sum())} posts)", "",
                  md_table(t, ["theme", "posts", "weighted", "share"])]
    lines += ["## H1-H8 scorecard", "", md_table(h, ["id", "hypothesis", "supporting_posts", "weighted_share", "status"]),
              "## Opportunity ranking", "",
              md_table(o, ["rank", "opportunity", "posts", "weighted_share", "frequency", "impact_90d_repeat",
                           "addressability", "evidence_strength", "total"]),
              f"## Where each opportunity is strongest (categories with {MIN_CAT_POSTS}+ posts; rate = weighted share "
              "of that category's posts raising it; Nx = vs overall)", "",
              md_table(seg, ["rank", "opportunity", "overall_rate", "strongest_categories", "cities_named"]),
              "## 1-star share by month (full Play Store pull)", "",
              md_table(monthly.reset_index(), ["month", "reviews_all", "one_star_share_all", "one_star_share_8plus_words"]),
              f"## What changed inside 1-star reviews (Dec-Jan vs Apr-Nov; n = {nper})", "",
              md_table(shift.head(8), ["kind", "value", "Dec-Jan", "Apr-Nov", "change_pts"])]
    with open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()

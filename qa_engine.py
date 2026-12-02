"""Question answering over the tagged posts, built so numbers never come from the LLM.

1. route(question)        keyword router -> filters (themes, categories, stars, sentiment,
                          repeat intent, source, month) plus which pre-computed analysis
                          tables are relevant (opportunities, hypotheses, 1-star trend)
2. compute_stats(...)     exact counts and weighted shares with pandas
3. retrieve(...)          BM25 over text + evidence quote inside the filtered posts
4. build_messages(...)    compact prompt: stats table + 20 short quotes with post ids
5. verify_citations(...)  strip any cited post id that was not in the retrieved set

The LLM only writes prose from the given stats and quotes.
"""
import math
import os
import re
from collections import Counter

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
ANALYSIS = os.path.join(ROOT, "data", "analysis")

THEME_NAMES = {
    "T01": "didn't know UC offers it", "T02": "defaults to a local provider", "T03": "forgot / no reminder",
    "T04": "bypasses UC to the same pro", "T05": "can't rebook preferred pro", "T06": "seasonal need",
    "T07": "event or festival trigger", "T08": "urgent breakdown", "T09": "small job not worth the app",
    "T10": "price too high", "T11": "extra or hidden charges", "T12": "professional quality issue",
    "T13": "pro late or no-show", "T14": "cancellation or reschedule", "T15": "support unreachable",
    "T16": "refund problem", "T17": "Native product defect", "T18": "trust or safety",
    "T19": "loyal to a pro (positive)", "T20": "satisfied, no further need", "T21": "InstaHelp experience",
    "T22": "app or booking UX", "T23": "switched to another app", "T24": "other",
}

# keyword -> theme codes (lower-case regex fragments)
THEME_SYN = [
    (r"refund|money back|reimburse", ["T16"]),
    (r"\bsupport\b|customer care|helpline|call centre|call center|chat ?bot|\bbot\b|contact|reach (?:a|any)? ?human|escalat", ["T15"]),
    (r"cancel|reschedul", ["T14"]),
    (r"late|no[- ]?show|did ?n.?t (?:come|turn up|show)|never came|delay|wait(?:ed|ing)", ["T13"]),
    (r"quality|rude|behaviou?r|damag|broke|poor work|unskilled|untrained|careless", ["T12"]),
    (r"extra charge|hidden|overcharg|charged more|additional charge|visiting charge|surprise charge", ["T11"]),
    (r"price|pric(?:ey|ing)|expensive|costly|cost|afford|cheap", ["T10"]),
    (r"rebook|same (?:pro|professional|person|beautician|technician)|favou?rite (?:pro|professional)|preferred (?:pro|professional)", ["T05", "T19"]),
    (r"loyal|my (?:usual|regular) (?:pro|professional)", ["T19"]),
    (r"safety|safe|theft|stole|fraud|scam|harass", ["T18"]),
    (r"\bapp\b|booking|slot|payment|ux|interface|login", ["T22"]),
    (r"switch|other app|competitor|snabbit|pronto|yes ?madam|housejoy|justdial", ["T23"]),
    (r"local (?:guy|provider|plumber|electrician|person|worker)|nearby (?:technician|shop)", ["T02"]),
    (r"remind|reminder|notification|due", ["T03"]),
    (r"season|summer|monsoon|winter", ["T06"]),
    (r"festival|diwali|wedding|guests|moving|shifting", ["T07"]),
    (r"urgent|emergency|breakdown", ["T08"]),
    (r"small job|minor (?:job|repair|work)|not worth", ["T09"]),
    (r"didn.?t know|did not know|not aware|unaware|didn.?t realise", ["T01"]),
    (r"defect|faulty|purifier|\bro\b|smart ?lock|native", ["T17"]),
    (r"insta ?help|insta maid", ["T21"]),
]
CATEGORY_SYN = [
    (r"\bac\b|air ?condition", "ac_service_repair"),
    (r"salon|wax|facial|thread|pedicure|manicure|makeup|beautician|women", "womens_salon_spa"),
    (r"haircut|hair cut|shave|beard|men'?s|grooming", "mens_grooming"),
    (r"massage|spa\b|therap", "massage"),
    (r"clean", "cleaning"),
    (r"washing machine|fridge|refrigerator|\btv\b|microwave|geyser|chimney|appliance", "appliance_repair"),
    (r"plumb|electric|carpent|tap\b|leak|wiring|fan\b", "plumbing_electrical_carpentry"),
    (r"pest|cockroach|termite|bed ?bug", "pest_control"),
    (r"paint|waterproof|polish", "painting_revamp"),
    (r"purifier|\bro\b|native|smart ?lock", "native_ro_lock"),
    (r"insta ?help|insta maid|\bmaid\b|house ?help", "instahelp"),
]
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
STOP = set("""a an the and or but of to in on for with about from by at is are was were be been do does did
what which who whom why how when where much many most more top main common commonly people customers customer
users user say says said mention mentions talk talks about uc urban company their they them this that these those
there any some show shows up please tell me give list posts post reviews review data dataset problems problem issues
issue complain complaints complaint""".split())


def _has(q, pattern):
    return re.search(pattern, q) is not None


def route(question):
    """Map a question to dataframe filters and relevant analysis tables."""
    q = question.lower()
    r = {"themes": [], "categories": [], "rating": None, "wrong": None, "repeat": None,
         "source": None, "months": [], "tables": [], "notes": []}
    for pat, codes in THEME_SYN:
        if _has(q, pat):
            r["themes"] += [c for c in codes if c not in r["themes"]]
    for pat, cat in CATEGORY_SYN:
        if _has(q, pat) and cat not in r["categories"]:
            r["categories"].append(cat)
    # InstaHelp / Native are categories AND themes; keep the category, drop duplicate theme filter
    if "instahelp" in r["categories"]:
        r["themes"] = [t for t in r["themes"] if t != "T21"]
    if "native_ro_lock" in r["categories"]:
        r["themes"] = [t for t in r["themes"] if t != "T17"]
    if _has(q, r"\b1[- ]?star|one[- ]star|lowest rat"):
        r["rating"] = 1
    elif _has(q, r"\b5[- ]?star|five[- ]star"):
        r["rating"] = 5
    if _has(q, r"happy|satisf|prais|love|like about|positive|good about|compliment|delight"):
        r["wrong"] = "no"
        r["themes"] = [t for t in r["themes"] if t not in ("T10",)]
    elif _has(q, r"complain|problem|issue|wrong|bad|worst|fail|frustrat|angry|negative|pain point"):
        r["wrong"] = "yes"
    if _has(q, r"won.?t use|not use .* again|never (?:use|book)|stop(?:ped)? using|uninstall|leave|left|quit|churn|won.?t (?:book|come back)|again"):
        r["repeat"] = "will_not_use_again"
    elif _has(q, r"repeat|loyal|regular|come back|rebook(?:ed)? uc|keep using"):
        r["repeat"] = "loyal_or_rebooked"
    if _has(q, r"app ?store|ios|iphone|apple"):
        r["source"] = "appstore"
    elif _has(q, r"complaint site|consumer ?complaints|complaint forum"):
        r["source"] = "consumercomplaints"
    elif _has(q, r"play ?store|android|google"):
        r["source"] = "playstore"
    for name, num in MONTHS.items():
        if _has(q, rf"\b{name[:3]}\w*\b"):
            r["months"].append(num)
    if _has(q, r"since (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)") and r["months"]:
        r["months"] = list(range(min(r["months"]), 13))
    if _has(q, r"opportunit|priorit|rank|score|should .* (?:fix|focus)|biggest .* (?:fix|lever)"):
        r["tables"].append("opportunities")
    if _has(q, r"hypothes|\bh[1-8]\b"):
        r["tables"].append("hypotheses")
    if _has(q, r"trend|over time|month|share of 1|1[- ]?star share|rising|grew|increase|decrease|spike|"
               r"(?:share|percent|proportion|%).*1[- ]?star|1[- ]?star.*(?:share|percent|proportion|%)"):
        r["tables"].append("one_star")
    if _has(q, r"strongest|which categor|which service|where .* most|segment"):
        r["tables"].append("segments")
    if _has(q, r"\bcity|cities|bangalore|bengaluru|mumbai|delhi|pune|hyderabad|chennai|kolkata|gurgaon|noida|location|area"):
        r["notes"].append("Very few posts name a city (about 34 of 1,833), so city-level conclusions are not reliable.")
    if _has(q, r"seasonal|90[- ]day|household|who books|insta ?help[- ]first"):
        r["notes"].append("Public reviews carry almost no evidence on seasonal timing, 90-day windows or who in the "
                          "household books (hypotheses H5-H7 have no public evidence).")
    # questions about the pre-computed scorecards are answered from those tables, not a filtered subset
    if set(r["tables"]) & {"hypotheses", "opportunities"} and not r["categories"]:
        r.update(themes=[], wrong=None, repeat=None, rating=None)
    r["city"] = _has(q, r"\bcity|cities|location|area")
    return r


def apply_filters(d, r, use_themes=True):
    m = pd.Series(True, index=d.index)
    if r["categories"]:
        m &= d["category"].isin(r["categories"])
    if use_themes and r["themes"]:
        m &= d["themes"].fillna("").map(lambda s: any(t in s for t in r["themes"]))
    if r["rating"] is not None:
        m &= d["rating"] == r["rating"]
    if r["wrong"]:
        m &= d["something_went_wrong"] == r["wrong"]
    if r["repeat"] == "will_not_use_again":
        m &= d["repeat_signal"] == "will_not_use_again"
    elif r["repeat"] == "loyal_or_rebooked":
        m &= d["repeat_signal"].isin(["loyal_repeat", "rebooked_uc"])
    if r["source"]:
        m &= d["source"] == r["source"]
    if r["months"]:
        mm = pd.to_datetime(d["date"].astype(str).str[:10], errors="coerce").dt.month
        m &= mm.isin(r["months"])
    return d[m]


def _share_table(sub, col, label, top=6, multi=False):
    if sub.empty:
        return pd.DataFrame()
    x = sub[["post_id", "weight", col]].copy()
    if multi:
        x[col] = x[col].fillna("").str.split(";")
        x = x.explode(col)
        x[col] = x[col].str.strip()
        x = x[x[col] != ""]
    g = x.groupby(col).agg(posts=("post_id", "nunique"), w=("weight", "sum"))
    g["share"] = (g["w"] / sub["weight"].sum() * 100).round(1)
    g = g.sort_values("w", ascending=False).head(top).drop(columns="w").reset_index()
    g.insert(0, "breakdown", label)
    g = g.rename(columns={col: "value"})
    if col in ("primary_theme", "themes"):
        g["value"] = g["value"].map(lambda v: f"{v} ({THEME_NAMES.get(str(v)[:3], '')})")
    return g


def compute_stats(d, r):
    """Exact numbers for the filtered subset (falls back to dropping theme filters if empty)."""
    sub = apply_filters(d, r)
    relaxed = False
    if len(sub) < 5 and r["themes"]:
        sub = apply_filters(d, r, use_themes=False)
        relaxed = True
    total_w = d["weight"].sum()
    head = pd.DataFrame([{
        "breakdown": "matching posts", "value": "all filters" + (" (theme filter relaxed)" if relaxed else ""),
        "posts": len(sub), "share": round(sub["weight"].sum() / total_w * 100, 1) if total_w else 0.0}])
    parts = [head,
             _share_table(sub, "primary_theme", "main theme"),
             _share_table(sub, "themes", "theme mentioned (posts can have up to 3)", multi=True),
             _share_table(sub, "category", "category", top=5),
             _share_table(sub, "something_went_wrong", "something went wrong", top=3),
             _share_table(sub, "repeat_signal", "repeat signal", top=4),
             _share_table(sub, "source", "source", top=3)]
    if r.get("city"):
        named = sub[sub["city"].notna() & (sub["city"].astype(str).str.strip() != "")]
        named = named.assign(city=named["city"].astype(str).str.strip().str.title()
                             .replace({"Bengaluru": "Bangalore", "Gurugram": "Gurgaon", "New Delhi": "Delhi"}))
        c = _share_table(named, "city", "city (only posts that name one)", top=8)
        if not c.empty:
            c["share"] = ""  # shares of a tiny subset would mislead
            parts.append(c)
        parts.append(pd.DataFrame([{"breakdown": "posts naming any city", "value": "", "posts": len(named), "share": ""},
                                   {"breakdown": "posts not naming a city", "value": "", "posts": len(sub) - len(named),
                                    "share": ""}]))
    stats = pd.concat([p for p in parts if not p.empty], ignore_index=True)
    return sub, stats, relaxed


def analysis_tables(r):
    out = {}
    try:
        if "opportunities" in r["tables"]:
            o = pd.read_csv(os.path.join(ANALYSIS, "opportunities.csv"))
            o = o.rename(columns={"total": "score_out_of_20", "weighted_share": "weighted_share_of_posts"})
            out["Opportunity ranking (pre-computed; score_out_of_20 is the ranking score)"] = o[
                ["rank", "opportunity", "score_out_of_20", "posts", "weighted_share_of_posts"]]
        if "hypotheses" in r["tables"]:
            h = pd.read_csv(os.path.join(ANALYSIS, "hypotheses.csv"))
            out["Hypothesis scorecard (pre-computed)"] = h[["id", "hypothesis", "supporting_posts", "status"]]
        if "one_star" in r["tables"]:
            m = pd.read_csv(os.path.join(ANALYSIS, "one_star_by_month.csv"))
            out["1-star share by month, all Play Store reviews (pre-computed)"] = m[["month", "reviews_all", "one_star_share_all"]]
        if "segments" in r["tables"]:
            s = pd.read_csv(os.path.join(ANALYSIS, "opportunity_segments.csv"))
            out["Where each opportunity is strongest (pre-computed)"] = s[["rank", "opportunity", "strongest_categories"]]
    except FileNotFoundError:
        pass
    return out


def _tokens(s):
    return [w for w in re.findall(r"[a-z0-9]+", str(s).lower()) if w not in STOP and len(w) > 2]


def retrieve(sub, question, k=20):
    """BM25 over text + evidence quote within the filtered posts; ties broken by length."""
    if sub.empty:
        return sub
    q_terms = set(_tokens(question))
    docs = [_tokens(f"{t} {q} {q}") for t, q in zip(sub["text"], sub["evidence_quote"].fillna(""))]
    n = len(docs)
    avg = sum(len(x) for x in docs) / max(n, 1)
    df = Counter(w for doc in docs for w in set(doc) if w in q_terms)
    scores = []
    for doc in docs:
        tf = Counter(doc)
        s = 0.0
        for w in q_terms:
            if tf[w]:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(doc) / max(avg, 1)))
        scores.append(s)
    out = sub.assign(_bm25=scores)
    # diversity: prefer posts with an evidence quote and different main themes
    out = out.sort_values(["_bm25", "word_count"], ascending=False)
    picked, seen = [], Counter()
    for idx, row in out.iterrows():
        if seen[row["primary_theme"]] >= max(4, k // 3):
            continue
        picked.append(idx)
        seen[row["primary_theme"]] += 1
        if len(picked) >= k:
            break
    return out.loc[picked]


def _fmt_table(df):
    cols = list(df.columns)
    lines = [" | ".join(cols)] + [" | ".join(str(v) for v in row) for row in df.itertuples(index=False)]
    return "\n".join(lines)


SYSTEM = (
    "You answer questions about Urban Company customer feedback for a product team. You are given (1) STATS "
    "computed exactly from the tagged dataset and (2) QUOTES from individual posts, each with a post id. Rules: "
    "use ONLY these. Every number you write must appear in STATS or in a pre-computed table; never compute, "
    "estimate or invent other numbers. Shares are weighted % of posts. 'main theme' = each post's single "
    "main theme; 'theme mentioned' = any of its up to 3 themes (use this for 'most common' questions).  Cite post ids in square brackets after "
    "claims that a quote supports, e.g. [ps_abc123], and only ids from QUOTES. If the data doesn't cover the "
    "question, say so plainly. Lead with a 1-2 sentence answer, then up to 5 short bullets. Keep under 220 words."
)


def build_messages(question, r, stats, tables, quotes):
    notes = "\n".join(f"NOTE: {n}" for n in r["notes"])
    tbl = "\n\n".join(f"{name}:\n{_fmt_table(df)}" for name, df in tables.items())
    q_lines = "\n".join(
        f"[{row.post_id}] ({row.source}, {str(row.date)[:10]}, rating {'' if pd.isna(row.rating) else int(row.rating)}, "
        f"theme {row.primary_theme}) \"{str(row.evidence_quote or '')[:160]}\" | {str(row.text)[:180]}"
        for row in quotes.itertuples())
    user = (f"QUESTION: {question}\n\nFILTERS APPLIED: {describe(r)}\n{notes}\n\nSTATS:\n{_fmt_table(stats)}\n\n"
            f"{tbl}\n\nQUOTES:\n{q_lines}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def describe(r):
    parts = []
    if r["themes"]:
        parts.append("themes " + ", ".join(f"{t} {THEME_NAMES[t]}" for t in r["themes"]))
    if r["categories"]:
        parts.append("category " + ", ".join(r["categories"]))
    if r["rating"] is not None:
        parts.append(f"{r['rating']}-star only")
    if r["wrong"]:
        parts.append("something went wrong = " + r["wrong"])
    if r["repeat"]:
        parts.append("repeat signal = " + r["repeat"].replace("_", " "))
    if r["source"]:
        parts.append("source " + r["source"])
    if r["months"]:
        parts.append("months " + ",".join(str(m) for m in r["months"]))
    return "; ".join(parts) or "none (all posts)"


ID_RE = re.compile(r"\b(?:ps|as|cc)_[0-9a-f]{16}\b")


def verify_citations(answer, allowed_ids):
    """Remove cited ids that were not in the retrieved quotes; return cleaned answer and the ids kept."""
    bad = [i for i in ID_RE.findall(answer) if i not in allowed_ids]
    for i in set(bad):
        answer = re.sub(rf",?\s*\[?{re.escape(i)}\]?", "", answer)
    answer = re.sub(r"\[\s*\]", "", answer)
    kept = [i for i in dict.fromkeys(ID_RE.findall(answer)) if i in allowed_ids]
    return answer, kept, sorted(set(bad))


def ask(question, d, llm_call):
    """Full pipeline. llm_call(messages) -> (text, model) or (None, None)."""
    r = route(question)
    sub, stats, relaxed = compute_stats(d, r)
    tables = analysis_tables(r)
    pool = sub if len(sub) >= 5 else d
    quotes = retrieve(pool, question, k=20)
    msgs = build_messages(question, r, stats, tables, quotes)
    text, model = llm_call(msgs)
    result = {"route": r, "filters": describe(r), "stats": stats, "tables": tables, "quotes": quotes,
              "model": model, "answer": None, "cited": [], "removed": []}
    if text:
        clean, kept, bad = verify_citations(text, set(quotes["post_id"]))
        result.update(answer=clean, cited=kept, removed=bad)
    return result

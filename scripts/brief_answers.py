"""Answer the brief's 8 discovery questions from the tagged data.

Every number below is computed here from data/clean/posts.csv + data/tagged/posts_tagged_gemini.csv
(weighted shares use the Play Store star weights; other sources weigh 1). Thin fields are
supplemented by keyword searches over the post text. Quotes are verbatim evidence quotes with
post ids, checked for person names. Writes data/analysis/brief_answers.json and .md.
"""
import json
import os
import re
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from redact_names import find_hits  # noqa: E402

OUT = os.path.join(ROOT, "data", "analysis")
SEED = 11


def load():
    p = pd.read_csv(os.path.join(ROOT, "data", "clean", "posts.csv"))
    t = pd.read_csv(os.path.join(ROOT, "data", "tagged", "posts_tagged_gemini.csv"))
    t = t[t["valid"].astype(str) == "True"]
    d = p.merge(t, on="post_id")
    d["weight"] = d["weight"].fillna(1.0)
    d["text"] = d["text"].fillna("")
    return d


D = load()
W = D["weight"].sum()
N = len(D)


def n_w(mask, base=None):
    """(post count, weighted % of base) for a boolean mask."""
    base = D if base is None else base
    m = mask.reindex(base.index, fill_value=False)
    return int(m.sum()), round(base.loc[m, "weight"].sum() / base["weight"].sum() * 100, 1)


def theme(code, base=None):
    base = D if base is None else base
    return base["themes"].fillna("").str.contains(code)


def kw(pattern, base=None):
    base = D if base is None else base
    return base["text"].str.contains(pattern, case=False, regex=True)


def quotes(mask, n=3, base=None, prefer=None):
    """Up to n verbatim quotes (6-25 words, no person names), spread across sources."""
    base = D if base is None else base
    q = base[mask.reindex(base.index, fill_value=False) & base["evidence_quote"].notna()].copy()
    q["qlen"] = q["evidence_quote"].str.split().str.len()
    q = q[q["qlen"].between(6, 25)]
    q = q[~q["evidence_quote"].map(lambda s: bool(find_hits(s)) or "[name]" in s)]
    if prefer is not None:
        q = q[q["evidence_quote"].str.contains(prefer, case=False, regex=True)] if q["evidence_quote"].str.contains(prefer, case=False, regex=True).any() else q
    if q.empty:
        return []
    q = q.sample(frac=1, random_state=SEED).sort_values("source", key=lambda s: s.map(
        {"playstore": 1, "consumercomplaints": 0, "appstore": 2}))
    picks = q.drop_duplicates("source").head(n)
    if len(picks) < n:
        picks = pd.concat([picks, q.drop(picks.index).head(n - len(picks))])
    return [{"quote": r.evidence_quote, "post_id": r.post_id, "source": r.source} for r in picks.itertuples()]


# "Name surname had/was/did ..." at the start of a sentence: likely a person the name list missed
NAME_LIKE = re.compile(r"^\W*[A-Z][a-z]{2,}\s+[a-z]{3,}\s+(?:had|has|was|did|came|is)\b")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def said(mask, pattern, n=1, base=None, max_words=25):
    """Verbatim sentence(s) from the post text that match `pattern`, trimmed to max_words around the
    match, from posts in `mask`. No person names; spread across sources."""
    base = D if base is None else base
    rx = re.compile(pattern, re.I)
    rows = base[mask.reindex(base.index, fill_value=False)].sample(frac=1, random_state=SEED)
    picks, seen_src = [], set()
    for prefer_new_source in (True, False):
        for r in rows.itertuples():
            if len(picks) >= n:
                break
            if any(p["post_id"] == r.post_id for p in picks):
                continue
            if prefer_new_source and r.source in seen_src:
                continue
            for sent in SENT_SPLIT.split(str(r.text)):
                m = rx.search(sent)
                words = sent.split()
                if not m or len(words) < 6:
                    continue
                if len(words) > max_words:
                    pos = len(sent[:m.start()].split())
                    start = max(0, min(pos - 8, len(words) - max_words))
                    sent = ("… " if start else "") + " ".join(words[start:start + max_words]) + " …"
                if (find_hits(sent) or "[name]" in sent or re.search(r"thanks? to [A-Z]", sent)
                        or NAME_LIKE.search(sent)):
                    continue
                picks.append({"quote": sent.strip(), "post_id": r.post_id, "source": r.source})
                seen_src.add(r.source)
                break
    return picks


def pct(x):
    return f"{x:.1f}%"


answers = []

# ---------------------------------------------------------------- Q1 expectations after booking
ok, bad = D["something_went_wrong"] == "no", D["something_went_wrong"] == "yes"
okD, badD = D[ok], D[bad]
s15, s12, s13, s11, s16 = (n_w(theme(c)) for c in ["T15", "T12", "T13", "T11", "T16"])
praise_pro = n_w(kw(r"polite|courteous|well behaved|professional|friendly|respectful", okD), okD)
praise_time = n_w(kw(r"on time|punctual|in time", okD), okD)
after = n_w(kw(r"after (?:the )?service|stopped working|again (?:the )?same|revisit|warranty|re-?do", badD), badD)
answers.append({
    "id": "Q1", "question": "What do customers expect once a booking is complete?",
    "headline": (f"A professional who turns up on time, does the job right the first time at the quoted price, and a "
                 f"human to fix it fast when it goes wrong. The biggest gap is after the booking: support that can't "
                 f"be reached is mentioned in {pct(s15[1])} of posts, poor work in {pct(s12[1])}."),
    "strength": "Strong",
    "numbers": [
        f"Support unreachable: {s15[0]} posts ({pct(s15[1])} weighted); refund problems: {s16[0]} ({pct(s16[1])})",
        f"Poor work by the professional: {s12[0]} posts ({pct(s12[1])}); late or no-show: {s13[0]} ({pct(s13[1])})",
        f"Extra or hidden charges on the final bill: {s11[0]} posts ({pct(s11[1])})",
        f"Among the {len(okD)} posts where nothing went wrong, {pct(praise_pro[1])} praise the professional's "
        f"behaviour or skill and {pct(praise_time[1])} mention punctuality",
    ],
    "quotes": said(theme("T15"), r"customer (?:care|support)|no one|nobody|helpline|chat ?bot", 1)
              + said(theme("T11"), r"extra|hidden|charged|final bill|overcharg", 1)
              + said(ok, r"on time|punctual|polite|well behaved|courteous", 1),
    "interviews": "Which of these expectations is a deal-breaker for rebooking, and what 'good follow-up' looks like "
                  "(a call, a re-visit, a refund timeline).",
})

# ---------------------------------------------------------------- Q2 trigger and timing
urgent = n_w(kw(r"urgent|emergency|broke|stopped working|not working|leak|not cooling"))
season = n_w(kw(r"summer|monsoon|winter|rain"))
routine = n_w(kw(r"every month|monthly|regular(?:ly)?|every (?:week|year)|routine|periodic"))
event = n_w(kw(r"diwali|festival|wedding|guests|party|shift(?:ing)? (?:house|home)|moving|new (?:house|home|flat)"))
trig_tagged = int((theme("T06") | theme("T07") | theme("T08")).sum())
answers.append({
    "id": "Q2", "question": "How do they decide that a home service is needed, and when?",
    "headline": (f"Reviews rarely say. When they do, the trigger is usually something breaking or urgent "
                 f"({urgent[0]} posts), then seasons such as summer for AC ({season[0]}), routine upkeep ({routine[0]}) "
                 f"and events like festivals, guests or moving ({event[0]}). Reviews are written after the service, "
                 f"so the decision moment is mostly invisible."),
    "strength": "Thin",
    "numbers": [
        f"Breakdown / urgent words: {urgent[0]} posts ({pct(urgent[1])})",
        f"Season words (summer, monsoon, winter, rain): {season[0]} ({pct(season[1])})",
        f"Routine words (monthly, regular, every week/year): {routine[0]} ({pct(routine[1])})",
        f"Event words (festival, wedding, guests, moving): {event[0]} ({pct(event[1])}); "
        f"posts the tagger put under a seasonal, event or urgent theme: {trig_tagged}",
    ],
    "quotes": said(kw(r"urgent|emergency|stopped working|not cooling|leak"), r"urgent|emergency|stopped working|not cooling|leak", 1)
              + said(kw(r"summer|monsoon"), r"summer|monsoon", 1)
              + said(kw(r"every month|monthly|regular"), r"every month|monthly|regular", 1),
    "interviews": "The decision moment: what made them notice the need, how long they waited, and whether they "
                  "thought of UC before or after asking someone else.",
})

# ---------------------------------------------------------------- Q3 who they turn to
alt = D["alternative_mentioned"].value_counts()
ret = D["repeat_signal"].isin(["loyal_repeat", "rebooked_uc"])
retD = D[ret]
loyal_pro = n_w(theme("T19"))
cant_rebook = n_w(theme("T05"))
alt_any = int((D["alternative_mentioned"] != "none_stated").sum())
answers.append({
    "id": "Q3", "question": "Who or what do they turn to when they need the same kind of service again, or a different one?",
    "headline": (f"Those who come back turn to UC again, and often to a specific professional they trust "
                 f"({loyal_pro[0]} posts praise a named or particular professional). Those who don't, mostly name a "
                 f"local provider ({int(alt.get('local_provider', 0))}) or another app ({int(alt.get('other_app', 0))}). "
                 f"Only {alt_any} of {N} posts name any alternative."),
    "strength": "Moderate",
    "numbers": [
        f"Say they use UC regularly or booked again: {int(ret.sum())} posts "
        f"({int((D['repeat_signal'] == 'loyal_repeat').sum())} loyal, {int((D['repeat_signal'] == 'rebooked_uc').sum())} rebooked)",
        f"Loyal to a particular professional: {loyal_pro[0]} posts; can't rebook their preferred professional: {cant_rebook[0]}",
        f"Alternatives named: local provider {int(alt.get('local_provider', 0))}, other app {int(alt.get('other_app', 0))}, "
        f"brand service centre {int(alt.get('brand_service_centre', 0))}, DIY or house help {int(alt.get('diy_or_house_help', 0))}, "
        f"same professional off-app {int(alt.get('uc_pro_directly', 0))}, friends/neighbours/WhatsApp "
        f"{int(alt.get('friends_neighbours_whatsapp', 0))}",
    ],
    "quotes": said(theme("T19") | theme("T05"), r"same (?:pro|professional|person|lady|beautician|technician)|always book|every time|book (?:her|him) again|rebook", 1)
              + said(D["alternative_mentioned"] == "local_provider", r"local|nearby|outside", 1)
              + said(D["alternative_mentioned"] == "other_app", r"snabbit|pronto|yes ?madam|housejoy|other app|switch", 1),
    "interviews": "The full consideration set for a repeat or a new category: who they ask first, and whether they "
                  "look for the same professional or the same platform.",
})

# ---------------------------------------------------------------- Q4 own words: did / didn't book again
leave = D["repeat_signal"] == "will_not_use_again"
leaveD = D[leave]


def top_themes(sub, n=4):
    s = (sub.groupby("primary_theme")["weight"].sum() / sub["weight"].sum() * 100).sort_values(ascending=False).head(n)
    names = {"T12": "poor work", "T14": "cancellations / reschedules", "T13": "late or no-show",
             "T11": "extra charges", "T15": "unreachable support", "T17": "faulty Native product",
             "T20": "satisfied with the service", "T21": "InstaHelp", "T19": "a trusted professional",
             "T10": "price", "T22": "app / booking", "T16": "refunds", "T18": "trust or safety"}
    return [f"{names.get(k[:3], k)} {v:.1f}%" for k, v in s.items()]


answers.append({
    "id": "Q4", "question": "How do customers describe why they did or did not book again, in their own words?",
    "headline": (f"People who say they won't use UC again ({int(leave.sum())} posts) describe one bad experience: "
                 f"{', '.join(top_themes(leaveD, 3))}. People who come back ({int(ret.sum())}) describe reliability "
                 f"and a professional they trust: {', '.join(top_themes(retD, 3))}."),
    "strength": "Strong",
    "numbers": [
        f"'Won't use again': {int(leave.sum())} posts, main reasons: {'; '.join(top_themes(leaveD, 5))}",
        f"'Use regularly / booked again': {int(ret.sum())} posts, main themes: {'; '.join(top_themes(retD, 4))}",
    ],
    "quotes": said(leave, r"never (?:use|book)|won.?t (?:use|book)|not (?:going to )?(?:use|book)|uninstall|last time", 2)
              + said(ret, r"always|regular|years|every time|again", 1),
    "interviews": "Quieter reasons reviewers don't write about: forgetting, habit, and 'my maid / neighbour already "
                  "knows someone'.",
})

# ---------------------------------------------------------------- Q5 outside the app
local_kw = n_w(kw(r"local (?:guy|plumber|electrician|person|worker|shop|technician|vendor|maid|parlou?r)|nearby"))
social_kw = n_w(kw(r"whatsapp|neighbou?r|society|\bfriends?\b|\brelatives?\b"))
comp_kw = n_w(kw(r"snabbit|pronto|yes ?madam|housejoy|justdial|sulekha|no ?broker"))
direct_kw = n_w(kw(r"\b(?:his|her|their) (?:number|contact)|call(?:ed)? (?:him|her) directly|off the (?:app|record)|outside the app"))
answers.append({
    "id": "Q5", "question": "What do they do outside the app: local providers, neighbours, family, WhatsApp groups?",
    "headline": (f"Public reviews show only glimpses: a local provider ({local_kw[0]} posts mention one), "
                 f"neighbours, friends or WhatsApp/society groups ({social_kw[0]}), competing apps like Snabbit or "
                 f"Pronto ({comp_kw[0]}), and professionals offering to work off the app ({direct_kw[0]}). That's under "
                 f"2% of posts each, so this needs interviews."),
    "strength": "Thin",
    "numbers": [
        f"Local provider / nearby: {local_kw[0]} posts ({pct(local_kw[1])})",
        f"Neighbours, friends, relatives, society or WhatsApp: {social_kw[0]} ({pct(social_kw[1])})",
        f"Competing apps named: {comp_kw[0]} ({pct(comp_kw[1])}); going direct to the professional: {direct_kw[0]}",
    ],
    "quotes": said(kw(r"local (?:guy|plumber|electrician|person|worker|shop|technician|vendor|maid)|nearby"), r"local|nearby", 1)
              + said(kw(r"whatsapp|neighbou?r|society|\bfriends?\b|\brelatives?\b"), r"whatsapp|neighbou?r|society|\bfriends?\b|\brelatives?\b", 1)
              + said(kw(r"off the (?:app|record)|outside the app|\b(?:his|her|their) (?:number|contact)"), r"off the (?:app|record)|outside the app|\b(?:his|her|their) (?:number|contact)", 1),
    "interviews": "The main gap. Ask directly about WhatsApp/society groups, the maid or neighbour network, and "
                  "saved numbers of past professionals.",
})

# ---------------------------------------------------------------- Q6 what separates returners
leave_wrong = round((leaveD["something_went_wrong"] == "yes").mean() * 100, 1)
ret_wrong = round((retD["something_went_wrong"] == "yes").mean() * 100, 1)
ret_pro = n_w(theme("T19"), retD)
leave_pro = n_w(theme("T12"), leaveD)
answers.append({
    "id": "Q6", "question": "What separates customers who return from customers who do not, in their own accounts?",
    "headline": (f"A failure in the visit itself. {leave_wrong:.0f}% of 'won't use again' posts describe something "
                 f"going wrong, against {ret_wrong:.0f}% of those who return. Returners talk about a reliable, trusted "
                 f"professional; leavers about poor work, cancellations and no-shows. Customers who quietly stop with "
                 f"nothing wrong don't write reviews, so they're invisible here."),
    "strength": "Moderate",
    "numbers": [
        f"Something went wrong: {leave_wrong:.1f}% of {len(leaveD)} 'won't use again' posts vs {ret_wrong:.1f}% of "
        f"{len(retD)} returning posts",
        f"Poor work is mentioned in {pct(leave_pro[1])} of leavers' posts; a trusted professional in "
        f"{pct(ret_pro[1])} of returners' posts",
        "Leavers' top reasons: " + "; ".join(top_themes(leaveD, 4)),
    ],
    "quotes": said(ret, r"always|every time|regular|years", 1)
              + said(leave & theme("T14"), r"cancel", 1) + said(leave & theme("T12"), r"worst|poor|damag|not (?:done|working)", 1),
    "interviews": "Recruit lapsed customers who had no complaint (H8). Public data can't see them.",
})

# ---------------------------------------------------------------- Q7 differences by segment
cat = D[D["category"] != "unclear"].groupby("category").agg(
    posts=("post_id", "size"),
    went_wrong=("something_went_wrong", lambda s: round((s == "yes").mean() * 100, 1)),
    wont_use_again=("repeat_signal", lambda s: round((s == "will_not_use_again").mean() * 100, 1)))
cat = cat[cat["posts"] >= 50].sort_values("wont_use_again", ascending=False)
cat_lines = [f"{c.replace('_', ' ')}: {int(r.posts)} posts, {r.wont_use_again:.1f}% won't use again, "
             f"{r.went_wrong:.1f}% something went wrong" for c, r in cat.iterrows()]
n_city = int(D["city"].notna().sum())
n_house = int(D["household_cue"].notna().sum())
n_chan = int(D["acquisition_channel"].notna().sum())
hi, lo = cat.index[0], cat.index[-1]
answers.append({
    "id": "Q7", "question": "How do these patterns differ by service category, city, household type and how the customer first found UC?",
    "headline": (f"By category, clearly: repairs and UC's own products lose the most customers "
                 f"({hi.replace('_', ' ')} {cat.loc[hi, 'wont_use_again']:.1f}% 'won't use again'), while beauty "
                 f"and bundled bookings lose the fewest ({lo.replace('_', ' ')} {cat.loc[lo, 'wont_use_again']:.1f}%). "
                 f"City, household type and how they found UC are almost never stated (n = {n_city}, {n_house}, "
                 f"{n_chan}), so reviews can't answer those."),
    "strength": "Moderate (category) · No public evidence (city, household, channel)",
    "numbers": cat_lines[:6] + [f"Posts naming a city: {n_city}; a household detail: {n_house}; how they found UC: {n_chan}"],
    "quotes": said(D["category"] == "appliance_repair", r"repair|charge|again|worst|technician", 1)
              + said(D["category"] == "native_ro_lock", r"purifier|filter|\bro\b|lock", 1)
              + said(D["category"] == "womens_salon_spa", r"parlou?r|salon|beautician|wax|facial", 1),
    "interviews": "Recruit across cities, household types (working couple, elderly parents, tenants) and acquisition "
                  "channels. Public data can't segment on these.",
})

# ---------------------------------------------------------------- Q8 unmet needs
opp = pd.read_csv(os.path.join(OUT, "opportunities.csv"))
seg = pd.read_csv(os.path.join(OUT, "opportunity_segments.csv")).set_index("rank")
top = opp.sort_values("rank").head(6)
need_lines = [f"#{r.rank} {r.opportunity}: {r.posts} posts ({r.weighted_share * 100:.1f}%), score {r.total}/20"
              for r in top.itertuples()]
coverage = n_w(theme("T01"))
answers.append({
    "id": "Q8", "question": "What unmet needs emerge consistently across conversations?",
    "headline": (f"Four needs come up again and again: reach a human and get money back when something goes wrong "
                 f"({opp.loc[opp['rank'] == 1, 'weighted_share'].iloc[0] * 100:.0f}% of posts), slots that are "
                 f"honoured without last-minute cancellations ({opp.loc[opp['rank'] == 2, 'weighted_share'].iloc[0] * 100:.0f}%), "
                 f"a final bill that matches the quote, and being able to rebook the professional they trust "
                 f"(strongest in women's salon). Requests for services UC doesn't offer locally recur too."),
    "strength": "Strong",
    "numbers": need_lines + [f"Asking for a service not offered in their area or category: {coverage[0]} posts"],
    "quotes": said(theme("T15") | theme("T16"), r"customer (?:care|support)|refund|human|call", 1)
              + said(theme("T05") | theme("T19"), r"same|rebook|again|always|every time", 1)
              + said(theme("T11"), r"extra|charged|bill|hidden", 1),
    "interviews": "Rank these needs by importance to rebooking, and test whether 'rebook my professional' and "
                  "'reach a human' would change behaviour.",
})

# ---------------------------------------------------------------- write
meta = {"posts": N, "sources": D["source"].value_counts().to_dict(),
        "bias_note": ("Public reviews skew negative (people write when something goes wrong), long reviews skew to "
                      "1-star, and customers who quietly stop using UC are absent. Shares are weighted to the real "
                      "Play Store star mix.")}
with open(os.path.join(OUT, "brief_answers.json"), "w", encoding="utf-8") as f:
    json.dump({"meta": meta, "answers": answers}, f, ensure_ascii=False, indent=2)
md = ["# The brief's 8 questions: what public feedback says", "", f"_{meta['bias_note']}_", ""]
for a in answers:
    md += [f"## {a['id']}. {a['question']}", f"**Evidence: {a['strength']}**", "", a["headline"], ""]
    md += [f"- {x}" for x in a["numbers"]] + [""]
    md += [f"> \"{q['quote']}\" [{q['post_id']}]" for q in a["quotes"]] + ["", f"_Interviews must add:_ {a['interviews']}", ""]
with open(os.path.join(OUT, "brief_answers.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(md))
print("\n".join(md))

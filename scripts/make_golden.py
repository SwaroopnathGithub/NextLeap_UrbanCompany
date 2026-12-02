"""Pick the 20-post golden set from data/clean/posts.csv (fixed seed, no LLM).

Strata: Play Store 6 x 1-star, 5 x 2-4 star, 5 x 5-star; 1 App Store; 3 complaints.
Prefers posts with 20+ words, >= 2 Hinglish posts, and a spread of categories
(category is a rough keyword guess used only for spreading the picks).
Writes golden/golden_set.csv with empty human_* columns for every codebook field.
"""
import os
import random
import re

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS = os.path.join(ROOT, "data", "clean", "posts.csv")
OUT = os.path.join(ROOT, "golden", "golden_set.csv")
SEED = 20261127
MIN_WORDS = 20

KEYWORDS = [  # order matters: more specific first
    ("native_ro_lock", r"\bro\b|purifier|native|smart ?lock|water filter"),
    ("instahelp", r"insta ?help|insta maid|house ?help|maid"),
    ("pest_control", r"pest|cockroach|termite|bed ?bug"),
    ("ac_service_repair", r"\bac\b|air ?condition|gas (?:refill|filling)"),
    ("massage", r"massage|spa\b"),
    ("mens_grooming", r"hair ?cut|shave|beard|men'?s (?:salon|grooming)"),
    ("womens_salon_spa", r"salon|wax|facial|thread|pedicure|manicure|beautician|makeup|bleach"),
    ("cleaning", r"clean|sofa|bathroom|kitchen"),
    ("painting_revamp", r"paint|polish|waterproof"),
    ("appliance_repair", r"washing machine|fridge|refrigerator|\btv\b|microwave|geyser|chimney|appliance"),
    ("plumbing_electrical_carpentry", r"plumb|electric|carpent|tap\b|leak|switch|fan\b|wiring|drill"),
]

FIELDS = ["category", "drivers", "themes", "primary_theme", "theme_other_description",
          "something_went_wrong", "repeat_signal", "alternative_mentioned", "city",
          "household_cue", "acquisition_channel", "evidence_quote"]


def guess(text):
    t = f" {str(text).lower()} "
    hits = [c for c, rx in KEYWORDS if re.search(rx, t)]
    if not hits:
        return "unclear"
    return hits[0] if len(hits) == 1 else hits[0]


def pick(pool, n, used_cats, rng, need_hinglish=0):
    """Greedy: prefer unseen categories, then Hinglish if still needed, random tie-break."""
    pool = pool.sample(frac=1, random_state=rng.randint(0, 10**6))
    chosen = []
    for _ in range(n):
        if pool.empty:
            break
        def score(r):
            s = 0
            if r["cat_guess"] not in used_cats:
                s += 2
            if r["cat_guess"] == "unclear":
                s -= 1
            if need_hinglish > 0 and r["is_hinglish"]:
                s += 3
            return s
        scores = pool.apply(score, axis=1)
        row = pool.loc[scores.idxmax()]
        chosen.append(row)
        used_cats[row["cat_guess"]] = used_cats.get(row["cat_guess"], 0) + 1
        if row["is_hinglish"]:
            need_hinglish -= 1
        pool = pool.drop(row.name)
    return pd.DataFrame(chosen), need_hinglish


def main():
    rng = random.Random(SEED)
    p = pd.read_csv(POSTS)
    p["cat_guess"] = (p["title"].fillna("") + " " + p["text"]).map(guess)
    long_ = p[p["word_count"] >= MIN_WORDS]
    used, need_h = {}, 2
    plan = [
        (long_[(long_.source == "playstore") & (long_.band == "1")], 6),
        (long_[(long_.source == "playstore") & (long_.band == "2-4")], 5),
        (long_[(long_.source == "playstore") & (long_.band == "5")], 5),
        (p[p.source == "appstore"], 1),
        (long_[long_.source == "consumercomplaints"], 3),
    ]
    parts = []
    for pool, n in plan:
        got, need_h = pick(pool, n, used, rng, need_h)
        parts.append(got)
    g = pd.concat(parts)
    assert len(g) == 20, len(g)
    assert g["is_hinglish"].sum() >= 2, "fewer than 2 Hinglish posts"

    out = g[["post_id", "source", "rating", "title", "text"]].copy()
    out["text"] = (g["title"].fillna("").str.strip() + " | " + g["text"]).where(
        g["title"].fillna("").str.strip() != "", g["text"])
    out = out.drop(columns="title")
    out.insert(3, "is_hinglish", g["is_hinglish"].values)
    for f in FIELDS:
        out[f"human_{f}"] = ""
    out.to_csv(OUT, index=False, encoding="utf-8")
    g[["post_id", "source", "rating", "word_count", "is_hinglish", "cat_guess"]].to_csv(
        os.path.join(ROOT, "golden", "golden_selection_notes.csv"), index=False)
    print(g[["post_id", "source", "rating", "word_count", "is_hinglish", "cat_guess"]].to_string(index=False))
    print("categories:", g["cat_guess"].value_counts().to_dict())


if __name__ == "__main__":
    main()

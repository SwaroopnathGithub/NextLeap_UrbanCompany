"""Redact the names found by detect_names_llm.py, after a manual review.

  --review  print every distinct name with its count and one context snippet (nothing changes)
  (none)    replace each approved name with [name], case-insensitive and whole-word, ONLY in the posts
            where it was found, across the clean, tagged and golden files. Rows, order and post_ids
            never change. Counts (no names) are appended to data/clean/redaction_log.txt.

EXCLUDE holds the reviewed false positives (brands, places, products, words, deities).
"""
import argparse
import json
import os
import re
from collections import Counter, defaultdict

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "raw", "name_hits.jsonl")

# reviewed false positives (lower-case); extend after each --review
EXCLUDE = set("""
urban company uc urbanclap urban clap native instahelp insta help snabbit pronto housejoy justdial yes madam
lg samsung whirlpool voltas daikin kent aquaguard livpure godrej haier ifb bosch amazon flipkart google
ria lucy dia shri jai hanuman krishna ganesh lakshmi god allah bhagwan
jogeshwari samudhra saloni yas arvind
""".split())
# Reviewed 10 Dec 2026 (364 names): ria/lucy/dia are UC support bots; jogeshwari a place; samudhra/jai venues;
# saloni/yas(madam) competitor apps; 'arvind' a typo for 'arrive'. 'ram', 'sony', 'durga' are kept as names
# because they are people in the posts where they were found (redaction is per post).
EXCLUDE_PHRASES = {"urban company", "urban clap", "insta help", "yes madam", "blue star"}

TARGETS = {  # file -> (id column, text columns)
    "data/clean/posts.csv": ("post_id", ["title", "text"]),
    "data/clean/playstore_full_clean.csv": ("post_id", ["title", "text"]),
    "data/tagged/posts_tagged_gemini.csv": ("post_id", ["evidence_quote", "theme_other_description", "household_cue"]),
    "data/tagged/posts_tagged.csv": ("post_id", ["evidence_quote", "theme_other_description", "household_cue"]),
    "golden/golden_set.csv": ("post_id", ["text"]),
    "golden/golden_set_v2.csv": ("post_id", ["post_text"]),
    "golden/labelling_sheet.csv": ("post_id", ["post_text"]),
    "golden/golden_engine_gemini.csv": ("post_id", ["evidence_quote", "theme_other_description", "household_cue"]),
    "golden/golden_engine_groq.csv": ("post_id", ["evidence_quote", "theme_other_description", "household_cue"]),
    "golden/golden_engine_gemini_p1.csv": ("post_id", ["evidence_quote", "theme_other_description", "household_cue"]),
}


def load_hits():
    hits = defaultdict(set)
    with open(CACHE, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                for n in r["names"]:
                    hits[r["post_id"]].add(n.strip())
    return hits


def approved(name):
    low = name.lower().strip(" .,'\"")
    if low in EXCLUDE_PHRASES or len(low) < 3:
        return False
    return not all(w in EXCLUDE for w in re.findall(r"[a-z]+", low))


def pattern(name):
    return re.compile(rf"(?<![\w\[]){re.escape(name.strip())}(?![\w\]])", re.I)


def redact_frame(df, idcol, cols, hits):
    """Replace approved names with [name] in df (in place) only for posts where they were found."""
    changed = 0
    for i, pid in zip(df.index, df[idcol]):
        names = sorted((n for n in hits.get(pid, ()) if approved(n)), key=len, reverse=True)
        if not names:
            continue
        for c in cols:
            if c not in df.columns or not isinstance(df.at[i, c], str):
                continue
            v = df.at[i, c]
            for n in names:
                v, k = pattern(n).subn("[name]", v)
                changed += k
            df.at[i, c] = v
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", action="store_true")
    args = ap.parse_args()
    hits = load_hits()
    if args.review:
        posts = pd.read_csv(os.path.join(ROOT, "data", "clean", "playstore_full_clean.csv"))
        extra = pd.read_csv(os.path.join(ROOT, "data", "clean", "posts.csv"))
        text = dict(zip(pd.concat([posts, extra]).post_id, pd.concat([posts, extra]).text.astype(str)))
        c, ctx = Counter(), {}
        for pid, names in hits.items():
            for n in names:
                key = n.lower()
                c[key] += 1
                if key not in ctx and pid in text:
                    m = pattern(n).search(text[pid])
                    if m:
                        ctx[key] = text[pid][max(0, m.start() - 35):m.end() + 25].replace("\n", " ")
        for n, k in c.most_common():
            flag = "" if approved(n) else "  [EXCLUDED]"
            print(f"{k:4} | {n}{flag} | ...{ctx.get(n, '')}...")
        print(f"\n{len(c)} distinct names in {len(hits)} posts; excluded {sum(1 for n in c if not approved(n))}")
        return
    total = Counter()
    for rel, (idcol, cols) in TARGETS.items():
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        n0, ids0 = len(df), df[idcol].tolist()
        changed = redact_frame(df, idcol, cols, hits)
        assert len(df) == n0 and df[idcol].tolist() == ids0
        df.to_csv(path, index=False, encoding="utf-8")
        total[rel] = changed
    with open(os.path.join(ROOT, "data", "clean", "redaction_log.txt"), "a", encoding="utf-8") as f:
        f.write("\nModel-assisted name pass (scripts/detect_names_llm.py + manual review), names -> [name]:\n")
        for rel, n in total.items():
            f.write(f"  {rel}: {n}\n")
    print(dict(total))


if __name__ == "__main__":
    main()

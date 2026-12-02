"""Collect 12 months of Google Play reviews for the Urban Company Android app (public data).

Outputs:
  data/raw/playstore_full.csv  full pull (newest first, back to CUTOFF or MAX_REVIEWS)
  data/raw/playstore.csv       stratified monthly sample: 50 x (1 / 2-4 / 5 star) per month,
                               8+ word reviews only, with a re-weighting column `weight`.
Re-running merges with the existing full CSV (dedupe on hashed review id).
Use --sample-only to rebuild the sample from the existing full CSV without fetching.
"""
import os
import sys
import time
from datetime import datetime

import pandas as pd
from google_play_scraper import Sort, app, reviews

from common import RAW, h, merge_save

PACKAGE = "com.urbanclap.urbanclap"
MAX_REVIEWS = 25000
CUTOFF = datetime(2025, 11, 27)
MONTHS = pd.period_range("2025-12", "2026-11", freq="M")
PER_BAND = 50
MIN_WORDS = 8
SEED = 42
FULL = os.path.join(RAW, "playstore_full.csv")
OUT = os.path.join(RAW, "playstore.csv")


def fetch():
    info = app(PACKAGE, lang="en", country="in")
    print(f"Package verified: {PACKAGE} -> {info['title']} ({info['developer']})")
    rows, token = [], None
    while len(rows) < MAX_REVIEWS:
        for attempt in range(4):
            try:
                batch, token = reviews(PACKAGE, lang="en", country="in", sort=Sort.NEWEST,
                                       count=200, continuation_token=token)
                break
            except Exception as e:  # network hiccup / throttling: back off and retry
                wait = 10 * (2 ** attempt)
                print(f"  error {type(e).__name__}: {e}; retry in {wait}s")
                time.sleep(wait)
        else:
            print("  giving up after retries; saving what we have")
            break
        if not batch:
            break
        stop = False
        for r in batch:
            if r["at"] < CUTOFF:
                stop = True
                break
            rows.append({
                "source": "playstore",
                "review_id_hash": h(r["reviewId"]),
                "date": r["at"].strftime("%Y-%m-%d %H:%M:%S"),
                "rating": r["score"],
                "text": (r["content"] or "").replace("\r", " ").strip(),
                "app_version": r.get("reviewCreatedVersion") or r.get("appVersion"),
                "thumbs_up": r.get("thumbsUpCount", 0),
            })
        if len(rows) % 2000 < 200:
            print(f"  fetched {len(rows)} (oldest {rows[-1]['date'][:10]})")
        if stop or token is None:
            break
        time.sleep(1.5)
    df = merge_save(pd.DataFrame(rows), FULL, "review_id_hash")
    print(f"Saved full pull: {len(df)} rows -> {FULL}")
    return df


def band(r):
    return "1" if r == 1 else ("5" if r == 5 else "2-4")


def sample(full):
    """Stratified sample: per month, PER_BAND reviews in each star band (1 / 2-4 / 5),
    only reviews with >= MIN_WORDS words. weight = true band share / sample band share
    (within the month, among 8+ word reviews) so analysis can re-weight to real mix."""
    full = full.copy()
    full["month"] = pd.to_datetime(full["date"]).dt.to_period("M")
    full["band"] = full["rating"].map(band)
    full = full[full["text"].fillna("").str.split().str.len() >= MIN_WORDS]
    parts = []
    for m in MONTHS:
        g = full[full["month"] == m]
        picks = [b.sample(min(PER_BAND, len(b)), random_state=SEED) for _, b in g.groupby("band")]
        s = pd.concat(picks)
        true_share = g["band"].value_counts(normalize=True)
        samp_share = s["band"].value_counts(normalize=True)
        s["weight"] = s["band"].map(lambda b: round(true_share[b] / samp_share[b], 4))
        parts.append(s)
    s = pd.concat(parts).drop(columns="month").sort_values("date", ascending=False)
    s.to_csv(OUT, index=False, encoding="utf-8")
    print(f"Saved sample: {len(s)} rows -> {OUT}")
    return s


def report(df, label):
    d = df.copy()
    d["month"] = pd.to_datetime(d["date"]).dt.to_period("M").astype(str)
    t = pd.crosstab(d["month"], d["rating"].map(band), margins=True, margins_name="total")
    print(f"\n{label}\n{t.to_string()}")


def main():
    if "--sample-only" in sys.argv and os.path.exists(FULL):
        full = pd.read_csv(FULL)
    else:
        full = fetch()
    s = sample(full)
    report(full, "FULL PULL (month x stars)")
    report(s, "SAMPLE (month x stars)")


if __name__ == "__main__":
    main()

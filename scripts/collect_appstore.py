"""Collect recent App Store (India) reviews via Apple's public customer-reviews RSS JSON."""
import json
import os
import re
import time

import pandas as pd
import requests

from common import RAW, UA, h, merge_save

APP_ID = 1032480595  # 'Urban Company: Home Services' by Urban Company Limited (iTunes search)
COUNTRY = "in"
OUT = os.path.join(RAW, "appstore.csv")
URL = "https://itunes.apple.com/{c}/rss/customerreviews/page={p}/id={id}/sortby=mostrecent/json"


def get(url, tries=4):
    for i in range(tries):
        r = requests.get(url, headers=UA, timeout=30)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 * (2 ** i))
            continue
        r.encoding = "utf-8"
        return r
    return r


def from_web_page():
    r = get(f"https://apps.apple.com/{COUNTRY}/app/id{APP_ID}?see-all=reviews")
    if r.status_code != 200:
        print(f"web page: HTTP {r.status_code}")
        return []
    dec, rows, seen = json.JSONDecoder(), [], set()
    for m in re.finditer(r'"review":\{"\$kind":"Review"', r.text):
        try:
            obj, _ = dec.raw_decode(r.text, m.start() + len('"review":'))
        except ValueError:
            continue
        if obj.get("id") in seen:
            continue
        seen.add(obj.get("id"))
        title, body = obj.get("title") or "", obj.get("contents") or ""
        rows.append({
            "source": "appstore",
            "review_id_hash": h(obj.get("id")),
            "date": str(obj.get("date", ""))[:19].replace("T", " "),
            "rating": obj.get("rating"),
            "text": (f"{title}. {body}" if title else body).replace("\r", " ").strip(),
            "app_version": None,
            "thumbs_up": None,
        })
    print(f"web page: {len(rows)} reviews")
    return rows


def main():
    rows = []
    for page in range(1, 11):
        r = get(URL.format(c=COUNTRY, p=page, id=APP_ID))
        if r.status_code != 200:
            print(f"page {page}: HTTP {r.status_code}, stopping")
            break
        entries = r.json().get("feed", {}).get("entry", [])
        if isinstance(entries, dict):
            entries = [entries]
        entries = [e for e in entries if "im:rating" in e]  # skip app-info entry
        if not entries:
            print(f"page {page}: no entries, stopping")
            break
        for e in entries:
            title = e.get("title", {}).get("label", "")
            body = e.get("content", {}).get("label", "")
            rows.append({
                "source": "appstore",
                "review_id_hash": h(e["id"]["label"]),
                "date": e.get("updated", {}).get("label", "")[:19].replace("T", " "),
                "rating": int(e["im:rating"]["label"]),
                "text": f"{title}. {body}".replace("\r", " ").strip() if title else body,
                "app_version": e.get("im:version", {}).get("label"),
                "thumbs_up": int(e.get("im:voteSum", {}).get("label", 0) or 0),
            })
        print(f"page {page}: +{len(entries)} (total {len(rows)})")
        time.sleep(2)

    if not rows:
        # As of Nov 2026 Apple's RSS feed returns an empty feed for every app.
        # Fallback: the public App Store web page embeds ~20 recent reviews as JSON
        # (no login; robots.txt allows /in/app/*). Reviewer names are discarded.
        print("RSS empty -> falling back to public apps.apple.com reviews page")
        rows = from_web_page()

    if not rows:
        print("No App Store rows collected.")
        return
    df = merge_save(pd.DataFrame(rows), OUT, "review_id_hash")
    print(f"Saved {len(df)} rows -> {OUT}")


if __name__ == "__main__":
    main()

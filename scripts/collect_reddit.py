"""Collect public Reddit posts/comments about UC and home services via public JSON search.

If Reddit blocks access (403 etc.), the error is logged to data/raw/reddit_errors.log
and the script exits without hammering the server.
"""
import os
import re
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

from common import RAW, UA, h, merge_save

SUBS = ["bangalore", "mumbai", "delhi", "pune", "hyderabad", "chennai",
        "gurgaon", "noida", "kolkata", "india"]
QUERIES = ["urban company", "urbanclap", "plumber", "electrician", "AC service",
           "deep cleaning", "pest control", "salon at home", "carpenter", "local guy"]
OUT = os.path.join(RAW, "reddit.csv")
ERRLOG = os.path.join(RAW, "reddit_errors.log")
MAX_COMMENTS = 20
TARGET_MAX = 600

RELEVANT = re.compile(
    r"urban ?company|urbanclap|urban clap|\bUC\b|plumb|electrician|\bAC (service|repair)|"
    r"deep clean|pest control|salon at home|carpenter|home service|cleaning service|"
    r"technician|painter|appliance repair|local guy", re.I)


class Blocked(Exception):
    pass


def log_error(msg):
    stamp = datetime.now().isoformat(timespec="seconds")
    with open(ERRLOG, "a", encoding="utf-8") as f:
        f.write(f"{stamp} {msg}\n")
    print("ERROR:", msg)


def get_json(url, params=None, tries=4):
    for i in range(tries):
        r = requests.get(url, headers=UA, params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(10 * (2 ** i))
            continue
        if r.status_code in (401, 403):
            raise Blocked(f"HTTP {r.status_code} from {r.url}")
        r.raise_for_status()
        return r.json()
    raise Blocked(f"HTTP 429 persisted for {url}")


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def main():
    rows, seen_posts = [], set()
    try:
        for sub in SUBS:
            for q in QUERIES:
                if len(rows) >= TARGET_MAX:
                    break
                data = get_json(f"https://www.reddit.com/r/{sub}/search.json",
                                {"q": q, "restrict_sr": 1, "t": "year", "sort": "relevance", "limit": 25})
                time.sleep(2)
                for child in data.get("data", {}).get("children", []):
                    p = child["data"]
                    text = f"{p.get('title', '')}\n{p.get('selftext', '')}".strip()
                    if p["id"] in seen_posts or not RELEVANT.search(text):
                        continue
                    seen_posts.add(p["id"])
                    rows.append({"source": "reddit", "subreddit": sub, "post_id_hash": h(p["id"]),
                                 "kind": "post", "date": iso(p["created_utc"]), "score": p.get("score"),
                                 "text": text, "url": "https://www.reddit.com" + p["permalink"]})
                    cdata = get_json(f"https://www.reddit.com{p['permalink']}.json", {"limit": 100, "depth": 1})
                    time.sleep(2)
                    kept = 0
                    for c in cdata[1]["data"]["children"] if len(cdata) > 1 else []:
                        if c.get("kind") != "t1" or kept >= MAX_COMMENTS:
                            continue
                        body = c["data"].get("body", "")
                        if not RELEVANT.search(body):
                            continue
                        kept += 1
                        rows.append({"source": "reddit", "subreddit": sub, "post_id_hash": h(c["data"]["id"]),
                                     "kind": "comment", "date": iso(c["data"]["created_utc"]),
                                     "score": c["data"].get("score"), "text": body,
                                     "url": "https://www.reddit.com" + c["data"].get("permalink", p["permalink"])})
                print(f"r/{sub} '{q}': total rows {len(rows)}")
    except Blocked as e:
        log_error(f"Reddit blocked access: {e}")
    except Exception as e:
        log_error(f"{type(e).__name__}: {e}")

    if rows:
        df = merge_save(pd.DataFrame(rows), OUT, "post_id_hash")
        print(f"Saved {len(df)} rows -> {OUT}")
    else:
        print("No Reddit rows collected.")
        sys.exit(1)


if __name__ == "__main__":
    main()

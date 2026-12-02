"""Collect public Urban Company complaints from consumercomplaints.in.

Only fetches URLs robots.txt allows: the company listing pages
(/urban-company-b115885, /urban-company-b115885/page/N) and individual complaint
pages (/...-cNNNNNN). No search, profile, ajax or statistics URLs.

Privacy: author name/profile are never stored. The 'custom fields' block
(addresses, phone, website) is dropped, the author's name is redacted from the
body, and emails / phone numbers / long digit strings are masked.
Re-running skips complaint ids already in the CSV.
"""
import html
import os
import re
import time
from datetime import datetime, timedelta

import pandas as pd
import requests

from common import RAW, UA, h, merge_save

BASE = "https://www.consumercomplaints.in"
COMPANY = "/urban-company-b115885"
MAX_ITEMS = 200
MAX_PAGES = 15
CUTOFF = datetime.now() - timedelta(days=730)
DELAY = 2.5
OUT = os.path.join(RAW, "complaints.csv")
DISALLOWED = re.compile(r"/profile-|/search|\?search=|/ajax\.php|/statistics/|/includes|/cache/")


def get(path, tries=4):
    if DISALLOWED.search(path):
        raise ValueError(f"refusing disallowed path {path}")
    for i in range(tries):
        time.sleep(DELAY)
        try:
            r = requests.get(BASE + path, headers=UA, timeout=30)
        except requests.exceptions.RequestException as e:  # network blip: back off, retry
            print(f"  network error on {path}: {type(e).__name__}; retry in {15 * (2 ** i)}s")
            time.sleep(15 * (2 ** i))
            if i == tries - 1:
                raise
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(15 * (2 ** i))
            continue
        r.encoding = "utf-8"
        return r
    return r


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t]+", " ", html.unescape(s)).strip()


def scrub(text, author):
    if author:
        for part in {author, *[p for p in author.split() if len(p) > 2]}:
            text = re.sub(re.escape(part), "[name]", text, flags=re.I)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    text = re.sub(r"(\+?91[\s-]?)?\b\d[\d\s-]{8,}\d\b", "[number]", text)
    return text


def parse_complaint(path, page):
    t = page.text
    m = re.search(r'itemprop="datePublished" content="([\d-]+)', t)
    date = m.group(1) if m else ""
    head = re.search(r'itemprop="headline" content="([^"]*)"', t)
    title = html.unescape(head.group(1)) if head else ""
    title = re.sub(r"^Urban Company\s*[—-]\s*", "", title).strip()
    a = re.search(r'itemprop="author".*?itemprop="name" content="([^"]*)"', t, re.S)
    author = html.unescape(a.group(1)) if a else ""
    b = re.search(r'<div itemprop="reviewBody">(.*?)<div itemprop="publisher"', t, re.S)
    body = b.group(1) if b else ""
    body = re.sub(r'<table class="custom-fields".*?</table>', "", body, flags=re.S)
    cid = re.search(r"-c(\d+)$", path).group(1)
    return {
        "source": "consumercomplaints",
        "id_hash": h(cid),
        "date": date,
        "title": scrub(title, author),
        "text": scrub(strip_tags(body), author),
        "url": BASE + path,
    }


def main():
    done = set(pd.read_csv(OUT)["url"]) if os.path.exists(OUT) else set()
    rows, too_old = [], False
    for n in range(1, MAX_PAGES + 1):
        lp = COMPANY if n == 1 else f"{COMPANY}/page/{n}"
        r = get(lp)
        if r.status_code != 200:
            print(f"listing {lp}: HTTP {r.status_code}, stopping")
            break
        links = list(dict.fromkeys(re.findall(r'class="complaint-box__title"><a href="(/[^"]+-c\d+)"', r.text)))
        if not links:
            print(f"listing {lp}: no complaints, stopping")
            break
        old_on_page = recent_on_page = 0
        for path in links:
            if len(rows) + len(done) >= MAX_ITEMS:
                break
            if BASE + path in done:
                continue
            p = get(path)
            if p.status_code != 200:
                print(f"  {path}: HTTP {p.status_code}")
                continue
            row = parse_complaint(path, p)
            if row["date"] and datetime.strptime(row["date"], "%Y-%m-%d") < CUTOFF:
                old_on_page += 1
                continue
            rows.append(row)
            recent_on_page += 1
        print(f"listing page {n}: total new {len(rows)} (skipped {old_on_page} older than 24 months)")
        if rows:  # checkpoint after every listing page so a crash loses at most one page
            merge_save(pd.DataFrame(rows), OUT, "id_hash")
        too_old = old_on_page > 0 and recent_on_page == 0
        if too_old or len(rows) + len(done) >= MAX_ITEMS:
            break

    if rows:
        df = merge_save(pd.DataFrame(rows), OUT, "id_hash")
        print(f"Saved {len(df)} rows -> {OUT} ({df.date.min()} to {df.date.max()})")
    else:
        print("No new complaints.")


if __name__ == "__main__":
    main()

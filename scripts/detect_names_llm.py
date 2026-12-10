"""Find person names the rule-based redaction missed, using Gemini Flash-Lite.

Candidate posts (any cue word such as professional/maid/thanks/Mr/she, or a capitalised word mid-sentence)
are sent in batches of 30; the model lists names of individual people exactly as written. Each name
must occur in its post (case-insensitive) or it is dropped. Results are cached per post in
data/raw/name_hits.jsonl (data/raw is never published; it contains the names), so runs resume.

Then: python scripts/apply_name_hits.py --review  (print every distinct name for a manual check)
      python scripts/apply_name_hits.py            (redact approved names in the posts they were found in)
"""
import json
import os
import re
import time

import pandas as pd
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "raw", "name_hits.jsonl")
MODEL = "gemini-3.5-flash-lite"
BATCH = 30

CUE = re.compile(r"(?i)\b(?:professional|pro|technician|tech|beautician|therapist|stylist|cleaner|maid|helper|plumber|"
                 r"electrician|carpenter|painter|staff|agent|guy|lady|boy|girl|didi|bhaiya|bhai|ji|sir|madam|mam|"
                 r"named?|thanks?|thank you|kudos|recommend|mr|mrs|ms|he|she|his|her|him)\b")
CAPMID = re.compile(r"(?<=[a-z,;:] )[A-Z][a-z]{2,}")

PROMPT = """You find personal names in Indian customer reviews of Urban Company (a home-services app).
For each post, list every name of an individual human (a first name, surname or nickname of a professional,
staff member, customer or family member), exactly as it is written in the post, in any case or spelling,
including Hindi/Hinglish names. Do NOT list: company, brand, app or product names (Urban Company, UC, Urbanclap,
Native, InstaHelp, Snabbit, Pronto, LG, Whirlpool...), places or cities, festivals, gods in exclamations,
job titles or generic words (sir, madam, didi, bhaiya, technician), or the placeholder [name].
Return ONLY JSON: {"results": [{"post_id": "...", "names": ["...", ...]}, ...]} with one entry per post
(empty list if none)."""


def candidates():
    posts = pd.read_csv(os.path.join(ROOT, "data", "clean", "posts.csv"))
    full = pd.read_csv(os.path.join(ROOT, "data", "clean", "playstore_full_clean.csv"))
    allp = pd.concat([posts[["post_id", "title", "text"]], full[["post_id", "title", "text"]]]).drop_duplicates("post_id")
    allp["full"] = (allp["title"].fillna("").astype(str).str.strip() + " | " + allp["text"].fillna("").astype(str)) \
        .str.lstrip(" |")
    return allp[allp["full"].map(lambda t: bool(CUE.search(t)) or bool(CAPMID.search(t)))]


def main():
    load_dotenv(os.path.join(ROOT, ".env"))
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    done = set()
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            done = {json.loads(line)["post_id"] for line in f if line.strip()}
    todo = candidates()
    todo = todo[~todo["post_id"].isin(done)]
    print(f"{len(done)} cached, {len(todo)} to check", flush=True)
    for i in range(0, len(todo), BATCH):
        b = todo.iloc[i:i + BATCH]
        items = [{"post_id": r.post_id, "text": r.full[:1200]} for r in b.itertuples()]
        out = None
        for attempt in range(8):
            try:
                resp = client.models.generate_content(
                    model=MODEL, contents=json.dumps(items, ensure_ascii=False),
                    config=types.GenerateContentConfig(system_instruction=PROMPT, temperature=0,
                                                       response_mime_type="application/json"))
                out = json.loads(resp.text)
                break
            except json.JSONDecodeError:
                continue
            except Exception as e:
                wait = min(15 * (2 ** attempt), 300)
                print(f"  error {str(e)[:90]} -> retry in {wait}s", flush=True)
                time.sleep(wait)
        if out is None:
            print(f"  batch {i // BATCH + 1} failed; will retry next run", flush=True)
            continue
        found = {r.get("post_id"): r.get("names") or [] for r in out.get("results", []) if isinstance(r, dict)}
        with open(CACHE, "a", encoding="utf-8") as f:
            for r in b.itertuples():
                names = [n for n in found.get(r.post_id, []) if isinstance(n, str) and n.strip()
                         and n.strip().lower() in r.full.lower() and n.strip() != "[name]"]
                f.write(json.dumps({"post_id": r.post_id, "names": names}, ensure_ascii=False) + "\n")
        print(f"batch {i // BATCH + 1}/{(len(todo) + BATCH - 1) // BATCH}", flush=True)
        time.sleep(2)


if __name__ == "__main__":
    main()

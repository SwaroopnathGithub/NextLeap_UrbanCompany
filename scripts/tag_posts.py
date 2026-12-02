"""Tag cleaned posts against codebook/codebook.yaml with an LLM (Groq by default; Gemini kept as cross-check).

Usage
  python scripts/tag_posts.py                 # tag data/clean/posts.csv -> data/tagged/posts_tagged.csv
  python scripts/tag_posts.py --golden        # tag only the golden set -> golden/golden_engine.csv
  python scripts/tag_posts.py --limit 50      # tag at most 50 new posts this run
  python scripts/tag_posts.py --dry-run       # print the prompt for the first batch, no API call

Reads GEMINI_API_KEY (and optional GEMINI_MODEL) from .env. Batches of 25,
temperature 0, JSON output. Every record is validated against the codebook;
a batch with invalid output is retried once, then saved with valid=False and the
errors listed. Resumable: post_ids already in the output file are skipped.
Each run appends model / codebook version / prompt version + hash to data/tagged/run_log.jsonl.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import yaml
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODEBOOK = os.path.join(ROOT, "codebook", "codebook.yaml")
POSTS = os.path.join(ROOT, "data", "clean", "posts.csv")
TAGGED = os.path.join(ROOT, "data", "tagged", "posts_tagged.csv")
GOLDEN_IN = os.path.join(ROOT, "golden", "golden_set.csv")
GOLDEN_OUT = os.path.join(ROOT, "golden", "golden_engine_gemini.csv")
RUN_LOG = os.path.join(ROOT, "data", "tagged", "run_log.jsonl")

GOLDEN_OUT_GROQ = os.path.join(ROOT, "golden", "golden_engine_groq.csv")
TAGGED_GEMINI = os.path.join(ROOT, "data", "tagged", "posts_tagged_gemini.csv")  # cross-check only

# Provider settings. Groq is the main tagger since 1 Dec 2026: every Gemini Flash
# model returned 503 "high demand" for full batches for 30+ minutes.
PROVIDERS = {
    "groq": {"model": "openai/gpt-oss-120b", "batch": 15, "prompt_version": "p2"},
    "gemini": {"model": "gemini-3.5-flash-lite", "batch": 15, "prompt_version": "p2"},
}
GROQ_TPM = 7500  # stay under the free tier's 8,000 tokens/minute
PAUSE = 4  # seconds between batches (free-tier friendly)
PROMPT_VERSION = "p2"  # set per provider in main()

LIST_FIELDS = ["drivers", "themes"]
ONE_FIELDS = ["category", "primary_theme", "something_went_wrong", "repeat_signal",
              "alternative_mentioned"]
TEXT_FIELDS = ["theme_other_description", "city", "household_cue", "acquisition_channel",
               "evidence_quote"]
ALL_FIELDS = ["category", "drivers", "themes", "primary_theme", "theme_other_description",
              "something_went_wrong", "repeat_signal", "alternative_mentioned", "city",
              "household_cue", "acquisition_channel", "evidence_quote"]


# ------------------------------------------------------------------ codebook
def load_codebook():
    with open(CODEBOOK, encoding="utf-8") as f:
        cb = yaml.safe_load(f)
    fl = cb["fields"]
    allowed = {
        "category": set(fl["category"]["values"]),
        "drivers": set(fl["drivers"]["values"]),
        "themes": set(fl["theme_values"]),
        "primary_theme": set(fl["theme_values"]),
        "something_went_wrong": set(str(k) for k in fl["something_went_wrong"]["values"]),
        "repeat_signal": set(fl["repeat_signal"]["values"]),
        "alternative_mentioned": set(fl["alternative_mentioned"]["values"]),
    }
    return cb, allowed


def system_prompt(cb):
    cb_text = yaml.safe_dump(cb, sort_keys=False, allow_unicode=True, width=120)
    return f"""You tag Indian customer feedback about Urban Company (UC), a home-services app,
using the codebook below. {cb['golden_rule'].strip()}

Return ONLY a JSON array, one object per input post, in the same order, each with exactly these keys:
post_id, {", ".join(ALL_FIELDS)}.
- drivers: array of driver codes (may be empty). themes: array of 1-3 theme codes.
- primary_theme must be one of themes.
- theme_other_description: <=5 words if T24_other used, else null.
- city / household_cue / acquisition_channel: string only if explicitly stated, else null.
- evidence_quote: <=25 words copied verbatim from the post text.
Use the codes exactly as written in the codebook keys.

CODEBOOK ({cb['version']}):
{cb_text}"""


def system_prompt_compact(cb):
    """p2: compact codebook (codes + one-line definitions, 3 short examples) to save tokens."""
    fl = cb["fields"]
    def block(title, d):
        lines = []
        for k, v in d.items():
            definition = v["definition"] if isinstance(v, dict) else v
            lines.append(f"{k}: {definition}")
        return f"{title}:\n" + "\n".join(lines)
    parts = [
        block("category (one)", fl["category"]["values"]),
        block("drivers (list, may be empty)", fl["drivers"]["values"]),
        block("themes (1-3) / primary_theme (one of themes)", fl["theme_values"]),
        block("something_went_wrong", {str(k): v for k, v in fl["something_went_wrong"]["values"].items()}),
        block("repeat_signal", fl["repeat_signal"]["values"]),
        block("alternative_mentioned", fl["alternative_mentioned"]["values"]),
    ]
    return f"""You tag Indian customer feedback about Urban Company (UC), a home-services app.
RULE: {cb['golden_rule'].strip()}
Star rating is context only; tag from the text. Ignore redaction markers like [name], [id].

Return ONLY a JSON object {{"posts": [...]}} with one object per input post, same order, keys:
post_id, {", ".join(ALL_FIELDS)}.
- Use codes exactly as listed. drivers and themes are arrays of codes.
- theme_other_description: <=5 words only if T24_other used, else null.
- city / household_cue / acquisition_channel: only if explicitly stated, else null.
- evidence_quote: up to 15 words copied EXACTLY from the post (verbatim substring).

Examples:
"Waited 3 hours, nobody showed up. Never booking again" -> category unclear, drivers [4a_booking_completes_qualifies], themes [T13_pro_late_or_no_show], something_went_wrong yes, repeat_signal will_not_use_again
"Now I call the same beautician directly" -> drivers [3d_bypass_to_same_pro], themes [T04_bypasses_uc_to_same_pro], alternative_mentioned uc_pro_directly
"Quoted 499 but charged 1800 for parts" -> drivers [3c_price_perception], themes [T11_extra_or_hidden_charges], something_went_wrong yes

CODEBOOK {cb['version']}:
""" + "\n\n".join(parts)


def user_prompt(batch):
    items = [{"post_id": r.post_id, "source": r.source,
              "rating": None if pd.isna(r.rating) else int(r.rating),
              "text": (f"{r.title} | " if isinstance(r.title, str) and r.title.strip() else "") + r.text}
             for r in batch.itertuples()]
    return "Tag these posts:\n" + json.dumps(items, ensure_ascii=False)


# ------------------------------------------------------------------ validation
def validate(rec, allowed, source_text):
    errs = []
    for f in ALL_FIELDS:
        if f not in rec:
            errs.append(f"missing {f}")
    if errs:
        return errs
    for f in ONE_FIELDS:
        if str(rec[f]) not in allowed[f]:
            errs.append(f"{f}={rec[f]!r} not in codebook")
    for f in LIST_FIELDS:
        if not isinstance(rec[f], list):
            errs.append(f"{f} not a list")
            continue
        bad = [v for v in rec[f] if v not in allowed[f]]
        if bad:
            errs.append(f"{f} has unknown {bad}")
    if isinstance(rec["themes"], list):
        if not 1 <= len(rec["themes"]) <= 3:
            errs.append("themes must have 1-3 items")
        if rec["primary_theme"] not in rec["themes"]:
            errs.append("primary_theme not in themes")
        if "T24_other" in rec["themes"] and not rec.get("theme_other_description"):
            errs.append("T24_other without description")
    q = rec.get("evidence_quote") or ""
    if len(q.split()) > 25:
        errs.append("evidence_quote > 25 words")
    if q and " ".join(q.lower().split()) not in " ".join(source_text.lower().split()):
        errs.append("evidence_quote not verbatim")
    return errs


# ------------------------------------------------------------------ model call
class BadOutput(Exception):
    """The model keeps returning output that can't be parsed for this batch."""


def call_model(client, model, sys_prompt, batch):
    from google.genai import types
    bad_json = 0
    for attempt in range(12):  # rides out Gemini "high demand" 503 spikes (up to ~45 min)
        if bad_json >= 2:  # deterministic at temperature 0: retrying the same batch won't help
            raise BadOutput("model returned unparseable JSON twice")
        try:
            resp = client.models.generate_content(
                model=model,
                contents=user_prompt(batch),
                config=types.GenerateContentConfig(
                    system_instruction=sys_prompt,
                    temperature=0,
                    response_mime_type="application/json",
                ),
            )
            return json.loads(resp.text)
        except json.JSONDecodeError as e:
            bad_json += 1
            print(f"  bad JSON ({e}); retrying")
        except Exception as e:  # rate limit / transient server errors
            msg = str(e)
            wait = min(20 * (2 ** attempt), 300)
            print(f"  API error: {msg[:160]} -> retry in {wait}s")
            time.sleep(wait)
    raise RuntimeError("model call failed after retries")


class GroqCaller:
    """Groq call with token pacing (rolling 60 s window) and rate-limit handling.
    On a daily-cap 429 it sleeps until the reset time Groq reports, then carries on."""

    def __init__(self, client, model):
        self.client, self.model, self.window = client, model, []
        self.tokens_used = 0

    def _pace(self, need):
        while True:
            now = time.time()
            self.window = [(t, n) for t, n in self.window if now - t < 60]
            if sum(n for _, n in self.window) + need <= GROQ_TPM or not self.window:
                return
            time.sleep(max(1, 60 - (now - self.window[0][0]) + 1))

    def __call__(self, sys_prompt, batch):
        import groq
        msg_user = user_prompt(batch)
        est = (len(sys_prompt) + len(msg_user)) // 3 + 120 * len(batch)
        for attempt in range(40):
            self._pace(est)
            try:
                resp = self.client.chat.completions.create(
                    model=self.model, temperature=0, reasoning_effort="low",
                    response_format={"type": "json_object"},
                    messages=[{"role": "system", "content": sys_prompt},
                              {"role": "user", "content": msg_user}])
                used = resp.usage.total_tokens
                self.window.append((time.time(), used))
                self.tokens_used += used
                est = used
                return json.loads(resp.choices[0].message.content)
            except json.JSONDecodeError as e:
                print(f"  bad JSON ({e}); retrying")
            except groq.RateLimitError as e:
                retry = e.response.headers.get("retry-after") if getattr(e, "response", None) is not None else None
                wait = float(retry) + 2 if retry else 60
                daily = "per day" in str(e).lower() or "tpd" in str(e).lower() or "rpd" in str(e).lower()
                print(f"  rate limit ({'DAILY cap' if daily else 'per-minute'}); sleeping {int(wait)}s "
                      f"(until ~{datetime.now().fromtimestamp(time.time() + wait).strftime('%H:%M')})", flush=True)
                time.sleep(wait)
            except groq.APIStatusError as e:
                if e.status_code == 413:  # request too large for the TPM window
                    raise
                wait = min(20 * (2 ** attempt), 300)
                print(f"  API error {e.status_code}: {str(e)[:120]} -> retry in {wait}s")
                time.sleep(wait)
            except Exception as e:
                wait = min(20 * (2 ** attempt), 300)
                print(f"  error {type(e).__name__}: {str(e)[:120]} -> retry in {wait}s")
                time.sleep(wait)
        raise RuntimeError("Groq call failed after retries")


def trim_quote(rec):
    """Logged correction: a quote over 25 words is cut to its first 25 words.
    A prefix of a verbatim quote is still verbatim, so nothing is invented."""
    q = rec.get("evidence_quote")
    if isinstance(q, str) and len(q.split()) > 25:
        rec = dict(rec, evidence_quote=" ".join(q.split()[:25]), quote_trimmed=True)
    return rec


def tag_batch(caller, sys_prompt, batch, allowed):
    texts = {r.post_id: ((f"{r.title} | " if isinstance(r.title, str) and r.title.strip() else "") + r.text)
             for r in batch.itertuples()}
    out = None
    for attempt in range(2):
        recs = caller(sys_prompt, batch)
        if isinstance(recs, dict):
            recs = recs.get("posts") or recs.get("results") or [recs]
        by_id = {r.get("post_id"): r for r in recs if isinstance(r, dict)}
        out, n_bad = [], 0
        for pid in batch["post_id"]:
            rec = by_id.get(pid)
            if rec is not None:
                rec = trim_quote(rec)
            errs = ["no record returned"] if rec is None else validate(rec, allowed, texts[pid])
            n_bad += bool(errs)
            out.append((pid, rec or {}, errs))
        if n_bad == 0:
            break
        print(f"  {n_bad} invalid record(s){' - retrying batch' if attempt == 0 else ''}")
    return out


def to_row(pid, rec, errs, model, cb_version):
    row = {"post_id": pid}
    for f in ALL_FIELDS:
        v = rec.get(f)
        row[f] = "; ".join(v) if isinstance(v, list) else v
    row.update({"valid": not errs, "validation_errors": " | ".join(errs),
                "quote_trimmed": bool(rec.get("quote_trimmed", False)), "model": model,
                "codebook_version": cb_version, "prompt_version": PROMPT_VERSION,
                "tagged_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return row


# ------------------------------------------------------------------ main
def main():
    global PROMPT_VERSION
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=list(PROVIDERS), default="groq")
    ap.add_argument("--golden", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reverse", action="store_true", help="tag oldest posts first")
    ap.add_argument("--all-posts", action="store_true",
                    help="tag every post with this provider, even ones the other provider tagged")
    ap.add_argument("--legacy-prompt", action="store_true", help="use the long p1 prompt")
    ap.add_argument("--retry-invalid", action="store_true",
                    help="drop rows that failed validation from the output and tag them again")
    args = ap.parse_args()

    prov = PROVIDERS[args.provider]
    PROMPT_VERSION = prov["prompt_version"]
    batch_size = prov["batch"]
    cb, allowed = load_codebook()
    sys_prompt = system_prompt(cb) if args.legacy_prompt else system_prompt_compact(cb)
    if args.legacy_prompt:
        PROMPT_VERSION = "p1"
    posts = pd.read_csv(POSTS)
    if args.golden:
        ids = pd.read_csv(GOLDEN_IN)["post_id"]
        posts = posts[posts["post_id"].isin(ids)]
        out_path = GOLDEN_OUT_GROQ if args.provider == "groq" else GOLDEN_OUT
    else:
        out_path = TAGGED if args.provider == "groq" else TAGGED_GEMINI
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    if args.retry_invalid and os.path.exists(out_path):
        prev = pd.read_csv(out_path)
        if "quote_trimmed" not in prev.columns:
            prev["quote_trimmed"] = False
        keep = prev[prev["valid"] == True]  # noqa: E712
        print(f"retry-invalid: dropping {len(prev) - len(keep)} invalid rows")
        keep.to_csv(out_path, index=False, encoding="utf-8")
    done = set(pd.read_csv(out_path)["post_id"]) if os.path.exists(out_path) else set()
    if not args.golden and not args.all_posts:  # skip posts another provider already tagged validly
        for other in (TAGGED, TAGGED_GEMINI):
            if other != out_path and os.path.exists(other):
                o = pd.read_csv(other)
                done |= set(o.loc[o["valid"].astype(str) == "True", "post_id"])
    todo = posts[~posts["post_id"].isin(done)]
    if args.reverse:
        todo = todo.iloc[::-1]
    if args.limit:
        todo = todo.head(args.limit)
    print(f"[{args.provider}] {len(done)} already tagged, {len(todo)} to tag -> {out_path}", flush=True)

    if args.dry_run:
        print(sys_prompt, "\n...\n", user_prompt(todo.head(batch_size))[:1500])
        print(f"system prompt ~{len(sys_prompt) // 4} tokens")
        return
    if todo.empty:
        return

    load_dotenv(os.path.join(ROOT, ".env"))
    if args.provider == "groq":
        key = os.getenv("GROQ_API_KEY")
        if not key:
            sys.exit("GROQ_API_KEY missing in .env")
        model = os.getenv("GROQ_TAG_MODEL", prov["model"])
        from groq import Groq
        caller = GroqCaller(Groq(api_key=key, max_retries=0), model)
    else:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            sys.exit("GEMINI_API_KEY missing in .env")
        model = os.getenv("GEMINI_MODEL", prov["model"])
        from google import genai
        client = genai.Client(api_key=key)
        caller = lambda sp, b: call_model(client, model, sp, b)  # noqa: E731

    os.makedirs(os.path.dirname(RUN_LOG), exist_ok=True)
    with open(RUN_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "mode": "golden" if args.golden else "all", "provider": args.provider, "model": model,
            "codebook_version": cb["version"], "prompt_version": PROMPT_VERSION,
            "prompt_sha256": hashlib.sha256(sys_prompt.encode()).hexdigest()[:16],
            "n_to_tag": len(todo), "batch_size": batch_size, "temperature": 0,
        }) + "\n")

    t0, n_done = time.time(), 0
    for i in range(0, len(todo), batch_size):
        batch = todo.iloc[i:i + batch_size]
        try:
            results = tag_batch(caller, sys_prompt, batch, allowed)
        except BadOutput:
            # split the batch: tag each post on its own; a post that still fails is saved invalid
            print("  batch output unparseable -> tagging its posts one by one", flush=True)
            results = []
            for j in range(len(batch)):
                one = batch.iloc[j:j + 1]
                try:
                    results += tag_batch(caller, sys_prompt, one, allowed)
                except BadOutput:
                    results.append((one["post_id"].iloc[0], {}, ["model returned unparseable JSON"]))
        rows = pd.DataFrame([to_row(p, r, e, model, cb["version"]) for p, r, e in results])
        if os.path.exists(out_path):  # append in the file's own column order
            header = pd.read_csv(out_path, nrows=0).columns.tolist()
            rows = rows.reindex(columns=header + [c for c in rows.columns if c not in header])
        rows.to_csv(out_path, mode="a", index=False, header=not os.path.exists(out_path),
                    encoding="utf-8")  # append per batch = resumable
        n_done += len(rows)
        rate = n_done / max(1e-9, (time.time() - t0) / 60)
        left = (len(todo) - n_done) / rate if rate else 0
        tok = getattr(caller, "tokens_used", 0)
        print(f"batch {i // batch_size + 1}: {len(rows)} saved, {int((~rows['valid'].astype(bool)).sum())} invalid | "
              f"{n_done}/{len(todo)} done, {rate:.1f} posts/min, ~{left:.0f} min left, tokens so far {tok}",
              flush=True)
        time.sleep(PAUSE)


if __name__ == "__main__":
    main()

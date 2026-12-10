"""Clean, de-identify and combine raw sources into data/clean/.

Outputs
  data/clean/posts.csv                 Play Store weighted sample + App Store + complaints
  data/clean/playstore_full_clean.csv  full Play Store pull, same cleaning (for counts only)
  data/clean/redaction_log.txt         redaction counts by type (no redacted content)

Pipeline per row: privacy redaction (on raw text, line breaks intact) -> emoji
removal (kept in `emojis` column) -> whitespace normalisation -> word count ->
drop < MIN_WORDS -> language filter (drop non-Latin script, flag Hinglish) ->
exact + near-duplicate removal.
No network calls, no LLM calls.
"""
import os
import re
from collections import Counter

import pandas as pd

from apply_name_hits import CACHE as NAME_HITS, load_hits, redact_frame
from redact_names import redact_names

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
CLEAN = os.path.join(ROOT, "data", "clean")
MIN_WORDS = 8

COLS = ["post_id", "source", "date", "rating", "band", "weight", "title", "text",
        "url", "word_count", "is_hinglish", "emojis"]

# ---------------------------------------------------------------- privacy
# Capitalised words that are NOT person names in this corpus (greetings/sign-offs/brands).
NOT_NAMES = {
    "urban", "company", "clap", "urbanclap", "uc", "team", "support", "customer", "care",
    "sir", "madam", "mam", "maam", "ma'am", "all", "concerned", "management", "service",
    "services", "the", "a", "and", "regards", "thanks", "thank", "you", "best", "warm",
    "kind", "sincerely", "yours", "faithfully", "truly", "hi", "hello", "dear", "hey",
    "good", "morning", "evening", "afternoon", "india", "native", "ro", "app", "google",
    "play", "store", "please", "kindly", "officer", "manager", "executive", "head",
    "business", "grievance", "nodal", "ceo", "founder", "help", "desk", "partner",
    "professional", "technician", "my", "i", "we", "it", "this", "is", "am", "user",
    "keep", "nice", "bye", "mr", "mrs", "ms", "insta", "playstore", "uber", "co", "wishes",
    "bangalore", "bengaluru", "mumbai", "delhi", "pune", "hyderabad", "chennai", "central",
    "gurgaon", "gurugram", "noida", "kolkata", "again", "so", "very", "much", "for", "your",
    "disgusting", "cheating", "happy", "worst", "bad", "great", "fraud", "useless", "pathetic",
}

ADDRESS_KW = r"(?:flat|floor|tower|block|sector|plot|house|h\.?\s?no|road|rd\.?|street|st\.|lane|nagar|colony|apartment|apartments|apt|society|layout|phase|main|cross|marg|vihar|enclave|towers|residency|heights|near|opp\.?|opposite)"

PATTERNS = [
    # (type, regex, replacement)
    ("address_field", re.compile(r"^\s*Address\s*:.*$", re.I | re.M), "[address]"),
    ("email", re.compile(r"(?:\[protected\]|[\w.+-]+)@[\w-]+(?:\.[\w-]+)+", re.I), "[email]"),
    ("id_after_keyword", re.compile(
        r"\b((?:order|booking|transaction|txn|utr|upi|ref(?:erence)?|request|ticket|complaint|invoice|login|customer|account)"
        r"\s*(?:id|no\.?|number|#|ref)?\s*(?:is|was|:|-|#|=)?\s*)"
        r"(?=[A-Z0-9-]*\d)([A-Z0-9][A-Z0-9-]{5,})\b", re.I), r"\1[id]"),
    # opaque ids: 10+ alphanumerics with either 5+ digits, or upper+lower+digit mixed
    ("id_alnum", re.compile(
        r"\b(?:(?=[A-Za-z0-9]*[A-Za-z])(?=(?:[A-Za-z]*\d){5})"
        r"|(?=[A-Za-z0-9]*[A-Z])(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*\d))[A-Za-z0-9]{10,}\b"), "[id]"),
    ("phone", re.compile(r"(?<!\w)(?:\+?91[\s-]?)?[6-9]\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\w)"), "[phone]"),
    ("long_number", re.compile(r"(?<![\w.])\d{9,}(?![\w.])"), "[number]"),
    ("address_line", re.compile(
        rf"[^\n.]*\b\d+[\w/-]*,?\s[^\n.]*\b{ADDRESS_KW}\b[^\n.]*\b\d{{6}}\b[^\n.]*", re.I), "[address]"),
    ("pincode", re.compile(r"(?<![\w.])\d{3}\s?\d{3}(?![\w.])(?=[^\n]{0,40}$|\s*,|\s*\))", re.M), "[pincode]"),
    # any other stand-alone 6-digit Indian PIN (first digit 1-9) not written as money
    ("pincode", re.compile(r"(?<![\w.,₹$])(?<!Rs )(?<!Rs\. )(?<!INR )[1-9]\d{5}(?![\w.,])(?!\s*(?:rs|rupees|inr|/-))", re.I),
     "[pincode]"),
    ("protected_token", re.compile(r"\[protected\]", re.I), "[redacted]"),
]

NAME = r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})"
NAME_PATTERNS = [
    ("name_greeting", re.compile(rf"\b((?:Dear|Hi|Hello|Hey)\s+(?:Mr\.?|Mrs\.?|Ms\.?)?\s*){NAME}")),
    ("name_signoff", re.compile(
        rf"\b((?:Regards|Thanks|Thank you|Sincerely|Best regards|Best wishes|Warm regards|Kind regards|"
        rf"(?i:yours) (?:truly|sincerely|faithfully))[,.!]?\s*\n?\s*){NAME}")),
    ("name_self_intro", re.compile(rf"\b((?i:my name is|I am|I'm|this is|I)\s*\(\s*){NAME}(?=\s*\))")),
    ("name_self_intro", re.compile(rf"\b((?i:my name is|this is)\s+){NAME}")),
    ("name_honorific", re.compile(rf"\b((?:Mr|Mrs|Ms|Miss|Shri|Smt|Sri)\.?\s*){NAME}")),
    ("name_email_header", re.compile(rf"(?m)^(\s*(?:From|To|Cc|Sender)\s*:\s*){NAME}")),
]
SIGNATURE_LINE = re.compile(r"^\s*(?:-\s*)?([A-Z][a-zA-Z]+(?:\s+[A-Z]\.?)?(?:\s+[A-Z][a-zA-Z]+){0,2})\s*,?\s*$", re.M)


def is_name(s):
    words = [w.strip(".").lower() for w in s.split()]
    return bool(words) and not any(w in NOT_NAMES for w in words)


def redact(text, log):
    if not isinstance(text, str):
        return ""
    for kind, rx, rep in PATTERNS:
        text, n = rx.subn(rep, text)
        log[kind] += n

    for kind, rx in NAME_PATTERNS:
        def sub(m, kind=kind):
            if is_name(m.group(2)):
                log[kind] += 1
                return m.group(1) + "[name]"
            return m.group(0)
        text = rx.sub(sub, text)

    # stand-alone signature lines (1-3 capitalised words on their own line),
    # only in multi-line texts and only in the last few lines
    lines = text.split("\n")
    if len(lines) > 2:
        for i in range(max(0, len(lines) - 6), len(lines)):
            m = SIGNATURE_LINE.match(lines[i])
            if m and is_name(m.group(1)) and len(m.group(1).split()) >= 2:
                lines[i] = "[name]"
                log["name_signature_line"] += 1
        text = "\n".join(lines)
    return text


# ---------------------------------------------------------------- text hygiene
EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U00002B00-\U00002BFF"
    "\U0000FE0F\U0000200D\U000020E3\U00002190-\U000021FF\U00002300-\U000023FF]+")
NON_LATIN = re.compile(r"[ऀ-෿؀-ۿ]")  # Indic + Arabic scripts
HINGLISH = {
    "hai", "hain", "nahi", "nahin", "nhi", "kya", "bhai", "bahut", "bohot", "accha", "acha",
    "achha", "mein", "mai", "aur", "ka", "ki", "ke", "ko", "se", "tha", "thi", "kar", "karo",
    "kiya", "diya", "liya", "wala", "wale", "raha", "rahe", "rha", "gaya", "gya", "paisa",
    "paise", "bekar", "bakwas", "ekdum", "sab", "koi", "kuch", "bhi", "jaise", "lekin", "par",
    "yeh", "ye", "woh", "wo", "hum", "aap", "mujhe", "humko", "ho", "hota", "hoti", "kab",
    "kyun", "kyu", "abhi", "phir", "fir", "toh", "to", "na", "ji",
}
HINGLISH_STRONG = HINGLISH - {"to", "par", "na", "ho", "se", "ko", "ka", "ki", "ke", "ye", "mai", "sab"}


def tidy(text):
    emojis = "".join(EMOJI.findall(text))
    text = EMOJI.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text, emojis


def hinglish(text):
    toks = re.findall(r"[a-z]+", text.lower())
    strong = sum(t in HINGLISH_STRONG for t in toks)
    weak = sum(t in HINGLISH for t in toks)
    return strong >= 2 or (strong >= 1 and weak >= 4)


def norm_key(text):
    t = re.sub(r"\[[a-z_]+\]", " ", text.lower())
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


# ---------------------------------------------------------------- pipeline
def clean(df, log, stats, label):
    stats[label] = {"before": len(df)}
    df = df.copy()
    df["title"] = df["title"].fillna("").map(lambda t: redact(t, log))
    df["text"] = df["text"].fillna("").map(lambda t: redact(t, log))
    tidied = df["text"].map(tidy)
    df["text"] = tidied.str[0]
    df["emojis"] = tidied.str[1]
    df["title"] = df["title"].map(lambda t: tidy(t)[0])
    df["word_count"] = df["text"].str.split().str.len().fillna(0).astype(int)

    short = df["word_count"] < MIN_WORDS
    stats[label]["dropped_short"] = int(short.sum())
    df = df[~short]

    nonlatin = df["text"].map(lambda t: len(NON_LATIN.findall(t)) > 0.2 * max(1, len(t)))
    stats[label]["dropped_non_english"] = int(nonlatin.sum())
    df = df[~nonlatin]
    df["is_hinglish"] = df["text"].map(hinglish)

    # exact / near-duplicates: identical normalised text, or same first 15 normalised words
    df["_k"] = df["text"].map(norm_key)
    df["_p"] = df["_k"].map(lambda k: " ".join(k.split()[:15]) if len(k.split()) >= 15 else k)
    n0 = len(df)
    df = df.drop_duplicates("_k").drop_duplicates("_p")
    stats[label]["dropped_duplicates"] = n0 - len(df)
    stats[label]["after"] = len(df)
    # person names (name list + cue words, scripts/redact_names.py) are removed AFTER the row
    # filters, so redaction can never change which posts are kept (tags are keyed by post_id)
    for c in ["title", "text"]:
        df[c] = df[c].map(lambda t: redact_names(t, log))
    # plus the reviewed names found by the model-assisted pass (data/raw/name_hits.jsonl, never published)
    if os.path.exists(NAME_HITS):
        df = df.reset_index(drop=True)
        log["person_name_model_pass"] += redact_frame(df, "post_id", ["title", "text"], load_hits())
    return df.drop(columns=["_k", "_p"])


def reweight(sample, full):
    """weight = band share in the cleaned full pull (that month) / band share in the
    cleaned sample (that month). Recomputed after cleaning drops."""
    sample = sample.copy()
    sm = pd.to_datetime(sample["date"]).dt.to_period("M")
    fm = pd.to_datetime(full["date"]).dt.to_period("M")
    true = full.groupby(fm)["band"].value_counts(normalize=True)
    samp = sample.groupby(sm)["band"].value_counts(normalize=True)
    sample["weight"] = [round(true[(m, b)] / samp[(m, b)], 4) for m, b in zip(sm, sample["band"])]
    return sample


def load_play(path):
    d = pd.read_csv(path)
    out = pd.DataFrame({
        "post_id": "ps_" + d["review_id_hash"].astype(str),
        "source": "playstore", "date": d["date"], "rating": d["rating"],
        "band": d["band"] if "band" in d else d["rating"].map(lambda r: "1" if r == 1 else "5" if r == 5 else "2-4"),
        "weight": d["weight"] if "weight" in d else 1.0,
        "title": "", "text": d["text"], "url": "",
    })
    return out


def load_app():
    d = pd.read_csv(os.path.join(RAW, "appstore.csv"))
    return pd.DataFrame({
        "post_id": "as_" + d["review_id_hash"].astype(str), "source": "appstore",
        "date": d["date"], "rating": d["rating"],
        "band": d["rating"].map(lambda r: "1" if r == 1 else "5" if r == 5 else "2-4"),
        "weight": 1.0, "title": "", "text": d["text"], "url": "",
    })


def load_complaints():
    d = pd.read_csv(os.path.join(RAW, "complaints.csv"))
    return pd.DataFrame({
        "post_id": "cc_" + d["id_hash"].astype(str), "source": "consumercomplaints",
        "date": d["date"], "rating": pd.NA, "band": "", "weight": 1.0,
        "title": d["title"], "text": d["text"], "url": d["url"],
    })


def main():
    os.makedirs(CLEAN, exist_ok=True)
    log, stats = Counter(), {}

    parts = [
        clean(load_play(os.path.join(RAW, "playstore.csv")), log, stats, "playstore_sample"),
        clean(load_app(), log, stats, "appstore"),
        clean(load_complaints(), log, stats, "consumercomplaints"),
    ]
    # full pull first: it is the reference population for the sample weights
    full_log = Counter()
    full = clean(load_play(os.path.join(RAW, "playstore_full.csv")), full_log, stats, "playstore_full")
    parts[0] = reweight(parts[0], full)

    posts = pd.concat(parts, ignore_index=True)
    # cross-source duplicates (e.g. same text posted to both stores)
    k = posts["text"].map(norm_key)
    stats["cross_source_duplicates"] = int(k.duplicated().sum())
    posts = posts[~k.duplicated()]
    posts = posts[COLS].sort_values("date", ascending=False)
    posts.to_csv(os.path.join(CLEAN, "posts.csv"), index=False, encoding="utf-8")
    main_log = Counter(log)

    full[COLS].sort_values("date", ascending=False).to_csv(
        os.path.join(CLEAN, "playstore_full_clean.csv"), index=False, encoding="utf-8")

    with open(os.path.join(CLEAN, "redaction_log.txt"), "w", encoding="utf-8") as f:
        f.write("Redaction counts (no redacted content is stored)\n\n")
        f.write("posts.csv (Play sample + App Store + complaints):\n")
        for kind, n in sorted(main_log.items()):
            f.write(f"  {kind}: {n}\n")
        f.write(f"  TOTAL: {sum(main_log.values())}\n\n")
        f.write("playstore_full_clean.csv:\n")
        for kind, n in sorted(full_log.items()):
            f.write(f"  {kind}: {n}\n")
        f.write(f"  TOTAL: {sum(full_log.values())}\n\n")
        f.write("Row counts:\n")
        for label, s in stats.items():
            f.write(f"  {label}: {s}\n")

    for label, s in stats.items():
        print(label, s)
    print("redactions posts.csv:", dict(main_log))
    print("redactions full:", dict(full_log))
    print("posts.csv rows:", len(posts), "| hinglish flagged:", int(posts["is_hinglish"].sum()))


if __name__ == "__main__":
    main()

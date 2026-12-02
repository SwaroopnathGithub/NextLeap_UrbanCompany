"""Evaluate "Ask the data": 12 questions with answers known from data/analysis.

Runs the OLD approach (keyword top-25 posts, no stats) and the NEW qa_engine pipeline,
and scores each answer:
  - facts:     expected facts (regex) that must appear in the answer
  - grounded:  every number in the answer must appear in what the model was given
               (old approach: the 25 posts; new: stats + tables + quotes)
  correct = all facts and no ungrounded numbers; partly = some facts or 1 ungrounded
  number; wrong = otherwise. Writes data/analysis/ask_eval.md (answers included for review).
Usage: python scripts/eval_ask.py [--only new|old]
"""
import argparse
import os
import re
import sys
import time

import pandas as pd
from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import qa_engine  # noqa: E402

EVAL = [
    ("What are the most common problems when something goes wrong?",
     [r"support|reach", r"31(\.\d)?\s?%", r"quality|professional", r"cancel"]),
    ("Which opportunity ranks first and what is its score?",
     [r"reach a human|refund", r"\b19\b"]),
    ("What is the status of hypothesis H1?",
     [r"weak|little|no (?:public )?evidence|not supported"]),
    ("Is H8 supported, that most non-returners had nothing go wrong?",
     [r"not supported|no\b|isn.?t supported", r"324|\b0 of"]),
    ("What share of Play Store reviews were 1-star in April vs November 2026?",
     [r"43\.8|0\.438|44\s?%", r"31\.6|0\.316|32\s?%"]),
    ("In which category is rebooking a preferred professional strongest?",
     [r"salon|women"]),
    ("How many posts are there from each source?",
     [r"1,?781", r"\b42\b", r"\b10\b"]),
    ("What do happy customers praise?",
     [r"satisf|on time|good service|quality|professional", r"loyal|specific (?:pro|professional)|particular|same"]),
    ("What do people complain about with AC service?",
     [r"quality|damage|not (?:working|cooling)|repair", r"\[(?:ps|as|cc)_"]),
    ("Which cities have the most complaints?",
     [r"few|not reliable|rarely|don.?t|doesn.?t|limited|not enough|only \d+ posts|not supported"]),
    ("How many posts mention refund problems?",
     [r"\b78\b"]),
    ("Why do customers say they won't use Urban Company again?",
     [r"\b324\b|quality|cancel", r"\[(?:ps|as|cc)_"]),
]

MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]


def make_llm():
    load_dotenv(os.path.join(ROOT, ".env"))
    from groq import Groq
    import groq as ge
    client = Groq(api_key=os.getenv("GROQ_API_KEY"), max_retries=0, timeout=60)

    def call(messages):
        for attempt in range(3):
            for m in MODELS:
                try:
                    extra = {"reasoning_effort": "low"} if m.startswith("openai/gpt-oss") else {}
                    r = client.chat.completions.create(model=m, temperature=0, messages=messages,
                                                       max_completion_tokens=1500, **extra)
                    t = re.sub(r"<think>.*?</think>", "", r.choices[0].message.content or "", flags=re.S).strip()
                    if t:
                        return t, m
                except (ge.RateLimitError, ge.APIStatusError, ge.APIConnectionError):
                    continue
            time.sleep(30)
        return None, None
    return call


def load_data():
    p = pd.read_csv(os.path.join(ROOT, "data", "clean", "posts.csv"))
    t = pd.read_csv(os.path.join(ROOT, "data", "tagged", "posts_tagged_gemini.csv"))
    t = t[t["valid"].astype(str) == "True"]
    d = p.merge(t, on="post_id")
    d["weight"] = d["weight"].fillna(1.0)
    return d


def old_ask(question, d, llm):
    """The previous app logic (keyword match, top 25 posts x 350 chars, no stats)."""
    stop = {"the", "and", "why", "what", "how", "for", "with", "are", "does", "uc", "urban", "company",
            "they", "their", "them", "say", "says", "customers", "customer", "people", "top", "most", "main",
            "reasons", "reason", "which", "who", "when", "this", "that", "from", "about", "use", "using"}
    terms = [t for t in re.findall(r"[a-z]{3,}", question.lower()) if t not in stop]
    churn = bool(re.search(r"won'?t|never|again|stop|leave|left|quit|uninstall|switch|churn", question.lower()))

    def score(row):
        text = " ".join(str(row.get(c, "")) for c in ["text", "primary_theme", "themes", "category",
                                                       "evidence_quote"]).lower()
        s = sum(text.count(t) for t in terms)
        if churn and row.get("repeat_signal") == "will_not_use_again":
            s += 5
        return s
    ranked = d.assign(_s=d.apply(score, axis=1)).sort_values(["_s", "word_count"], ascending=False)
    ctx = ranked[ranked["_s"] > 0].head(25)
    snippets = "\n".join(f"[{r.post_id}] ({r.source}, {str(r.date)[:10]}, rating {r.rating}) {r.text[:350]}"
                         for r in ctx.itertuples())
    msgs = [{"role": "system", "content": (
        "You answer questions about Urban Company customer feedback using ONLY the posts given. "
        "Cite post ids in square brackets after each claim, e.g. [ps_abc123]. Say how many posts "
        "support each point. If the posts don't answer the question, say so. Never invent facts.")},
        {"role": "user", "content": f"Question: {question}\n\nPosts:\n{snippets}"}]
    text, model = llm(msgs)
    return text, model, msgs[1]["content"]


NUM = re.compile(r"(?<![\w_])\d[\d,]*(?:\.\d+)?%?")


def ungrounded_numbers(answer, context):
    ctx_nums = {n.replace(",", "").rstrip("%") for n in NUM.findall(context)}
    bad = []
    for n in NUM.findall(re.sub(r"\[(?:ps|as|cc)_[0-9a-f]+\]|(?:ps|as|cc)_[0-9a-f]{16}", "", answer)):
        v = n.replace(",", "").rstrip("%")
        if v in {"1", "2", "3", "4", "5", "0", "2025", "2026"} or v in ctx_nums:
            continue
        # allow a percentage that is a rounding of a 0-1 share in context (e.g. 0.438 -> 43.8)
        try:
            f = float(v)
            if any(abs(float(c) * 100 - f) < 0.6 for c in ctx_nums if re.fullmatch(r"0?\.\d+", c)):
                continue
            if any(abs(float(c) - f) < 0.6 for c in ctx_nums if re.fullmatch(r"\d+(?:\.\d+)?", c)):
                continue
        except ValueError:
            pass
        bad.append(n)
    return bad


def grade(answer, facts, context):
    if not answer:
        return "no answer", [], []
    hit = [f for f in facts if re.search(f, answer, re.I)]
    bad = ungrounded_numbers(answer, context)
    if len(hit) == len(facts) and not bad:
        g = "correct"
    elif hit and len(bad) <= 1:
        g = "partly"
    else:
        g = "wrong"
    return g, hit, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["new", "old"])
    args = ap.parse_args()
    d, llm = load_data(), make_llm()
    rows, out = [], ["# Ask-the-data evaluation", ""]
    for i, (q, facts) in enumerate(EVAL, 1):
        rec = {"#": i, "question": q}
        for version in ["old", "new"]:
            if args.only and version != args.only:
                continue
            if version == "old":
                ans, model, ctx = old_ask(q, d, llm)
            else:
                res = qa_engine.ask(q, d, llm)
                ans, model = res["answer"], res["model"]
                ctx = qa_engine.build_messages(q, res["route"], res["stats"], res["tables"], res["quotes"])[1]["content"]
                rec["new_filters"] = res["filters"]
                rec["new_removed_ids"] = len(res["removed"])
            g, hit, bad = grade(ans, facts, ctx)
            rec[version] = g
            rec[f"{version}_ungrounded"] = ", ".join(bad)
            out += [f"## {i}. {q} [{version}: {g}]", f"model: {model}; facts hit {len(hit)}/{len(facts)}; "
                    f"ungrounded numbers: {bad or 'none'}", "", (ans or "(no answer)")[:1500], ""]
            print(f"{i:>2} {version}: {g:8} | facts {len(hit)}/{len(facts)} | ungrounded {bad} | {model}", flush=True)
            time.sleep(12)  # stay under the free tier's tokens-per-minute
        rows.append(rec)
    summary = pd.DataFrame(rows)
    out = ["# Ask-the-data evaluation", "", summary.to_markdown(index=False), ""] + out[2:]
    with open(os.path.join(ROOT, "data", "analysis", "ask_eval.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    for v in ["old", "new"]:
        if v in summary:
            print(v, summary[v].value_counts().to_dict())


if __name__ == "__main__":
    main()

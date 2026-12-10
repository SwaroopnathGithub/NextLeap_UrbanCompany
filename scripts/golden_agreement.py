"""Compare the hand labels on the golden set with the engine's tags.

Input: a CSV with the labelling-sheet columns (item, post_id, source, stars, post_text,
went_wrong, category, main_theme, trusted_pro, rebook_signal), filled in by hand.
Default: golden/labelling_sheet_filled.csv

Engines compared (whichever has tags for the post):
  Gemini 3.5 Flash-Lite, prompt p2 (data/tagged/posts_tagged_gemini.csv): the analysis model
  Groq gpt-oss-120b, prompt p2 (golden/golden_engine_groq.csv + data/tagged/posts_tagged.csv)

Engine fields mapped to the 5 hand-labelled columns:
  went_wrong    <- something_went_wrong   (yes/no; 'unclear' counts as a disagreement)
  category      <- category
  main_theme    <- primary_theme          (compared on the code, e.g. T13)
  trusted_pro   <- Yes if themes include T19/T05/T04 or drivers include 3d_bypass_to_same_pro
  rebook_signal <- repeat_signal: loyal_repeat/rebooked_uc -> Will book again;
                   will_not_use_again/intends_bypass -> Won't book again; not_stated -> Not stated
Writes golden/agreement_results.md: agreement % per field and engine, plus every disagreement
with the post text, the human label and the engine label.
Usage: python scripts/golden_agreement.py [path/to/filled.csv]
"""
import os
import re
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELDS = ["went_wrong", "category", "main_theme", "trusted_pro", "rebook_signal"]
TARGET = 0.80


def load_engine(paths):
    parts = []
    for p in paths:
        fp = os.path.join(ROOT, p)
        if os.path.exists(fp):
            x = pd.read_csv(fp, dtype=str)
            parts.append(x[x["valid"].astype(str) == "True"])
    if not parts:
        return pd.DataFrame(columns=["post_id"])
    return pd.concat(parts, ignore_index=True).drop_duplicates("post_id", keep="first").set_index("post_id")


def engine_view(row):
    themes = str(row.get("themes", "") or "")
    drivers = str(row.get("drivers", "") or "")
    rs = str(row.get("repeat_signal", "") or "")
    return {
        "went_wrong": {"yes": "Yes", "no": "No"}.get(str(row.get("something_went_wrong", "")).lower(), "Unclear"),
        "category": str(row.get("category", "") or ""),
        "main_theme": str(row.get("primary_theme", "") or "")[:3],
        "trusted_pro": "Yes" if re.search(r"T19|T05|T04", themes) or "3d_bypass_to_same_pro" in drivers else "No",
        "rebook_signal": {"loyal_repeat": "Will book again", "rebooked_uc": "Will book again",
                          "will_not_use_again": "Won't book again", "intends_bypass": "Won't book again",
                          "not_stated": "Not stated"}.get(rs, "Not stated"),
    }


def norm(field, v):
    v = "" if pd.isna(v) else str(v).strip()
    if field == "main_theme":
        m = re.match(r"(?i)t\s*0?(\d{1,2})", v)
        return f"T{int(m.group(1)):02d}" if m else v.upper()
    if field in ("went_wrong", "trusted_pro"):
        return {"y": "Yes", "yes": "Yes", "n": "No", "no": "No"}.get(v.lower(), v.title())
    if field == "rebook_signal":
        low = v.lower().replace("’", "'")
        if low.startswith("will book") or low in ("yes", "will"):
            return "Will book again"
        if low.startswith("won't") or low.startswith("wont") or low.startswith("will not"):
            return "Won't book again"
        if low.startswith("not") or low == "":
            return "Not stated"
        return v
    if field == "category":
        return v.lower().replace(" ", "_").replace("'", "")
    return v


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "golden", "labelling_sheet_filled.csv")
    human = pd.read_csv(path, dtype=str)
    missing = [f for f in FIELDS if f not in human.columns]
    if missing:
        sys.exit(f"missing columns: {missing}")
    engines = {
        "Gemini 3.5 Flash-Lite (analysis model)": load_engine(["data/tagged/posts_tagged_gemini.csv"]),
        "Groq gpt-oss-120b (cross-check)": load_engine(["golden/golden_engine_groq.csv", "data/tagged/posts_tagged.csv"]),
    }
    out = ["# Golden set: hand labels vs engine", "", f"Labels file: `{os.path.basename(path)}` · "
           f"{len(human)} posts · target: {int(TARGET * 100)}% agreement on main theme and the other fields", ""]
    summary_rows, disagreements = [], []
    for ename, eng in engines.items():
        row_out = {"engine": ename}
        n_cov = 0
        for f in FIELDS:
            agree = total = 0
            for r in human.itertuples():
                h = norm(f, getattr(r, f))
                if not h or r.post_id not in eng.index:
                    continue
                e = norm(f, engine_view(eng.loc[r.post_id])[f])
                total += 1
                if h == e:
                    agree += 1
                else:
                    disagreements.append({"engine": ename, "item": r.item, "post_id": r.post_id, "field": f,
                                          "human": h, "engine_label": e, "text": str(r.post_text)})
            n_cov = max(n_cov, total)
            row_out[f] = f"{agree}/{total} ({agree / total:.0%})" if total else "n/a"
        row_out["posts compared"] = n_cov
        summary_rows.append(row_out)
    s = pd.DataFrame(summary_rows)
    out += ["## Agreement by field", "", s.to_markdown(index=False), ""]
    d = pd.DataFrame(disagreements)
    out += ["## Every disagreement", ""]
    if d.empty:
        out.append("None.")
    for ename in engines:
        sub = d[d["engine"] == ename] if not d.empty else d
        if sub.empty:
            continue
        out += [f"### {ename}: {len(sub)} disagreements", ""]
        for (item, pid), grp in sub.groupby(["item", "post_id"], sort=True):
            text = grp["text"].iloc[0].replace("\n", " ")
            out.append(f"**{item}** `{pid}`: \"{text[:400]}{'…' if len(text) > 400 else ''}\"")
            for g in grp.itertuples():
                out.append(f"- {g.field}: human **{g.human}** · engine **{g.engine_label}**")
            out.append("")
    dest = os.path.join(ROOT, "golden", "agreement_results.md")
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))
    print(s.to_string(index=False))
    print(f"\n{len(d)} disagreements written to {dest}")


if __name__ == "__main__":
    main()

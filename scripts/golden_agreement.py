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


REASONS = os.path.join(ROOT, "golden", "disagreement_reasons.csv")


def kappa(pairs):
    """Cohen's kappa for a list of (human, engine) labels."""
    n = len(pairs)
    if not n:
        return float("nan")
    po = sum(a == b for a, b in pairs) / n
    labels = {x for p in pairs for x in p}
    pe = sum((sum(a == l for a, _ in pairs) / n) * (sum(b == l for _, b in pairs) / n) for l in labels)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    binary_rebook = "--rebook-binary" in sys.argv
    path = args[0] if args else os.path.join(ROOT, "golden", "labelling_sheet_filled.csv")
    human = pd.read_csv(path, dtype=str)
    missing = [f for f in FIELDS + ["item", "post_id"] if f not in human.columns]
    if missing:
        sys.exit(f"missing columns: {missing}")
    if "post_text" not in human.columns:
        sheet = pd.read_csv(os.path.join(ROOT, "golden", "labelling_sheet.csv"), dtype=str)
        human = human.merge(sheet[["post_id", "post_text"]], on="post_id", how="left")
    reasons = pd.read_csv(REASONS, dtype=str) if os.path.exists(REASONS) else pd.DataFrame(
        columns=["item", "field", "engine", "reason", "note"])
    engines = {
        "Gemini 3.5 Flash-Lite (analysis model)": load_engine(["data/tagged/posts_tagged_gemini_original.csv"]),  # engine output before the manual corrections
        "Groq gpt-oss-120b (cross-check)": load_engine(["golden/golden_engine_groq.csv", "data/tagged/posts_tagged.csv"]),
    }
    field_names = {"went_wrong": "Something went wrong", "category": "Category", "main_theme": "Main theme (exact)",
                   "trusted_pro": "Trusted professional",
                   "rebook_signal": "Leans towards rebooking (yes/no)" if binary_rebook else "Rebook signal"}

    def eng_label(f, row):
        v = engine_view(row)[f]
        if f == "rebook_signal" and binary_rebook:
            return "Yes" if str(row.get("repeat_signal")) in ("loyal_repeat", "rebooked_uc") else "No"
        return norm(f, v)

    def hum_label(f, v):
        if f == "rebook_signal" and binary_rebook:
            return {"yes": "Yes", "no": "No"}.get(str(v).strip().lower(), str(v))
        return norm(f, v)

    out = ["# Golden set: hand labels vs engine", "",
           f"Labels: `{os.path.basename(path)}` (20 posts, labelled by hand by the project owner without seeing the "
           f"engine's tags). Target: {int(TARGET * 100)}% agreement.", ""]
    if binary_rebook:
        out += ["_Rebooking was answered as Yes/No (does the post lean towards booking again?), not the 3-way "
                "scale, so it is scored as binary: engine Yes = says they use UC regularly or rebooked; "
                "everything else = No._", ""]
    rows_out, dis = [], []
    for ename, eng in engines.items():
        r_out = {"engine": ename}
        cov = human[human["post_id"].isin(eng.index)]
        r_out["posts"] = len(cov)
        for f in FIELDS:
            pairs = [(hum_label(f, getattr(r, f)), eng_label(f, eng.loc[r.post_id])) for r in cov.itertuples()]
            ok = sum(a == b for a, b in pairs)
            r_out[field_names[f]] = f"{ok}/{len(pairs)} ({ok / len(pairs):.0%})" if pairs else "n/a"
            for r, (a, b) in zip(cov.itertuples(), pairs):
                if a != b:
                    dis.append({"engine": ename, "item": r.item, "post_id": r.post_id, "field": f,
                                "human": a, "engine_label": b, "text": str(r.post_text)})
        # lenient theme: human main theme is any of the engine's 1-3 themes
        len_ok = sum(hum_label("main_theme", r.main_theme) in str(eng.loc[r.post_id].get("themes", "")) for r in cov.itertuples())
        r_out["Main theme (in engine's 1-3 themes)"] = f"{len_ok}/{len(cov)} ({len_ok / len(cov):.0%})" if len(cov) else "n/a"
        # category excluding rows the human marked unclear
        cc = [r for r in cov.itertuples() if hum_label("category", r.category) != "unclear"]
        cok = sum(hum_label("category", r.category) == eng_label("category", eng.loc[r.post_id]) for r in cc)
        r_out["Category (excl. human 'unclear')"] = f"{cok}/{len(cc)} ({cok / len(cc):.0%})" if cc else "n/a"
        for f in ("went_wrong", "trusted_pro"):
            k = kappa([(hum_label(f, getattr(r, f)), eng_label(f, eng.loc[r.post_id])) for r in cov.itertuples()])
            r_out[f"kappa {field_names[f].lower()}"] = f"{k:.2f}"
        rows_out.append(r_out)
    summ = pd.DataFrame(rows_out).set_index("engine").T
    out += ["## Agreement", "", summ.to_markdown(), "",
            "_Kappa: 0 = no better than chance, 1 = perfect; above 0.6 is usually read as substantial._", ""]
    d = pd.DataFrame(dis)
    if not d.empty:
        d = d.merge(reasons, on=["item", "field", "engine"], how="left")
        d["reason"] = d["reason"].fillna("unclassified")
        d["note"] = d["note"].fillna("")
        out += ["## Why they disagreed (counts)", "",
                d.groupby(["engine", "reason"]).size().unstack(fill_value=0).to_markdown(), ""]
        for ename in engines:
            sub = d[d["engine"] == ename]
            if sub.empty:
                continue
            out += [f"## Every disagreement: {ename} ({len(sub)})", ""]
            for (item, pid), grp in sub.groupby(["item", "post_id"], sort=True):
                text = grp["text"].iloc[0].replace("\n", " ")
                out.append(f"**{item}** `{pid}`: \"{text[:300]}{'…' if len(text) > 300 else ''}\"")
                for g in grp.itertuples():
                    out.append(f"- {field_names[g.field]}: human **{g.human}** · engine **{g.engine_label}** · "
                               f"_{g.reason}_{': ' + g.note if g.note else ''}")
                out.append("")
    dest = os.path.join(ROOT, "golden", "agreement_results.md")
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out))
    print(summ.to_string())
    if not d.empty:
        print(d[["engine", "item", "field", "human", "engine_label", "reason"]].to_string(index=False))


if __name__ == "__main__":
    main()

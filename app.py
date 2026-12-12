"""UC AI Discovery Engine: public page for mentors.

Run locally:  streamlit run app.py
Works on data/clean/posts.csv alone. Theme, driver and opportunity views switch on
automatically once data/tagged/posts_tagged.csv exists. The question box needs
GROQ_API_KEY (from .env locally, or Streamlit secrets when deployed).
"""
import os
import re
from collections import Counter

import pandas as pd
import streamlit as st
import yaml

import qa_engine

# Keep text columns as plain Python strings: some Windows machines block pyarrow's
# compute DLL (Smart App Control), which breaks pyarrow-backed string operations.
pd.set_option("mode.string_storage", "python")

ROOT = os.path.dirname(os.path.abspath(__file__))
POSTS = os.path.join(ROOT, "data", "clean", "posts.csv")
TAGGED = os.path.join(ROOT, "data", "tagged", "posts_tagged.csv")
TAGGED_GEMINI = os.path.join(ROOT, "data", "tagged", "posts_tagged_gemini.csv")
OPPS = os.path.join(ROOT, "data", "analysis", "opportunities.csv")
CODEBOOK = os.path.join(ROOT, "codebook", "codebook.yaml")
GROQ_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]  # tried in order
SOURCE_LABEL = {"playstore": "Google Play", "appstore": "App Store", "consumercomplaints": "consumercomplaints.in"}

st.set_page_config(page_title="UC Discovery Engine", layout="wide")


@st.cache_data
def load():
    posts = pd.read_csv(POSTS)
    tagged = None
    parts = [pd.read_csv(p) for p in (TAGGED_GEMINI,) if os.path.exists(p)]  # single model (Gemini)
    if parts:
        t = pd.concat(parts, ignore_index=True)
        t = t[t["valid"].astype(str) == "True"].drop_duplicates("post_id", keep="first")
        tagged = posts.merge(t, on="post_id", how="inner")
    opps = pd.read_csv(OPPS) if os.path.exists(OPPS) else None
    with open(CODEBOOK, encoding="utf-8") as f:
        cb = yaml.safe_load(f)
    return posts, tagged, opps, cb


def groq_key():
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(ROOT, ".env"))
        return os.getenv("GROQ_API_KEY")


def explode(df, col):
    s = df[col].fillna("").str.split(";").explode().str.strip()
    return s[s != ""]


COL_CFG = {  # shared column formats so default tables fit a laptop screen without sideways scrolling
    "rank": st.column_config.NumberColumn("Rank", width=50),
    "opportunity": st.column_config.TextColumn("Opportunity", width="large"),
    "total": st.column_config.NumberColumn("Total /20", width=70),
    "frequency": st.column_config.NumberColumn("Freq.", width=55, help="1-5: how often it comes up (weighted)"),
    "impact_90d_repeat": st.column_config.NumberColumn("Impact", width=60, help="1-5: impact on 90-day repeat"),
    "addressability": st.column_config.NumberColumn("Address.", width=70,
                                                    help="1-5: fixable on the customer side (price/pro pay/pro management = 1)"),
    "evidence_strength": st.column_config.NumberColumn("Evidence", width=70, help="1-5: volume and spread of evidence"),
    "posts": st.column_config.NumberColumn("Posts", width=60),
    "weighted_share": st.column_config.NumberColumn("Share", width=70, format="percent",
                                                    help="Share of all posts, weighted to the real star mix"),
    "share": st.column_config.NumberColumn("Share", width=70, format="percent"),
    "weighted": st.column_config.NumberColumn("Weighted", width=80, format="%.0f"),
    "text": st.column_config.TextColumn("Post (click a row for the full text)", width="large"),
    "date": st.column_config.TextColumn("Date", width=95),
    "source": st.column_config.TextColumn("Source", width=110),
    "rating": st.column_config.NumberColumn("★", width=40),
    "primary_theme": st.column_config.TextColumn("Main theme", width="medium"),
    "category": st.column_config.TextColumn("Category", width="medium"),
}


def show_table(df, default_cols, key, height=None, file_name=None, selectable=False):
    """st.dataframe with: a default column set that fits the screen, a 'Show all columns'
    toggle, shared column widths/formats, and a CSV download. Returns the selection event."""
    all_cols = list(df.columns)
    show_all = st.toggle("Show all columns", key=f"{key}_all") if len(all_cols) > len(default_cols) else False
    cols = all_cols if show_all else [c for c in default_cols if c in all_cols]
    view = df[cols]
    if "date" in view.columns:
        view = view.assign(date=view["date"].astype(str).str[:10])
    kwargs = dict(hide_index=True, width="stretch", key=key,
                  column_config={c: COL_CFG[c] for c in cols if c in COL_CFG})
    if height:
        kwargs["height"] = height
    if selectable:
        kwargs.update(on_select="rerun", selection_mode="single-row")
    event = st.dataframe(view, **kwargs)
    st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"),
                       file_name=file_name or f"{key}.csv", mime="text/csv", key=f"{key}_dl")
    return event


def show_post_detail(df, event):
    """Full text and tags of the row picked in a selectable table."""
    rows = getattr(getattr(event, "selection", None), "rows", []) if event is not None else []
    if not rows:
        return
    r = df.iloc[rows[0]]
    with st.container(border=True):
        st.markdown(f"**{SOURCE_LABEL.get(r['source'], r['source'])} · {str(r['date'])[:10]}"
                    + (f" · {int(r['rating'])}★" if pd.notna(r.get('rating')) else "") + f"** · `{r['post_id']}`")
        st.write(r["text"])
        tags = [f"**{lbl}:** {r[c]}" for c, lbl in [("category", "Category"), ("primary_theme", "Main theme"),
                                                   ("themes", "Themes"), ("drivers", "Drivers"),
                                                   ("something_went_wrong", "Something went wrong"),
                                                   ("repeat_signal", "Repeat signal"),
                                                   ("evidence_quote", "Evidence quote")]
                if c in r.index and pd.notna(r[c]) and str(r[c])]
        if tags:
            st.markdown("  \n".join(tags))


def weighted_counts(df, col, multi=False):
    d = df.copy()
    if multi:
        d = d.assign(**{col: d[col].fillna("").str.split(";")}).explode(col)
        d[col] = d[col].str.strip()
        d = d[d[col] != ""]
    out = d.groupby(col).agg(posts=("post_id", "nunique"), weighted=("weight", "sum"))
    out["weighted_share"] = (out["weighted"] / df["weight"].sum()).round(3)
    return out.sort_values("weighted", ascending=False)


posts, tagged, opps, cb = load()

st.title("Urban Company: AI Discovery Engine")
st.caption("Public customer feedback about Urban Company, tagged against the Phase 1 driver tree. "
           "All text is de-identified; usernames are never stored.")

# ------------------------------------------------------------------ ask (top of page)
with st.container(border=True):
    st.header("💬 Ask the data")
    n_tagged = len(tagged) if tagged is not None else len(posts)
    st.write(f"Ask a question about what Urban Company customers say. Answers come **only** from the "
             f"{n_tagged:,} tagged public reviews and complaints in this dataset, with the post ids they use.")
    EXAMPLES = {  # short button label -> full question
        "Why won't they use UC again?": "Why do customers say they won't use Urban Company again?",
        "AC service complaints": "What do people complain about with AC service?",
        "Cancellations & reschedules": "What goes wrong with cancellations and reschedules?",
        "Top 1-star problems": "Which problems show up most in 1-star reviews?",
        "What happy customers say": "What do happy repeat customers mention?",
    }
    if "question" not in st.session_state:
        st.session_state["question"] = ""
    st.caption("Try an example:")
    ex_cols = st.columns(len(EXAMPLES))
    for col, (label, full_q) in zip(ex_cols, EXAMPLES.items()):
        if col.button(label, width="stretch", help=full_q):
            st.session_state["question"] = full_q
    q_col, b_col = st.columns([6, 1], vertical_alignment="bottom")
    q_col.text_input("Your question", key="question",
                     placeholder="Type your own question, then press Enter or click Ask")
    b_col.button("Ask", type="primary", width="stretch")  # any click/Enter reruns and answers
    question = st.session_state["question"].strip()
    st.caption("Answers are generated from public reviews only and may miss nuance; check the cited posts.")
    key = groq_key()
    if not key:
        st.warning("The question box isn't configured yet (no GROQ_API_KEY).")
    elif question:
        base = tagged if tagged is not None else posts
        from groq import Groq
        import groq as groq_errors
        client = Groq(api_key=key, max_retries=0, timeout=45)  # fail fast, then try the next model

        def llm_call(messages):
            for model in GROQ_MODELS:  # fall back if one model's free quota is used up
                try:
                    extra = {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}
                    resp = client.chat.completions.create(model=model, temperature=0, messages=messages,
                                                          max_completion_tokens=1500, **extra)
                    text = re.sub(r"<think>.*?</think>", "", resp.choices[0].message.content or "",
                                  flags=re.S).strip()
                    if text:  # a reasoning model can return blank: try the next one
                        return text, model
                except (groq_errors.RateLimitError, groq_errors.APIStatusError, groq_errors.APIConnectionError):
                    continue
            return None, None

        with st.spinner("Counting matching posts and reading the evidence..."):
            res = qa_engine.ask(question, base, llm_call)
        if res["answer"] is None:
            st.warning("The question box has hit its free usage limit for now. Please try again in a few "
                       "minutes; the numbers and posts it would have used are below.")
        else:
            st.markdown(res["answer"])
            note = f"Filters: {res['filters']}. Answered by {res['model']}; numbers come from the data, not the AI."
            if res["removed"]:
                note += f" {len(res['removed'])} unverifiable citation(s) removed."
            st.caption(note)
        with st.expander("Numbers behind this answer (computed exactly from the tagged data)"):
            st.dataframe(res["stats"], hide_index=True, width="stretch",
                         column_config={"breakdown": st.column_config.TextColumn("Breakdown", width="medium"),
                                        "value": st.column_config.TextColumn("Value", width="large"),
                                        "posts": COL_CFG["posts"],
                                        "share": st.column_config.NumberColumn("Weighted %", width=90)})
            for name, tdf in res["tables"].items():
                st.markdown(f"**{name}**")
                st.dataframe(tdf, hide_index=True, width="stretch")
        quotes = res["quotes"].drop(columns=["_bm25"], errors="ignore").reset_index(drop=True)
        cited = quotes[quotes["post_id"].isin(res["cited"])].reset_index(drop=True)
        with st.expander(f"Posts cited in the answer ({len(cited)}) and all {len(quotes)} posts it was given"):
            view = pd.concat([cited, quotes[~quotes["post_id"].isin(res["cited"])]], ignore_index=True)
            ev = show_table(view, ["date", "source", "rating", "text", "primary_theme"], key="ask_posts",
                            file_name="ask_the_data_posts.csv", selectable=True)
            show_post_detail(view, ev)


tabs = st.tabs(["Overview", "Opportunities", "Themes & drivers", "Browse posts", "Method"])

# ------------------------------------------------------------------ overview
with tabs[0]:
    c = st.columns(4)
    c[0].metric("Posts analysed", f"{len(posts):,}")
    c[1].metric("Sources", posts["source"].nunique())
    c[2].metric("Tagged", "—" if tagged is None else f"{len(tagged):,}")
    c[3].metric("Play Store window", "12 months", help="December 2025 to November 2026")
    src = posts.groupby("source").agg(posts=("post_id", "size"), first=("date", "min"), last=("date", "max"),
                                      median_words=("word_count", "median"))
    src.index = src.index.map(lambda s: SOURCE_LABEL.get(s, s))
    st.subheader("Sources")
    st.dataframe(src, width="stretch", column_config={"median_words": st.column_config.NumberColumn("Median words", width=110)})
    ps = posts[posts["source"] == "playstore"].copy()
    ps["month"] = ps["date"].str[:7]
    st.subheader("Play Store sample by month and star band")
    st.bar_chart(ps.pivot_table(index="month", columns="band", values="post_id", aggfunc="count"))

# ------------------------------------------------------------------ opportunities
with tabs[1]:
    if opps is None:
        st.info("The opportunity ranking appears here once tagging and analysis are complete.")
    else:
        st.caption("Each opportunity is scored 1-5 on four criteria (max 20). Addressability is 1 for anything that "
                   "depends on price, pro pay or pro management, which are out of scope.")
        first = ["rank", "opportunity", "total", "frequency", "impact_90d_repeat", "addressability",
                 "evidence_strength", "posts", "weighted_share"]
        show_table(opps, first, key="opps", height=38 * (len(opps) + 1) + 3, file_name="opportunities.csv")
        seg_path = os.path.join(ROOT, "data", "analysis", "opportunity_segments.csv")
        if os.path.exists(seg_path):
            seg = pd.read_csv(seg_path)
            st.subheader("Where each opportunity is strongest")
            st.caption("For each service category with 25+ tagged posts: the weighted share of its posts that raise "
                       "the opportunity, and how that compares with all posts (e.g. 2.0x = twice as common). "
                       "Cities are listed only when a post names one.")
            for r in seg.itertuples():
                with st.expander(f"{r.rank}. {r.opportunity}  ·  {r.posts} posts"):
                    st.markdown(f"**Strongest in:** {r.strongest_categories or 'n/a'}")
                    st.markdown(f"**Cities named:** {r.cities_named}")
                    if isinstance(r.quotes, str) and r.quotes:
                        st.markdown("**What customers say:**")
                        for q in r.quotes.split(" || "):
                            st.markdown(f"- {q}")

# ------------------------------------------------------------------ themes
with tabs[2]:
    if tagged is None:
        st.info("Theme and driver counts appear here once posts are tagged.")
    else:
        source = st.multiselect("Sources", sorted(tagged["source"].unique()), default=sorted(tagged["source"].unique()))
        wrong = st.radio("Posts where something went wrong?", ["all", "yes", "no"], horizontal=True)
        d = tagged[tagged["source"].isin(source)]
        if wrong != "all":
            d = d[d["something_went_wrong"] == wrong]
        st.caption(f"{len(d):,} posts. 'weighted' re-weights Play Store reviews to the real star mix.")
        col1, col2 = st.columns(2)
        for col, title, field, multi in [(col1, "Primary themes", "primary_theme", False),
                                         (col2, "Drivers", "drivers", True),
                                         (col1, "Category", "category", False),
                                         (col2, "Alternative mentioned", "alternative_mentioned", False)]:
            with col:
                st.subheader(title)
                t = weighted_counts(d, field, multi=multi).reset_index()
                t = t.rename(columns={"weighted_share": "share"})
                st.dataframe(t, hide_index=True, width="stretch",
                             column_config={field: st.column_config.TextColumn(title, width="medium"),
                                            "posts": COL_CFG["posts"], "weighted": COL_CFG["weighted"],
                                            "share": COL_CFG["share"]})
                st.download_button("Download CSV", t.to_csv(index=False).encode("utf-8"),
                                   file_name=f"{field}_counts.csv", mime="text/csv", key=f"dl_{field}")

# ------------------------------------------------------------------ browse
with tabs[3]:
    base = tagged if tagged is not None else posts
    q = st.text_input("Search text")
    f1, f2 = st.columns(2)
    srcs = f1.multiselect("Source", sorted(base["source"].unique()))
    bands = f2.multiselect("Star band", [b for b in ["1", "2-4", "5"] if b in set(base["band"].astype(str))])
    d = base
    if q:
        d = d[d["text"].str.contains(q, case=False, na=False)]
    if srcs:
        d = d[d["source"].isin(srcs)]
    if bands:
        d = d[d["band"].astype(str).isin(bands)]
    default = ["date", "source", "rating", "text"] + (["primary_theme"] if tagged is not None else [])
    st.caption(f"{len(d):,} posts (showing up to 500). Click a row to read the full post and its tags below.")
    view = d.head(500).reset_index(drop=True)
    ev = show_table(view, default, key="browse", height=420, file_name="posts.csv", selectable=True)
    show_post_detail(view, ev)

# ------------------------------------------------------------------ method
with tabs[4]:
    st.markdown(f"""
**Pipeline:** collect public posts → clean and de-identify → tag with an LLM against codebook
**{cb['version']}** → correct for bias → count, compare and rank.

**Rule given to the tagger:** {cb['golden_rule'].strip()}

**Bias corrections:** the Play Store sample takes 50 reviews per star band per month; a `weight` restores the real star
mix. Complaints are reported separately. Reddit, YouTube and Trustpilot were not used (blocked or out of scope),
so evidence on alternatives to UC is thin. See the Evidence Log for details.
""")


# ------------------------------------------------------------------ the brief's 8 questions
BRIEF = os.path.join(ROOT, "data", "analysis", "brief_answers.json")
STRENGTH_BADGE = {  # symbol + text so it never relies on colour alone
    "Strong": "●●● Strong evidence", "Moderate": "●●○ Moderate evidence", "Thin": "●○○ Thin evidence",
    "No public evidence": "○○○ No public evidence",
}


def strength_label(s):
    out = []
    for part in s.split("·"):
        part = part.strip()
        level = part.split("(")[0].strip()
        scope = part[len(level):].strip()
        badge = STRENGTH_BADGE.get(level, part)
        out.append(f"{badge} {scope}".strip() if level in STRENGTH_BADGE else part)
    return "  ·  ".join(out)


def ask_followup(q):
    st.session_state["question"] = q


if os.path.exists(BRIEF):
    import json
    with open(BRIEF, encoding="utf-8") as f:
        brief = json.load(f)
    st.header("What the data says: the brief's 8 questions")
    st.caption(f"Answered from {brief['meta']['posts']:,} tagged public reviews and complaints. "
               f"{brief['meta']['bias_note']} Every number is computed from the data; quotes are verbatim.")
    cols = st.columns(2)
    for i, a in enumerate(brief["answers"]):
        with cols[i % 2].container(border=True):
            st.markdown(f"**{a['id']}. {a['question']}**")
            st.caption(strength_label(a["strength"]))
            st.write(a["headline"])
            with st.expander("Numbers, customer quotes and what interviews must add"):
                st.markdown("\n".join(f"- {x}" for x in a["numbers"]))
                for q in a["quotes"]:
                    st.markdown(f"> \"{q['quote']}\"  \n> `{q['post_id']}` · {SOURCE_LABEL.get(q['source'], q['source'])}")
                st.markdown(f"**Interviews must add:** {a['interviews']}")
            st.button("Ask a follow-up", key=f"fu_{a['id']}", on_click=ask_followup,
                      args=(a["question"],), help="Puts this question in the Ask the data box above")

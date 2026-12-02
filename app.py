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
        stop = {"the", "and", "why", "what", "how", "for", "with", "are", "does", "uc", "urban", "company",
                "they", "their", "them", "say", "says", "customers", "customer", "people", "top", "most", "main",
                "reasons", "reason", "which", "who", "when", "this", "that", "from", "about", "use", "using"}
        terms = [t for t in re.findall(r"[a-z]{3,}", question.lower()) if t not in stop]
        q_low = question.lower()
        wants_churn = bool(re.search(r"won'?t|never|again|stop|leave|left|quit|uninstall|switch|churn", q_low))
        def score(row):
            text = " ".join(str(row.get(c, "")) for c in
                            ["text", "primary_theme", "themes", "category", "evidence_quote"]).lower()
            s = sum(text.count(t) for t in terms)
            if wants_churn and row.get("repeat_signal") == "will_not_use_again":
                s += 5
            return s
        ranked = base.assign(_s=base.apply(score, axis=1)).sort_values(["_s", "word_count"], ascending=False)
        ctx = ranked[ranked["_s"] > 0].head(25)  # small context keeps each question under the free-tier limits
        if ctx.empty:
            st.info("No posts match those words. Try rephrasing.")
        else:
            snippets = "\n".join(f"[{r.post_id}] ({r.source}, {str(r.date)[:10]}, rating {r.rating}) {r.text[:350]}"
                                 for r in ctx.itertuples())
            from groq import Groq
            import groq as groq_errors
            client = Groq(api_key=key, max_retries=0, timeout=45)  # fail fast, then try the next model
            messages = [
                {"role": "system", "content": (
                    "You answer questions about Urban Company customer feedback using ONLY the posts given. "
                    "Cite post ids in square brackets after each claim, e.g. [ps_abc123]. Say how many posts "
                    "support each point. If the posts don't answer the question, say so. Never invent facts.")},
                {"role": "user", "content": f"Question: {question}\n\nPosts:\n{snippets}"},
            ]
            answer, used = None, None
            with st.spinner("Reading the posts..."):
                for model in GROQ_MODELS:  # fall back if one model's free quota is used up
                    try:
                        extra = {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}
                        resp = client.chat.completions.create(model=model, temperature=0, messages=messages,
                                                              max_completion_tokens=2000, **extra)
                        text = re.sub(r"<think>.*?</think>", "", resp.choices[0].message.content or "",
                                      flags=re.S).strip()
                        if not text:  # reasoning used the whole budget: try the next model
                            continue
                        answer, used = text, model
                        break
                    except (groq_errors.RateLimitError, groq_errors.APIStatusError, groq_errors.APIConnectionError):
                        continue
            if answer is None:
                st.warning("The question box has hit its free usage limit for now. Please try again in a few "
                           "minutes; the posts it would have used are listed below.")
            else:
                st.markdown(answer)
                st.caption(f"Answered by {used} from {len(ctx)} matching posts.")
            with st.expander(f"The {len(ctx)} posts the answer could use"):
                st.dataframe(ctx[["post_id", "source", "date", "rating", "text"]], hide_index=True,
                             width="stretch")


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
    st.dataframe(src, width="stretch")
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
        st.dataframe(opps[[c for c in first if c in opps.columns] + [c for c in opps.columns if c not in first]],
                     width="stretch", hide_index=True)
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
        col1.subheader("Primary themes")
        col1.dataframe(weighted_counts(d, "primary_theme"), width="stretch")
        col2.subheader("Drivers")
        col2.dataframe(weighted_counts(d, "drivers", multi=True), width="stretch")
        col1.subheader("Category")
        col1.dataframe(weighted_counts(d, "category"), width="stretch")
        col2.subheader("Alternative mentioned")
        col2.dataframe(weighted_counts(d, "alternative_mentioned"), width="stretch")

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
    cols = ["post_id", "source", "date", "rating", "text"] + (
        ["category", "primary_theme", "evidence_quote"] if tagged is not None else [])
    st.caption(f"{len(d):,} posts")
    st.dataframe(d[cols].head(500), width="stretch", hide_index=True)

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

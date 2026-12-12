"""Survey results explorer for the Urban Company repeat-booking study.

Run: streamlit run survey_app.py
Data: data/survey/screener_responses.csv (anonymised, S01-S13).
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data" / "survey" / "screener_responses.csv"
ACCENT = "#1f8a8a"  # mid teal: readable on light and dark themes
MUTED = "#8fb8b8"
WARM = "#c7743a"

st.set_page_config(page_title="UC repeat-booking survey", page_icon="📋", layout="wide")

st.markdown(
    f"""
    <style>
      .block-container {{max-width: 1100px; padding-top: 2rem;}}
      
      .kpi {{border: 1px solid rgba(128,128,128,0.35); border-radius: 12px; padding: 14px 16px; height: 100%;}}
      .kpi .n {{font-size: 2rem; font-weight: 700; color: {ACCENT}; line-height: 1.1;}}
      .kpi .l {{font-size: 0.95rem; opacity: 0.85;}}
      .quote {{border-left: 4px solid {ACCENT}; padding: 6px 12px; margin: 8px 0; font-size: 1.02rem;}}
      .quote .who {{opacity: 0.7; font-size: 0.85rem;}}
      .ids {{opacity: 0.7; font-size: 0.85rem;}}
      .nav {{display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
             padding: 10px 14px; border: 1px solid rgba(128,128,128,0.35); border-radius: 12px; background: rgba(31,138,138,0.08); margin-bottom: 8px;}}
      .nav .brand {{font-weight: 600; color: {ACCENT};}}
      .nav .links {{display: flex; flex-wrap: wrap; gap: 8px;}}
      .nav a {{text-decoration: none; color: #fff !important; background: {ACCENT}; padding: 7px 14px;
               border-radius: 8px; font-size: 0.95rem; font-weight: 600;}}
      .nav a:hover {{opacity: 0.88;}}
      .opt {{margin: 2px 0 10px 0;}}
      
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load() -> pd.DataFrame:
    return pd.read_csv(DATA, dtype=str).fillna("")


def split(s: str) -> list[str]:
    return [x.strip() for x in s.split(";") if x.strip()]


def counts(df: pd.DataFrame, col: str, multi: bool = False) -> pd.DataFrame:
    rows = []
    for _, r in df.iterrows():
        vals = split(r[col]) if multi else ([r[col]] if r[col] else [])
        for v in vals:
            rows.append({"option": v, "id": r["id"]})
    if not rows:
        return pd.DataFrame(columns=["option", "count", "ids"])
    t = pd.DataFrame(rows).groupby("option")["id"].agg(list).reset_index()
    t["count"] = t["id"].apply(len)
    t["ids"] = t["id"].apply(lambda x: " · ".join(x))
    return t.drop(columns="id").sort_values("count", ascending=False)


def hbar(t: pd.DataFrame, color: str = ACCENT, title: str = ""):
    if t.empty:
        return None
    return (
        alt.Chart(t, title=title)
        .mark_bar(color=color, cornerRadiusEnd=4)
        .encode(
            x=alt.X("count:Q", title="Respondents", axis=alt.Axis(tickMinStep=1, format="d")),
            y=alt.Y("option:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
            tooltip=["option", "count", "ids"],
        )
        .properties(height=alt.Step(30))
        .configure_view(strokeWidth=0)
    )


def kpi(col, n: str, label: str):
    col.markdown(f'<div class="kpi"><div class="n">{n}</div><div class="l">{label}</div></div>', unsafe_allow_html=True)


df_all = load()
df = df_all[df_all["booked_last_6m"] == "Yes"].copy()
df["sat"] = pd.to_numeric(df["satisfaction"], errors="coerce")
non = df[df["rebooked_within_3m"] == "No"]
ret = df[df["rebooked_within_3m"] == "Yes"]
unsure = df[df["rebooked_within_3m"] == "Not sure"]
pro_direct = df[df["next_needs_handled"].str.contains("professional directly")]
local = non[non["next_needs_handled"].str.contains("local provider")]
happy = df[df["sat"] >= 4]
happy_non = non[non["sat"] >= 4]

# ---------- header ----------
st.markdown(
    f"""
    <div class="nav">
      <span class="brand">Urban Company · repeat-booking research</span>
      <span class="links">
        <a href="https://nl-urbancompany-discovery.streamlit.app/" target="_blank">🔍 Discovery engine</a>
        <a href="https://ub-my-trusted-pros.streamlit.app/" target="_blank">📱 My trusted pros MVP</a>
      </span>
    </div>
    """,
    unsafe_allow_html=True,
)
st.title("User research survey: why happy customers don't book again")
st.write(
    "A short screener survey of Urban Company customers, run to understand why people don't book again "
    "within 90 days even when nothing went wrong, and to pick people for follow-up interviews."
)
dates = pd.to_datetime(df_all["date"])
st.markdown(
    f"**{len(df_all)} responses** · {dates.min():%d %b %Y} to {dates.max():%d %b %Y} · "
    f"respondents {df_all['id'].iloc[0]}–{df_all['id'].iloc[-1]} · "
    f"**{len(df)} booked UC in the last 6 months** (analysed below)"
)
st.download_button("Download all responses (CSV)", DATA.read_bytes(), "uc_survey_responses.csv", "text/csv")
st.caption("Google Form, now closed. Responses are anonymised: no names, emails, phone numbers or addresses were collected.")

tab_find, tab_q, tab_people, tab_int, tab_method = st.tabs(
    ["Key findings", "All questions", "Each respondent", "Follow-up interviews", "Method and limits"]
)

# ---------- key findings ----------
with tab_find:
    c = st.columns(4)
    kpi(c[0], f"{len(happy)} of {len(df)}", "rated their last UC booking 4 or 5 out of 5")
    kpi(c[1], f"{len(non)} of {len(df)}", f"did not book UC again within 3 months ({len(unsure)} more not sure)")
    kpi(c[2], f"{len(happy_non)} of {len(non)}", "of those non-returners were satisfied (4 or 5)")
    kpi(c[3], f"{len(pro_direct)} of {len(df)}", "have called a UC professional directly, outside the app")

    st.subheader("1. People who didn't come back were mostly happy")
    st.write("Satisfaction with the last booking, split by whether they booked UC again within 3 months. Nothing went wrong for most non-returners.")
    sat = df.dropna(subset=["sat"]).assign(
        status=lambda d: d["rebooked_within_3m"].map({"Yes": "Booked again", "No": "Did not book again", "Not sure": "Not sure"})
    )
    st.altair_chart(
        alt.Chart(sat)
        .mark_bar()
        .encode(
            x=alt.X("count():Q", title="Respondents", axis=alt.Axis(tickMinStep=1, format="d")),
            y=alt.Y("status:N", title=None, sort=["Did not book again", "Not sure", "Booked again"]),
            color=alt.Color("sat:O", title="Rating (1-5)", scale=alt.Scale(domain=[2, 3, 4, 5], range=[WARM, "#e3c9a8", MUTED, ACCENT])),
            tooltip=["status", "sat", "count()"],
        )
        .properties(height=160),
        width="stretch",
    )

    st.subheader("2. Their next need went to someone they already know")
    st.write(f"How the {len(non)} non-returners handled home service needs after their last UC booking. {len(local)} of {len(non)} called a local provider they already know.")
    ch = hbar(counts(non, "next_needs_handled", multi=True), WARM)
    if ch is not None:
        st.altair_chart(ch, width="stretch")

    st.subheader("3. Some already go around the app to reach their professional")
    st.write(f"{len(pro_direct)} of {len(df)} respondents have called the UC professional directly. When trust sits with a person, the relationship can move off the app.")

    st.subheader("4. In their own words")
    for i in ["S11", "S13", "S07", "S12"]:
        r = df[df["id"] == i]
        if not r.empty and r.iloc[0]["why_text"]:
            r = r.iloc[0]
            st.markdown(
                f'<div class="quote">“{r["why_text"]}”<div class="who">{i} · {r["services"]} · booked again within 3 months: {r["rebooked_within_3m"]}</div></div>',
                unsafe_allow_html=True,
            )

    st.info(
        "What this points to: satisfied customers of recurring services lose their way back to a professional they trusted, "
        "so the next booking goes to a familiar local provider or to the professional directly. "
        "This is the gap the \"My trusted pros\" MVP addresses."
    )

# ---------- all questions ----------
QUESTIONS = [
    ("About you", [
        ("city", "Which city do you live in?", "Pick one", False),
        ("age_group", "Your age group", "Pick one", False),
        ("who_books", "Who usually books home services in your household?", "Pick one", False),
        ("first_came", "How did you first come to use Urban Company?", "Pick one", False),
    ]),
    ("Your Urban Company bookings", [
        ("last_booking", "When was your most recent completed Urban Company booking?", "Pick one", False),
        ("services", "Which services have you booked on Urban Company in the last 6 months?", "Tick all that apply", True),
        ("total_bookings", "Roughly how many bookings have you made on Urban Company in total, ever?", "Pick one", False),
        ("rebooked_within_3m", "Have you ever booked another UC service within 3 months of a previous booking?", "Pick one", False),
        ("satisfaction", "Overall, how satisfied were you with your most recent UC booking? (1-5)", "Pick one", False),
    ]),
    ("When a need comes up", [
        ("first_action", "When your home needs a service, what do you usually do first?", "Pick one", False),
        ("decide_triggers", "How do you usually decide it's time to book a home service?", "Tick all that apply", True),
        ("next_needs_handled", "Since your last UC booking, how has your home handled other service needs?", "Tick all that apply", True),
    ]),
]

with tab_q:
    st.caption(f"Answers from the {len(df)} respondents who booked UC in the last 6 months. Options nobody chose are left out. Hover a bar for respondent IDs.")
    st.markdown(f"**Q0. Have you completed a booking on Urban Company in the last 6 months?** <span class='ids'>Pick one · answered by {len(df_all)} of {len(df_all)}</span>", unsafe_allow_html=True)
    st.markdown(f"- **Yes: {len(df)}** \n- **No: {len(df_all) - len(df)}** <span class='ids'>({' · '.join(df_all[df_all['booked_last_6m'] == 'No']['id'])}, survey ended here)</span>", unsafe_allow_html=True)
    qn = 1
    for section, qs in QUESTIONS:
        st.subheader(section)
        for col, text, kind, multi in qs:
            t = counts(df, col, multi)
            answered = (df[col] != "").sum()
            st.markdown(f"**Q{qn}. {text}** <span class='ids'>{kind} · answered by {answered} of {len(df)}</span>", unsafe_allow_html=True)
            left, right = st.columns([3, 2])
            ch = hbar(t)
            if ch is not None:
                left.altair_chart(ch, width="stretch")
            right.markdown("".join(f"<div class='opt'><b>{r.option}: {r['count']}</b><br><span class='ids'>{r.ids}</span></div>" for _, r in t.iterrows()), unsafe_allow_html=True)
            st.divider()
            qn += 1
    st.subheader("In your own words")
    st.markdown(f"**Q{qn}. In one line, why did you (or didn't you) book Urban Company again?** <span class='ids'>Free text · answered by {(df['why_text'] != '').sum()} of {len(df)}</span>", unsafe_allow_html=True)
    for _, r in df[df["why_text"] != ""].iterrows():
        st.markdown(f"- “{r['why_text']}” <span class='ids'>{r['id']}</span>", unsafe_allow_html=True)

# ---------- respondents ----------
with tab_people:
    f1, f2 = st.columns(2)
    status = f1.multiselect("Booked again within 3 months?", ["Yes", "No", "Not sure"], default=["Yes", "No", "Not sure"])
    cats = sorted({s for v in df["services"] for s in split(v)})
    cat = f2.multiselect("Service booked (any of)", cats)
    view = df[df["rebooked_within_3m"].isin(status)]
    if cat:
        view = view[view["services"].apply(lambda v: any(c in split(v) for c in cat))]
    st.caption(f"{len(view)} of {len(df)} respondents shown")
    show = view.rename(columns={
        "id": "ID", "services": "Services (last 6 months)", "total_bookings": "Total bookings",
        "rebooked_within_3m": "Booked again ≤3 months", "satisfaction": "Rating", "next_needs_handled": "Next needs handled by",
        "first_action": "First move", "city": "City", "why_text": "Why (own words)",
    })[["ID", "Services (last 6 months)", "Total bookings", "Booked again ≤3 months", "Rating", "Next needs handled by", "First move", "City", "Why (own words)"]]
    st.dataframe(show, hide_index=True, width="stretch")

# ---------- interviews ----------
with tab_int:
    st.write(
        "Short follow-up interviews (12 Dec 2026), written up from handwritten notes. Names removed."
    )
    INTERVIEWS = [
        ("R1 · Women's salon at home · about 14 UC bookings · booked again within 3 months",
         "A busy working mother who relies on UC monthly for home salon services, mostly waxing and facials. She keeps booking because of one beautician she trusts for punctuality and quality. When that beautician wasn't free on a busy Saturday evening, she moved the booking to Monday morning rather than accept someone new.",
         "So that I can get the same person instead of trying someone new.",
         "Would use: saved pros · Would skip: service passport"),
        ("R2 · Appliance servicing, AC, plumbing (outside the salon/cleaning segment) · 6 UC bookings in a year · did not book again within 3 months",
         "Books pre-summer AC servicing and pre-monsoon plumbing checks. Valued a technician who explained the issue transparently. Her bookings are spaced 4 to 6 months apart by need. During an urgent bathroom leak her regular technician wasn't free, so she took an auto-assigned top-rated professional.",
         "My bookings are spaced 4 to 6 months apart depending on the need.",
         "Would use: ratings and reviews · Would skip: pre-visit brief"),
        ("R3 · Home cleaning (bathroom and kitchen deep clean) · about 12 UC bookings in two years · booked again within 3 months",
         "Books deep cleaning before guests, festivals or when flatmates visit, and a bathroom deep clean every 2 to 3 months. Loved one crew lead who brought eco-friendly stain removers and took care with hard bathroom tiles.",
         "",
         "Would use: pre-visit brief, next-visit plan, ratings and reviews · Would skip: app-style screens, backup-pro plan"),
        ("R4 · Men's grooming at home (haircut, beard trim) and massage · about 12 UC bookings in a year · rebooks within a month",
         "Books a haircut and beard trim every 3 to 4 weeks and a stress-relief massage about once a month. Sticks with one stylist because he doesn't want to re-explain his exact fade preference. Before a cousin's wedding his regular stylist wasn't free, so he booked another highly rated stylist; the cut turned out great and he added that stylist to his trusted list too.",
         "",
         "Would use: next-visit plan, backup-pro plan · Would skip: sample bookings, app-style screens"),
        ("R5 · Home cleaning (full-home deep clean, kitchen) · 4 UC bookings in two years · did not book again within 3 months",
         "Books a full-home deep clean when moving flats or handing keys back to a landlord, so bookings are 6 to 11 months apart. Satisfied: the team removed hard-water balcony stains and kitchen oil stains. For a last-minute move-out clean his regular person wasn't free, so he picked someone by ratings and availability. Nothing went wrong; the need simply comes up rarely.",
         "",
         "Would use: ratings and reviews, service passport, next-visit plan · Would skip: backup-pro plan, free time slots"),
    ]
    for head, body, quote, concept in INTERVIEWS:
        with st.container(border=True):
            st.markdown(f"**{head}**")
            st.write(body)
            if quote:
                st.markdown(f'<div class="quote">“{quote}”</div>', unsafe_allow_html=True)
            st.caption(f"My trusted pros concept: {concept}")
    st.write(
        "**Read across:** in recurring services (salon, cleaning) people stay loyal to one professional and will wait for them; "
        "in urgent repairs, speed beats continuity. When the regular pro isn't free, a well-rated backup can become a second trusted pro (R4). Non-returners here (R2, R5) were satisfied; their need simply came up months later. That is why the MVP focuses on recurring services like salon and cleaning."
    )

# ---------- method ----------
with tab_method:
    st.markdown(
        f"""
- **Recruitment:** Google Form shared with friends, colleagues and contacts, 26 Nov to 7 Dec 2026. Contact only by email or social media; no phone numbers, addresses, invoices or screenshots collected.
- **Responses:** {len(df_all)} in total; {len(df)} had booked UC in the last 6 months and are analysed.
- **"Booked again within 3 months"** is the respondent's own recollection.
- **Limits:** small sample; {(df['city'] == 'Chennai').sum()} of {len(df)} are in Chennai, so city differences can't be tested; only {df['services'].str.contains('salon').sum()} booked women's salon; one respondent booked only InstaHelp, which the study's metric excludes (kept here for completeness).
- **Follow-up interviews:** 5 short interviews with friends and contacts, written up from handwritten notes: 3 returners and 2 satisfied non-returners. No women's salon non-returner was interviewed, so that group's story rests on this survey and on public reviews.
- **Public reviews** (separate source, see the discovery engine): among 657 reviews where nothing went wrong, about 11% show loyalty to a particular professional, 4.8x more often in women's salon.
"""
    )

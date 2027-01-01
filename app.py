from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data_prep import build_claims, load_rows

st.set_page_config(page_title="Executive Dashboard", page_icon="🛡️", layout="wide",
                   initial_sidebar_state="expanded")

NAVY, PURPLE, BLUE = "#121A3A", "#7C5CFC", "#3B82F6"
st.markdown("""<style>
header[data-testid="stHeader"]{height:0;background:transparent}
[data-testid="stDecoration"],[data-testid="stToolbar"] [data-testid="stAppDeployButton"]{display:none}
.block-container{padding:.5rem 1rem 0 1rem!important;max-width:100%}
[data-testid="stVerticalBlock"]{gap:.4rem}
[data-testid="stMarkdownContainer"]{margin-bottom:0!important}
[data-testid="stHorizontalBlock"]{gap:.5rem}
[data-testid="stSidebar"]{background:#121A3A;min-width:215px!important;max-width:215px!important}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label,[data-testid="stSidebar"] summary,[data-testid="stSidebar"] h3{color:#E8E9FF!important;font-size:.8rem}
[data-testid="stSidebarHeader"]{height:2rem;padding:.3rem}
[data-testid="stSidebar"] [data-testid="stExpander"] details{border-color:#2C376B}
[data-testid="stSidebar"] summary,[data-testid="stSidebar"] summary:hover{background:#1C2650!important}
[data-testid="stSidebar"] [data-baseweb="select"] *,[data-testid="stSidebar"] [data-testid="stMultiSelect"] input{color:#121A3A}
[data-testid="stSidebar"] [data-testid="stFileUploader"] button{color:#121A3A}
[data-testid="stSidebar"] [data-testid="stButton"] button{background:#7C5CFC;border:0;color:#fff;width:100%}
.title{display:flex;align-items:center;gap:10px}
.logo{background:linear-gradient(135deg,#7C5CFC,#3B82F6);border-radius:10px;width:36px;height:36px;display:flex;align-items:center;justify-content:center;font-size:19px}
.title b{font-size:1.15rem;color:#121A3A;line-height:1.15;display:block}
.title span{font-size:.72rem;color:#6B7093}
.kpi{border-radius:12px;padding:5px 11px;height:70px;box-shadow:0 2px 8px rgba(40,30,100,.08);display:flex;justify-content:space-between;gap:6px;overflow:hidden;white-space:nowrap}
.kpi .l{font-size:.68rem;font-weight:600;color:#4A4F75;line-height:1.1rem}
.kpi .v{font-size:1.28rem;font-weight:700;color:#121A3A;line-height:1.55rem}
.kpi .s{font-size:.62rem;color:#646A8E;line-height:.9rem}
.kpi .i{font-size:1.15rem;text-align:right}
.kpi .t{font-size:.62rem;font-weight:700;text-align:right;margin-top:8px;line-height:.85rem}
.good{color:#15803D}.bad{color:#C2410C}.flat{color:#4A4F75}
.st-key-c1,.st-key-c2,.st-key-c3,.st-key-c4{background:#fff;border-radius:12px;box-shadow:0 2px 8px rgba(40,30,100,.08);padding:4px 8px;gap:0!important}
.ct{font-size:.76rem;font-weight:700;color:#121A3A}
.ins{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}
.ins div{background:#fff;border-radius:10px;border-top:3px solid #7C5CFC;padding:4px 9px;font-size:.66rem;line-height:.9rem;color:#3A3F66;height:62px;overflow:hidden;box-shadow:0 2px 8px rgba(40,30,100,.08)}
.ins div b{display:block;font-size:.72rem;color:#121A3A}
.ins div.warn{border-top-color:#EA580C}
@media (min-width:1800px) and (min-height:880px){.block-container{zoom:1.3}}
</style>""", unsafe_allow_html=True)

DATA_DIR = Path(__file__).parent / "data"


@st.cache_data(show_spinner="Reading claim file (first load takes a moment)…")
def load(path, mtime):
    return build_claims(load_rows(path, path))


@st.cache_data(show_spinner=False)
def load_premium(file):
    p = pd.read_csv(file) if file.name.lower().endswith(".csv") else pd.read_excel(file)
    p.columns = [str(c).strip() for c in p.columns]
    return p


def inr(x):
    if pd.isna(x):
        return "—"
    if x >= 1e7:
        return f"₹{x / 1e7:,.2f} Cr"
    if x >= 1e5:
        return f"₹{x / 1e5:,.2f} L"
    return f"₹{x:,.0f}"


files = sorted(p for p in DATA_DIR.glob("*") if p.suffix.lower() in (".xlsb", ".xlsx", ".csv"))
if not files:
    st.error("Put the claim file (.xlsb, .xlsx or .csv) in the 'data' folder.")
    st.stop()
claims = load(str(files[0]), files[0].stat().st_mtime)

# ---------- sidebar ----------
FILTERS = {"region": "Region", "age_group": "Age Group", "plan": "Insurance Plan",
           "hospital": "Hospital", "disease": "Disease"}
months = sorted(claims["lodged"].dt.to_period("M").dropna().unique())
recent = [m for m in months if m >= pd.Period("2025-04", "M")]
periods = {"All reported claims": months, "FY 2025-26 (Apr–Jun)": recent}
periods.update({m.strftime("%b %Y"): [m] for m in reversed(recent)})
periods["Before Apr 2025"] = [m for m in months if m < pd.Period("2025-04", "M")]


def reset():
    for k in FILTERS:
        st.session_state[k] = []
    st.session_state["period"] = "All reported claims"


with st.sidebar:
    st.markdown("### 🛡️ Filters")
    st.button("↺ Reset Filters", on_click=reset)
    for key, label in FILTERS.items():
        with st.expander(label, expanded=False):
            st.multiselect(label, sorted(claims[key].dropna().unique()), key=key,
                           label_visibility="collapsed", placeholder="All")
    with st.expander("Premium data"):
        premium_file = st.file_uploader("Premium file", type=["csv", "xlsx"], label_visibility="collapsed")
        st.caption("Column 'Earned Premium' (one row per policy). Optional: 'RO Name', 'Product Name', 'Policy No.'")

# ---------- header ----------
h1, h2 = st.columns([3.6, 1])
h1.markdown('<div class="title"><div class="logo">🛡️</div><div><b>Executive Dashboard</b>'
            '<span>Health Insurance Performance Overview · West II Zone · claims reported up to June 2025</span>'
            '</div></div>', unsafe_allow_html=True)
period = h2.selectbox("Reporting period", list(periods), key="period", label_visibility="collapsed")

base = claims
for key in FILTERS:
    if st.session_state.get(key):
        base = base[base[key].isin(st.session_state[key])]
lodged_month = base["lodged"].dt.to_period("M")
df = base if period == "All reported claims" else base[lodged_month.isin(periods[period])]
if df.empty:
    st.warning("No claims match these filters. Use Reset Filters.")
    st.stop()

# ---------- metrics ----------
# Month-on-month compares complete months only (April 2025 onwards).
chosen = [m for m in periods[period] if m in recent]
cur = max(chosen) if chosen else None
prev = cur - 1 if cur is not None and cur - 1 in recent else None
cur_df = base[lodged_month == cur] if cur is not None else base.iloc[0:0]
prev_df = base[lodged_month == prev] if prev is not None else base.iloc[0:0]


def metrics(d):
    live = d[d["status"] != "Rejected / Closed"]
    return {"incurred": d["incurred"].sum(), "policies": d["policy"].nunique(),
            "avg": live["incurred"].mean(), "hospitals": d.loc[d["hospital"] != "Not Recorded", "hospital"].nunique(),
            "susp": d["suspicious"].mean() * 100 if len(d) else float("nan")}


m, a, b = metrics(df), metrics(cur_df), metrics(prev_df)


def trend(key, up_is_bad=None, points=False):
    if cur_df.empty or prev_df.empty or pd.isna(a[key]) or not b[key]:
        return ""
    change = a[key] - b[key] if points else (a[key] / b[key] - 1) * 100
    cls = "flat" if up_is_bad is None or abs(change) < .05 else ("bad" if (change > 0) == up_is_bad else "good")
    unit = " pts" if points else "%"
    return (f'<div class="t {cls}" title="Change between the two months, by lodge date">'
            f'{"▲" if change > 0 else "▼"} {abs(change):.1f}{unit}<br>{cur.strftime("%b")} vs {prev.strftime("%b")}</div>')


# Premium: only used when it can be filtered the same way as the claims.
premium, premium_note = None, "Premium data not in claim file"
if premium_file is not None:
    p = load_premium(premium_file)
    if "Earned Premium" not in p.columns:
        premium_note = "File needs 'Earned Premium' column"
    else:
        dims = {"region": "RO Name", "plan": "Product Name"}
        blocked = period != "All reported claims" or any(
            st.session_state.get(k) and dims.get(k) not in p.columns for k in FILTERS)
        if blocked:
            premium_note = "Not available for this filter"
        else:
            for k, col in dims.items():
                if st.session_state.get(k):
                    p = p[p[col].isin(st.session_state[k])]
            premium = pd.to_numeric(p["Earned Premium"], errors="coerce").sum() or None
            if premium:
                n_policies = p["Policy No."].nunique() if "Policy No." in p.columns else len(p)
                premium_note = f"{n_policies:,} premium policies"
icr = m["incurred"] / premium * 100 if premium else None


def card(col, label, value, sub, icon, bg, trend_html=""):
    col.markdown(f'<div class="kpi" style="background:{bg}"><div><div class="l">{label}</div><div class="v">{value}</div>'
                 f'<div class="s">{sub}</div></div><div><div class="i">{icon}</div>{trend_html}</div></div>',
                 unsafe_allow_html=True)


r = st.columns(4)
card(r[0], "Total Premium", inr(premium) if premium else "—", premium_note, "💰", "#EDE9FE")
card(r[1], "Total Claims Amount", inr(m["incurred"]), "Incurred: paid + outstanding", "🧾", "#E0ECFF", trend("incurred", True))
card(r[2], "Policies with Claims", f'{m["policies"]:,}', f"{len(df):,} unique claims", "📋", "#E3F7EC", trend("policies"))
card(r[3], "ICR", f"{icr:.1f}%" if icr else "—", "Incurred ÷ earned premium" if icr else premium_note, "📊", "#FFF0E0")
r = st.columns(4)
card(r[0], "Average Claim Amount", inr(m["avg"]), "Incurred, excl. rejected/closed", "🧮", "#E0ECFF", trend("avg", True))
card(r[1], "Total Hospitals", f'{m["hospitals"]:,}', "Distinct names in claims", "🏥", "#E3F7EC", trend("hospitals"))
card(r[2], "Avg Premium per Policy", inr(premium / n_policies) if premium else "—",
     "Earned premium ÷ policies" if premium else premium_note, "🏷️", "#EDE9FE")
card(r[3], "Suspicious Claims", f'{m["susp"]:.1f}%', f'{df["suspicious"].sum():,} potentially suspicious', "⚠️", "#FFE7E3",
     trend("susp", True, points=True))


# ---------- charts ----------
def style(fig, **kw):
    fig.update_layout(height=120, margin=dict(l=0, r=8, t=2, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(size=10, color=NAVY), **kw)
    return fig


def show(fig):
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def short(s, n=28):
    return s if len(s) <= n else s[:n - 1] + "…"


coded = df[df["disease"] != "Not coded"]
live = coded[coded["status"] != "Rejected / Closed"]
freq = coded["disease"].value_counts()
cost = live.groupby("disease")["incurred"].agg(["mean", "count"])
min_n = 20 if (cost["count"] >= 20).any() else 1
cost = cost[cost["count"] >= min_n].sort_values("mean", ascending=False)


def hbar(series, colour, text):
    s = series.iloc[::-1]
    fig = go.Figure(go.Bar(x=s.values, y=[short(i) for i in s.index], orientation="h", marker_color=colour,
                           text=[text(v) for v in s.values], textposition="outside", cliponaxis=False,
                           hovertext=s.index, textfont_size=9))
    return style(fig, xaxis=dict(visible=False, range=[0, s.max() * 1.22 if len(s) else 1]),
                 yaxis=dict(tickfont_size=9, automargin=True), bargap=.25)


c1, c2 = st.columns(2)
with c1.container(key="c1"):
    t, sel = st.columns([3, 1.4])
    t.markdown('<div class="ct">Disease Frequency · claims</div>', unsafe_allow_html=True)
    top = 10 if sel.toggle("Top 10", key="top10") else 5
    show(hbar(freq.head(top), PURPLE, lambda v: f"{v:,}"))
with c2.container(key="c2"):
    st.markdown(f'<div class="ct" style="height:24px">Disease Average Cost · per claim (min. {min_n} claims)</div>', unsafe_allow_html=True)
    show(hbar(cost["mean"].head(top), BLUE, inr))

c3, c4 = st.columns([1, 2])
with c3.container(key="c3"):
    st.markdown('<div class="ct">Claim Status</div>', unsafe_allow_html=True)
    status = df["status"].value_counts()
    colours = {"Approved": "#22A06B", "Pending": "#F59E0B", "Rejected / Closed": "#E5533D"}
    fig = go.Figure(go.Pie(labels=status.index, values=status.values, hole=.62, sort=False,
                           marker_colors=[colours[s] for s in status.index], textinfo="percent",
                           textposition="inside", insidetextorientation="horizontal"))
    show(style(fig, legend=dict(x=1, y=.5, yanchor="middle", font_size=9),
               annotations=[dict(text=f"<b>{len(df):,}</b><br>claims", showarrow=False, font_size=10)]))
with c4.container(key="c4"):
    st.markdown('<div class="ct">Hospital Analysis · top 5 by number of claims</div>', unsafe_allow_html=True)
    hosp = df[df["hospital"] != "Not Recorded"]
    hstats = hosp.groupby("hospital").agg(n=("claim_no", "size"))
    hstats["avg"] = hosp[hosp["status"] != "Rejected / Closed"].groupby("hospital")["incurred"].mean()
    h = hstats.sort_values("n", ascending=False).head(5).fillna(0)
    names = [short(i, 24) for i in h.index]
    fig = go.Figure([
        go.Bar(name="Total claims", x=names, y=h["n"], marker_color=PURPLE, offsetgroup="a",
               text=[f"{v:,}" for v in h["n"]], textposition="outside", cliponaxis=False),
        go.Bar(name="Average claim amount", x=names, y=h["avg"], marker_color="#93C5FD", offsetgroup="b",
               yaxis="y2", text=[inr(v) for v in h["avg"]], textposition="outside", cliponaxis=False)])
    show(style(fig, barmode="group", legend=dict(orientation="h", x=1, xanchor="right", y=1.2, font_size=9),
               yaxis=dict(visible=False, range=[0, max(h["n"].max(), 1) * 1.45]),
               yaxis2=dict(visible=False, overlaying="y", range=[0, max(h["avg"].max(), 1) * 1.45]),
               xaxis=dict(tickfont_size=9, tickangle=0)))

# ---------- insights ----------
if not cur_df.empty and not prev_df.empty:
    claim_trend = (f"{cur.strftime('%b')} vs {prev.strftime('%b')}: claims {len(prev_df):,} → {len(cur_df):,}; "
                   f"incurred {inr(b['incurred'])} → {inr(a['incurred'])}.")
else:
    claim_trend = "No comparable earlier month for this selection."
if icr:
    icr_text = (f"ICR is {icr:.1f}%: claims " + ("exceed" if icr > 100 else "use part of") + " earned premium.")
else:
    pend = df.loc[df["status"] == "Pending", "incurred"].sum()
    icr_text = f"ICR needs premium data. Outstanding liability is {inr(pend)} of {inr(m['incurred'])} incurred."
high = "; ".join(f"{short(i, 22)} {inr(v)}" for i, v in cost["mean"].head(2).items()) or "Not enough data."
enough = hstats[(hstats["n"] >= 20) & (hstats["avg"] > 2 * m["avg"])].sort_values("avg", ascending=False)
if len(enough):
    top_h = enough.iloc[0]
    hosp_text = (f"{len(enough)} hospital(s) with 20+ claims average over 2x overall. Highest: "
                 f"{short(enough.index[0], 22)}, {inr(top_h['avg'])}.")
else:
    hosp_text = "No hospital with 20+ claims averages over twice the overall figure."
flagged = df[df["suspicious"]]
susp_text = (f"{len(flagged):,} claims ({inr(flagged['incurred'].sum())} incurred) need review. Not confirmed fraud.")
items = [("📈 Claim Trend", claim_trend, ""), ("📊 ICR Performance", icr_text, ""),
         ("💊 High-Cost Diseases", high, ""), ("🏥 Hospital Insights", hosp_text, ""),
         ("🚩 Suspicious Claims", susp_text, "warn")]
st.markdown('<div class="ins">' + "".join(f'<div class="{c}"><b>{t}</b>{x}</div>' for t, x, c in items) + "</div>",
            unsafe_allow_html=True)

with st.expander("🔍 Potentially Suspicious claims: details and reasons (screening only, not confirmed fraud)"):
    table = flagged.sort_values("incurred", ascending=False)[
        ["claim_no", "policy", "hospital", "disease", "status", "claimed", "incurred", "reasons"]]
    table.columns = ["Claim No.", "Policy No.", "Hospital", "Disease", "Status", "Claimed ₹", "Incurred ₹", "Why flagged"]
    st.dataframe(table, hide_index=True, width="stretch", height=300)
    st.download_button("Download CSV", table.to_csv(index=False), "potentially_suspicious_claims.csv", "text/csv")

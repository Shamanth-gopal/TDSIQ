"""TDSIQ interactive demo.  Run:  streamlit run app/streamlit_app.py"""
from __future__ import annotations

import datetime as dt
import io
import sys
import tempfile
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tdsiq import RULE_VERSION, __version__  # noqa: E402
from tdsiq.checks import LAW_CODES  # noqa: E402
from tdsiq.config import Organisation, Settings  # noqa: E402
from tdsiq.evaluation import score  # noqa: E402
from tdsiq.matching import RETURN_CODES  # noqa: E402
from tdsiq.pipeline import THREE_WAY, run  # noqa: E402
from tdsiq.report import write_workbook  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
st.set_page_config(page_title="TDSIQ — Intelligent TDS Reconciliation", page_icon="📊", layout="wide")
st.markdown("<style>[data-testid='stMetricValue']{font-size:1.6rem;}"
            "[data-testid='stMetricLabel'] p{white-space:normal;}"
            "[data-testid='stMetricDelta']{font-size:0.8rem;}</style>", unsafe_allow_html=True)
st.markdown("""<style>
div[data-testid="stMetricValue"] {font-size: 1.4rem;}
.small {color:#5b6573;font-size:0.86rem}
.badge {display:inline-block;padding:2px 10px;border-radius:12px;background:#E2EFDA;color:#1e5b1e;font-weight:600;font-size:0.85rem}
</style>""", unsafe_allow_html=True)


def inr(x) -> str:
    """Indian digit grouping: 12,34,567."""
    x = float(x or 0)
    n = f"{abs(x):.0f}"
    if len(n) > 3:
        last3, rest = n[-3:], n[:-3]
        rest = ",".join([rest[max(0, i - 2):i] for i in range(len(rest), 0, -2)][::-1])
        n = rest + "," + last3
    return ("-₹" if x < 0 else "₹") + n


samples = {Organisation.load(p.parent).name: p.parent for p in sorted(SAMPLES.glob("*/org.json"), key=lambda p: "nimbus" not in p.parent.name)}

with st.sidebar:
    st.markdown("## TDSIQ")
    st.caption("Intelligent TDS Reconciliation · law vs books vs filed statements")
    with st.expander("Input templates"):
        st.caption("Fill these from your books and the TDS console, then upload them below.")
        for _f, _label, _help in (
            ("purchase_register_template.xlsx", "Purchase register", "One layout shared with GSTIQ, with TDS as per books."),
            ("tds_console_template.xlsx", "TDS console (returns and challans)", "Filed statement rows and challans, as the TDS console shows them."),
            ("vendor_master_template.xlsx", "Vendor master", "PAN, entity type, certificates and transporter declarations."),
        ):
            _tpl = ROOT / "templates" / _f
            if _tpl.exists():
                st.download_button(_label, _tpl.read_bytes(), file_name=_f, help=_help, width="stretch", key=f"tpl-{_f}",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    choice = st.radio("Organisation", list(samples) + ["Your own files (upload)"], index=0)
    uploaded = choice.endswith("(upload)")
    if not uploaded:
        folder = samples[choice]
        org = Organisation.load(folder)
        inputs = dict(b=org.path(org.books), c=org.path(org.console), vm=org.path(org.vendor_master),
                      lm=org.path(org.ledger_master), key=folder / "answer_key.xlsx")
        st.caption(f"TAN {org.tan} · synthetic data")
    else:
        name = st.text_input("Organisation name", "My organisation")
        tan = st.text_input("TAN", "").strip().upper()
        b_up = st.file_uploader("Purchase register with TDS as per books (template layout)", type=["xlsx", "csv"])
        c_up = st.file_uploader("TDS console extract (template layout)", type=["xlsx"])
        vm_up = st.file_uploader("Vendor master (template layout)", type=["csv", "xlsx"])
        lm_up = st.file_uploader("Ledger master (optional: expense head → TDS nature)", type=["csv", "xlsx"])
        org = Organisation(org_id="upload-" + (tan or name).lower().replace(" ", "-"), name=name, tan=tan)
        tmp = Path(tempfile.gettempdir()) / "tdsiq_uploads" / org.org_id
        tmp.mkdir(parents=True, exist_ok=True)

        def save(f, stem):
            if f is None:
                return None
            p = tmp / (stem + Path(f.name).suffix)
            p.write_bytes(f.getvalue())
            return p
        inputs = dict(b=save(b_up, "books"), c=save(c_up, "tds_console"), vm=save(vm_up, "vendor_master"),
                      lm=save(lm_up, "ledger_master"), key=None)
    with st.expander("Settings"):
        cutoff = st.date_input("Interest worked out to", org.settings.interest_cutoff)
        q194 = st.checkbox("Buyer's prior-year turnover above ₹10 crore (194Q applies)", value=org.turnover_above_10cr)
        org.settings = Settings(**{**org.settings.__dict__, "interest_cutoff": cutoff})
        org.turnover_above_10cr = q194
    ready = bool(inputs["b"])
    go = st.button("Run reconciliation", type="primary", width="stretch", disabled=not ready)
    st.markdown(f"<div class='small'>Engine {__version__} · rules {RULE_VERSION}</div>", unsafe_allow_html=True)

state_key = f"res-{org.org_id}-{org.settings.interest_cutoff}-{org.turnover_above_10cr}"
if go or (state_key not in st.session_state and not uploaded):
    with st.spinner("Recomputing TDS, matching statements and checking challans…"):
        try:
            st.session_state[state_key] = run(inputs["b"], inputs["c"], inputs["vm"], inputs["lm"], org)
        except ValueError as e:
            st.error(str(e))
            st.stop()

st.title("TDSIQ — Intelligent TDS Reconciliation")
res = st.session_state.get(state_key)
if res is None:
    st.info("Upload a purchase register with TDS as per books, the TDS console extract and the vendor master in the sidebar, "
            "then run the reconciliation. Or pick one of the two synthetic organisations to see a full run.")
    st.stop()

d, t = res.detail.copy(), res.totals
for _c in ("TDS as per Return", "TDS Deposited per Return"):
    d[_c] = pd.to_numeric(d[_c], errors="coerce").astype("Int64")
st.markdown(f"**{res.org.name}** · filed statements: {', '.join(res.filed) or 'none'} · run `{res.run_id}` · "
            f"<span class='small'>{res.run_at}</span>", unsafe_allow_html=True)
for rep in res.ingest:
    for issue in rep.issues:
        st.error(issue)

c = st.columns(3)
c[0].metric("TDS as per law", inr(t["law"]))
c[1].metric("TDS as per books", inr(t["books"]), inr(t["books"] - t["law"]) + " vs law", delta_color="off")
c[2].metric("Filed statements", inr(t["return"]), inr(t["return"] - t["books_filed"]) + " vs books", delta_color="off")
c = st.columns(3)
c[0].metric("Challans", inr(t["challans"]), inr(t["challans"] - t["books"]) + " vs books", delta_color="off")
c[1].metric("Short deduction", inr(t["short"]))
c[2].metric("Interest (indicative)", inr(t["late_interest"] + t["short_deposit_interest"] + t["short_deduction_interest"]))

sc = None
if inputs.get("key") and Path(inputs["key"]).exists():
    sc = score(res, inputs["key"])
    st.markdown(f"<span class='badge'>Answer key: {sc.correct}/{sc.expected} checks correct ({sc.accuracy:.1%})</span>",
                unsafe_allow_html=True)

buf = io.BytesIO()
write_workbook(res, buf)
st.download_button("Download reconciliation workbook (7 tabs, formula-driven Summary)", buf.getvalue(),
                   file_name=f"TDSIQ_{res.org.org_id}_{res.run_id}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

tabs = st.tabs(["Overview", "Three-way detail", "Exceptions", "Challans", "Vendors", "Data & assumptions", "Answer key"])

# ------------------------------------------------------------------ Overview
with tabs[0]:
    q = res.quarter_section.groupby("Quarter")[["TDS as per Law", "TDS as per Books", "TDS as per Return"]].sum(min_count=1).reset_index()
    long = q.melt(id_vars="Quarter", var_name="Source", value_name="₹").dropna()
    left, right = st.columns([3, 2])
    with left:
        st.markdown("##### TDS by quarter: law, books and filed statements")
        st.altair_chart(alt.Chart(long).mark_bar().encode(
            x=alt.X("Quarter:N", title=None), xOffset=alt.XOffset("Source:N", sort=["TDS as per Law", "TDS as per Books", "TDS as per Return"]),
            y=alt.Y("₹:Q", axis=alt.Axis(format="~s")),
            color=alt.Color("Source:N", sort=["TDS as per Law", "TDS as per Books", "TDS as per Return"],
                            scale=alt.Scale(range=["#1F3864", "#8EA9DB", "#2E7D32"]), legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Quarter", "Source", alt.Tooltip("₹:Q", format=",.0f")]).properties(height=320), width="stretch")
    with right:
        st.markdown("##### Exceptions by cause (₹ impact)")
        ex = res.exceptions.copy()
        ex["₹"] = ex["diff"].abs().fillna(0) + ex["interest"].fillna(0)
        agg = ex.groupby(["layer", "code"])["₹"].sum().reset_index()
        st.altair_chart(alt.Chart(agg).mark_bar().encode(
            y=alt.Y("code:N", sort="-x", title=None), x=alt.X("₹:Q", axis=alt.Axis(format="~s")),
            color=alt.Color("layer:N", scale=alt.Scale(domain=["Law vs Books", "Books vs Return", "Challan"],
                                                       range=["#C0504D", "#E39B2E", "#5B6573"]), legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["layer", "code", alt.Tooltip("₹:Q", format=",.0f")]).properties(height=320), width="stretch")
    st.markdown("##### Three-way result")
    mix = d["Three-Way Result"].value_counts().reindex(THREE_WAY).dropna().reset_index()
    mix.columns = ["Result", "Bills"]
    st.altair_chart(alt.Chart(mix).mark_bar(color="#1F3864").encode(
        y=alt.Y("Result:N", sort=THREE_WAY, title=None), x="Bills:Q", tooltip=["Result", "Bills"]).properties(height=240), width="stretch")
    top = res.exceptions.assign(impact=res.exceptions["diff"].abs() + res.exceptions["interest"]).nlargest(3, "impact")
    st.markdown("##### Biggest issues")
    for _, e in top.iterrows():
        st.markdown(f"- **{e['code']}** · {e['ref']} · {inr(abs(e['diff']))} — {e['expl']}")

# ------------------------------------------------------------------ Detail
with tabs[1]:
    f1, f2, f3, f4 = st.columns(4)
    res_f = f1.multiselect("Three-way result", [x for x in THREE_WAY if x in set(d["Three-Way Result"])])
    q_f = f2.multiselect("Quarter", sorted(d["Quarter"].dropna().unique()))
    only_ex = f3.toggle("Exceptions only", value=False)
    srch = f4.text_input("Search vendor / document")
    v = d
    if res_f:
        v = v[v["Three-Way Result"].isin(res_f)]
    if q_f:
        v = v[v["Quarter"].isin(q_f)]
    if only_ex:
        v = v[(v["Law vs Books Exception"] != "") | (v["Books vs Return Exception"] != "") | v["Three-Way Result"].str.contains("Deposit")]
    if srch:
        v = v[v["Vendor Name"].str.contains(srch, case=False) | v["Doc No"].str.contains(srch, case=False)]
    compact = ["Doc No", "Posting Date", "Vendor Name", "Taxable Value", "TDS as per Law", "TDS as per Books", "TDS as per Return",
               "Three-Way Result", "Law vs Books Exception", "Books vs Return Exception"]
    show_all = st.toggle("Show all columns", value=False)
    st.caption(f"{len(v)} of {len(d)} rows. Select a row to see its evidence.")
    ev = st.dataframe(v if show_all else v[compact], hide_index=True, width="stretch", height=min(440, 40 + 35 * max(len(v), 1)),
                      on_select="rerun", selection_mode="single-row")
    sel = ev.selection.rows if ev and hasattr(ev, "selection") else []
    if sel:
        r = d.loc[v.index[sel[0]]]
        with st.container(border=True):
            st.markdown(f"**{r['Vendor Name']}** · {r['Doc No']} · {r['Quarter']} · **{r['Three-Way Result']}**")
            a, b, cc = st.columns(3)
            a.markdown(f"**Law:** {inr(r['TDS as per Law'])}  \n{r['Correct Section'] or '—'} · code {r['Correct Payment Code'] or '—'} · "
                       f"base {inr(r['Correct TDS Base'])} @ {r['Correct Rate %']:g}%  \n<span class='small'>Classified by {r['Classified By']}</span>",
                       unsafe_allow_html=True)
            b.markdown(f"**Books:** {inr(r['TDS as per Books'])}  \n{r['Law vs Books']}  \n{r['Law vs Books Exception'] or ''}")
            ret = "not filed yet" if pd.isna(r["TDS as per Return"]) else inr(r["TDS as per Return"])
            cc.markdown(f"**Return:** {ret}  \n{r['Books vs Return']}  \n{r['Match Basis'] or ''}")
            st.markdown(f"**Why:** {r['Explanation']}")
            if r["Action"]:
                st.markdown(f"**Action:** {r['Action']}")
            st.caption(f"Source: {r['Source Row']}")

# ------------------------------------------------------------------ Exceptions
with tabs[2]:
    lay = st.segmented_control("Layer", ["All", "Law vs Books", "Books vs Return", "Challan"], default="All")
    ex = res.exceptions if lay in (None, "All") else res.exceptions[res.exceptions["layer"] == lay]
    st.dataframe(ex.rename(columns={"layer": "Layer", "code": "Exception", "ref": "Reference", "vendor": "Vendor", "quarter": "Quarter",
                                    "law": "Law", "books": "Books", "ret": "Return", "diff": "Difference", "interest": "Interest",
                                    "expl": "What is wrong", "fix": "Fix", "where": "Where to fix"}),
                 hide_index=True, width="stretch",
                 column_config={"What is wrong": st.column_config.TextColumn(width="large"), "Fix": st.column_config.TextColumn(width="large")})
    with st.expander("Exception codes"):
        st.dataframe(pd.DataFrame([{"Layer": "Law vs Books", "Code": k, "Meaning": v} for k, v in LAW_CODES.items()]
                                  + [{"Layer": "Books vs Return", "Code": k, "Meaning": v} for k, v in RETURN_CODES.items()]),
                     hide_index=True, width="stretch")

with tabs[3]:
    a, b, cc = st.columns(3)
    a.metric("Late-deposit interest", inr(t["late_interest"]))
    b.metric("Short deposit", inr(max(t["books"] - t["challans"], 0)))
    cc.metric("Short-deposit interest", inr(t["short_deposit_interest"]))
    st.dataframe(res.challans, hide_index=True, width="stretch")
with tabs[4]:
    st.dataframe(res.vendors, hide_index=True, width="stretch")

with tabs[5]:
    for rep in res.ingest:
        st.markdown(f"**{rep.summary()}**")
        for n in rep.notes:
            st.caption(n)
        for i in rep.issues:
            st.warning(i)
    st.markdown("##### Assumptions and judgement calls")
    for a_ in res.assumptions:
        st.markdown(f"- {a_}")

with tabs[6]:
    if sc:
        st.markdown(f"The synthetic sample ships with an answer key built by the data generator, independently of the engine. "
                    f"The engine passes **{sc.correct} of {sc.expected}** checks: TDS as per law, both exception layers and the "
                    f"three-way result for every bill, plus challan exceptions and headline totals.")
        if len(sc.misses):
            st.dataframe(sc.misses, hide_index=True, width="stretch")
        else:
            st.success("Every planted case is found.")
    else:
        st.info("Answer keys exist only for the synthetic samples.")

st.divider()
st.caption("Screening tool on synthetic data, not a legal opinion. Rules are versioned and must be checked against the Income-tax Act, "
           "the rules and notifications for the period. Interest is indicative.")

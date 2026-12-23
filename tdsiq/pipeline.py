"""Run the three-way reconciliation end to end."""
from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import RULE_VERSION, __version__
from .challans import challan_recon, months_incl, rnd
from .checks import classify
from .config import Organisation
from .law import compute_law
from .matching import books_entries, match_returns, quarter_of
from .readers import read_books, read_console, read_ledger_master, read_vendor_master

THREE_WAY = ["All three agree", "Law vs books exception", "Books vs return exception", "Deposit short",
             "Law vs books + books vs return exception", "Not filed: law and books agree", "Not filed: law vs books exception",
             "Not in books"]


@dataclass
class Result:
    org: Organisation
    detail: pd.DataFrame
    exceptions: pd.DataFrame
    challans: pd.DataFrame
    vendors: pd.DataFrame
    quarter_section: pd.DataFrame
    totals: dict
    filed: list
    ingest: list
    assumptions: list
    run_id: str
    run_at: str = field(default_factory=lambda: dt.datetime.now().strftime("%d-%b-%Y %H:%M"))


def _hash(*paths) -> str:
    h = hashlib.sha256(RULE_VERSION.encode())
    for p in paths:
        if p:
            h.update(Path(p).read_bytes())
    return h.hexdigest()[:10]


def three_way(lb_bad: bool, ret_status: str, filed: bool) -> str:
    if not filed:
        return "Not filed: law vs books exception" if lb_bad else "Not filed: law and books agree"
    br, dep = ret_status == "Mismatch", ret_status == "Deposit short"
    if lb_bad and br:
        return "Law vs books + books vs return exception"
    if lb_bad:
        return "Law vs books exception"
    if br:
        return "Books vs return exception"
    if dep:
        return "Deposit short"
    return "All three agree"


def run(books_path, console_path=None, vendor_master_path=None, ledger_master_path=None, org: Organisation | None = None) -> Result:
    if org is None:
        org = Organisation(org_id="adhoc", name="Uploaded organisation")
    s = org.settings
    ingest, assumptions = [], []
    books, rep = read_books(books_path)
    ingest.append(rep)
    if vendor_master_path:
        vendors, rep = read_vendor_master(vendor_master_path)
        ingest.append(rep)
    else:
        vendors = pd.DataFrame(columns=["vendor_code", "vendor_name", "pan", "pan_valid", "entity_type", "nature", "notes", "ldc", "transporter", "tds_nature"])
        assumptions.append("No vendor master: entity type taken from the PAN only; no certificates or transporter declarations applied.")
    ledger = None
    if ledger_master_path:
        ledger, rep = read_ledger_master(ledger_master_path)
        ingest.append(rep)
    if books.empty:
        problems = [str(i) for rep in ingest for i in (rep.issues if isinstance(rep.issues, list) else [rep.issues]) if i]
        raise ValueError("; ".join(problems) or "No bills read from the purchase register")

    d = compute_law(books, vendors, ledger, org)
    d["quarter"] = d["posting_date"].map(quarter_of)
    lb = d.apply(classify, axis=1, result_type="expand")
    d["lb_code"], d["lb_expl"], d["lb_fix"] = lb[0], lb[1], lb[2]
    d["lb_interest"] = [rnd(max(l - b, 0) * s.short_deduction_rate / 100 * months_incl(p, s.interest_cutoff)) if c else 0
                        for l, b, p, c in zip(d["law_tds"], d["bk_tds"], d["posting_date"], d["lb_code"])]

    filed, deductees, matches, extras = [], pd.DataFrame(), {}, []
    ch_df, ch_ex = pd.DataFrame(), []
    if console_path:
        con, rep = read_console(console_path)
        ingest.append(rep)
        filed, deductees = con["filed_quarters"], con["deductees"]
        matches, extras = match_returns(d, deductees, filed, s.quarter_match_window_days)
        ch_df, ch_ex = challan_recon(d, con["challans"], deductees, matches, filed, s)
    else:
        assumptions.append("No TDS console file: books vs return and challan layers were not run.")
    entries = set(books_entries(d, filed).index) if filed else set()

    rows, exc = [], []
    for i, r in d.iterrows():
        filed_q = r["quarter"] in filed
        m = matches.get(i)
        rrow = deductees.loc[m["row"]] if m and m["row"] is not None else None
        if not filed_q:
            rstat = f"Not filed ({r['quarter']})"
        elif i not in entries:
            rstat = "Not reportable"
        elif m["code"]:
            rstat = "Mismatch"
        elif m["deposit_short"]:
            rstat = "Deposit short"
        else:
            rstat = "Matched"
        lb_bad = bool(r["lb_code"])
        diff = r["law_tds"] - r["bk_tds"]
        lstat = "Agrees" if not lb_bad else ("Short deduction" if diff > 0 else ("Excess deduction" if diff < 0 else "Mismatch"))
        expl = [x for x in (r["lb_expl"], m["expl"] if m else "") if x]
        if rstat == "Deposit short":
            expl.append(f"Statement reports {rrow['tds']:,.0f} but only {rrow['deposited']:,.0f} is tagged as deposited (challan {rrow['challan_sr']} short).")
        act = [x for x in (r["lb_fix"], m["fix"] if m else "") if x]
        if rstat == "Deposit short":
            act.append("Deposit the challan shortfall with interest and re-tag the row.")
        rows.append({
            "Doc No": r["doc_no"], "Posting Date": r["posting_date"], "Quarter": r["quarter"], "Vendor Name": r["vendor_name"],
            "PAN (Books)": r["pan"], "Taxable Value": r["taxable"], "TDS as per Law": int(r["law_tds"]), "TDS as per Books": int(round(r["bk_tds"])),
            "TDS as per Return": (int(rrow["tds"]) if rrow is not None else (0 if filed_q else None)),
            "TDS Deposited per Return": (int(rrow["deposited"]) if rrow is not None else (0 if filed_q else None)),
            "Law vs Books": lstat, "Books vs Return": rstat, "Three-Way Result": three_way(lb_bad, rstat, filed_q),
            "Law vs Books Exception": r["lb_code"], "Books vs Return Exception": m["code"] if m else "",
            "Correct Section": "-" if r["is_dup"] else r["law_section"], "Correct Payment Code": r["law_code"],
            "Correct TDS Base": r["law_base"], "Correct Rate %": r["law_rate"], "PAN (Return)": rrow["pan"] if rrow is not None else "",
            "Payment Code (Return)": rrow["code"] if rrow is not None else "", "Match Basis": m["basis"] if m else "",
            "Explanation": " ".join(expl) if expl else r["note"], "Action": " ".join(act),
            "Classified By": r["class_source"], "Source Row": f"{r['src_sheet']}!{r['src_row']}",
        })
        if lb_bad:
            exc.append(dict(layer="Law vs Books", code=r["lb_code"], ref=r["doc_no"], vendor=r["vendor_name"], quarter=r["quarter"],
                            law=int(r["law_tds"]), books=int(r["bk_tds"]), ret=rows[-1]["TDS as per Return"], diff=int(diff),
                            interest=r["lb_interest"], expl=r["lb_expl"], fix=r["lb_fix"],
                            where="Books + challan" + (" + correction statement" if filed_q else " + next statement")))
        if m and m["code"]:
            exc.append(dict(layer="Books vs Return", code=m["code"], ref=r["doc_no"], vendor=r["vendor_name"], quarter=r["quarter"],
                            law=int(r["law_tds"]), books=int(r["bk_tds"]), ret=rows[-1]["TDS as per Return"],
                            diff=int((rows[-1]["TDS as per Return"] or 0) - r["bk_tds"]), interest=0, expl=m["expl"], fix=m["fix"],
                            where="Correction statement"))
    for x in extras:
        rr = deductees.loc[x["row"]]
        rows.append({"Doc No": "Not in books", "Posting Date": rr["date"], "Quarter": rr["quarter"], "Vendor Name": rr["name"],
                     "PAN (Books)": "", "Taxable Value": 0, "TDS as per Law": 0, "TDS as per Books": 0, "TDS as per Return": int(rr["tds"]),
                     "TDS Deposited per Return": int(rr["deposited"]), "Law vs Books": "-", "Books vs Return": "Mismatch",
                     "Three-Way Result": "Not in books", "Law vs Books Exception": "", "Books vs Return Exception": "EXTRA-RETURN",
                     "Correct Section": "", "Correct Payment Code": "", "Correct TDS Base": 0, "Correct Rate %": 0,
                     "PAN (Return)": rr["pan"], "Payment Code (Return)": rr["code"], "Match Basis": "No books entry",
                     "Explanation": x["expl"], "Action": x["fix"], "Classified By": "", "Source Row": f"Deductee Details!{rr['src_row']}"})
        exc.append(dict(layer="Books vs Return", code="EXTRA-RETURN", ref=f"Statement {rr['quarter']} row {rr['sr']}", vendor=rr["name"],
                        quarter=rr["quarter"], law=0, books=0, ret=int(rr["tds"]), diff=int(rr["tds"]), interest=0,
                        expl=x["expl"], fix=x["fix"], where="Correction statement"))
    exc += ch_ex
    detail = pd.DataFrame(rows)
    exceptions = pd.DataFrame(exc, columns=["layer", "code", "ref", "vendor", "quarter", "law", "books", "ret", "diff", "interest", "expl", "fix", "where"])
    order = {"Law vs Books": 0, "Books vs Return": 1, "Challan": 2}
    exceptions = exceptions.sort_values(["layer", "ref"], key=lambda c: c.map(order) if c.name == "layer" else c, kind="stable").reset_index(drop=True)

    # vendor recon
    v_rows = []
    for name, g in d.groupby("vendor_name", sort=False):
        pans = set(deductees[deductees["name"] == name]["pan"]) if len(deductees) else set()
        pan = g["pan_law"].iloc[0] or g["pan"].iloc[0]
        v_rows.append({"Vendor Name": name, "PAN": pan, "Section": next((x for x in g["law_section"] if x), ""),
                       "TDS as per Law": int(g["law_tds"].sum()), "TDS as per Books": int(g["bk_tds"].sum()),
                       "Books - Filed Quarters": int(g[g["quarter"].isin(filed)]["bk_tds"].sum()),
                       "Return - Filed Quarters": int(deductees[deductees["name"] == name]["tds"].sum()) if len(deductees) else 0,
                       "PAN Differs in Return": "Yes" if pans - {pan} else "No"})
    vendors_df = pd.DataFrame(v_rows)
    vendors_df["Books - Law"] = vendors_df["TDS as per Books"] - vendors_df["TDS as per Law"]
    vendors_df["Return - Books"] = vendors_df["Return - Filed Quarters"] - vendors_df["Books - Filed Quarters"]

    # quarter x payment code (books by the code the books used, return by the code reported)
    agg = {}
    for _, r in d.iterrows():
        if r["law_tds"]:
            agg.setdefault((r["quarter"], r["law_code"]), [0, 0, 0, 0])[0] += int(r["law_tds"])
        if r["bk_tds"]:
            agg.setdefault((r["quarter"], r["bk_code"]), [0, 0, 0, 0])[1] += int(r["bk_tds"])
    for _, x in deductees.iterrows() if len(deductees) else []:
        if x["tds"]:
            a = agg.setdefault((x["quarter"], x["code"]), [0, 0, 0, 0])
            a[2] += int(x["tds"])
            a[3] += int(x["deposited"])
    qs = pd.DataFrame([{"Quarter": q, "Payment Code": c, "TDS as per Law": a[0], "TDS as per Books": a[1],
                        "TDS as per Return": a[2] if q in filed else None, "Deposited per Return": a[3] if q in filed else None}
                       for (q, c), a in sorted(agg.items())])

    totals = {
        "law": int(d["law_tds"].sum()), "books": int(d["bk_tds"].sum()),
        "books_filed": int(d[d["quarter"].isin(filed)]["bk_tds"].sum()),
        "return": int(deductees["tds"].sum()) if len(deductees) else 0,
        "return_deposited": int(deductees["deposited"].sum()) if len(deductees) else 0,
        "challans": int(ch_df["deposited"].sum()) if len(ch_df) else 0,
        "short": int(sum(max(a - b, 0) for a, b in zip(d["law_tds"], d["bk_tds"]))),
        "excess": int(sum(max(b - a, 0) for a, b in zip(d["law_tds"], d["bk_tds"]))),
        "late_interest": int(ch_df["late_interest"].sum()) if len(ch_df) else 0,
        "short_deposit_interest": int(ch_df["short_interest"].sum()) if len(ch_df) else 0,
        "short_deduction_interest": int(d["lb_interest"].sum()),
    }
    by_src = d["class_source"].str.startswith("keyword").sum()
    if by_src:
        assumptions.append(f"{by_src} bills were mapped to a TDS section from keywords in the expense description; "
                           "add their expense heads to a ledger master to fix the mapping.")
    assumptions += [
        f"Rules {RULE_VERSION} (Income-tax Act, 2025, Section 393; rates and thresholds for Tax Year 2026-27). Check payment codes against notified codes.",
        "The posting date is treated as the date of credit; yearly totals start at zero on 1 April.",
        "TDS base excludes GST shown separately on the invoice. TDS is rounded to the nearest rupee per bill, half up.",
        f"194Q {'applies' if org.turnover_above_10cr else 'does not apply'}: buyer's prior-year turnover "
        f"{'above' if org.turnover_above_10cr else 'not above'} Rs 10 crore.",
        f"Filed statements: {', '.join(filed) if filed else 'none'}. Bills in other quarters are checked against law only.",
        f"Interest is indicative to {s.interest_cutoff:%d-%b-%Y}: late or short deposit at {s.late_deposit_rate:g}% and short deduction "
        f"at {s.short_deduction_rate:g}% per month or part, counted by calendar month.",
        "Photography, design and similar commissioned work are treated as 194C contract work, not 194J professional fees "
        "(they are not notified professions). Change the ledger master to take the other view.",
    ]
    for rep in ingest:
        assumptions += rep.notes
    return Result(org=org, detail=detail, exceptions=exceptions, challans=ch_df, vendors=vendors_df, quarter_section=qs,
                  totals=totals, filed=filed, ingest=ingest, assumptions=assumptions,
                  run_id=_hash(books_path, console_path, vendor_master_path, ledger_master_path))


def run_org(folder) -> Result:
    org = Organisation.load(folder)
    return run(org.path(org.books), org.path(org.console), org.path(org.vendor_master), org.path(org.ledger_master), org)

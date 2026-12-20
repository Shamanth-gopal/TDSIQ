"""The reconciliation workbook. The Summary tab is all formulas pointing at the detail tabs, with a
block of TRUE/FALSE checks that prove the tabs tie to each other."""
from __future__ import annotations

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import RULE_VERSION, __version__

HF, HB = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
RED, AMBER, BOLD = PatternFill("solid", fgColor="FDE2E1"), PatternFill("solid", fgColor="FFF4CE"), Font(bold=True)
INR, DT = '#,##0;(#,##0);"-"', "dd-mmm-yyyy"

EXC_HEAD = ["Layer", "Exception Code", "Reference", "Vendor", "Quarter", "TDS as per Law", "TDS as per Books", "TDS as per Return",
            "Difference", "Interest (indicative)", "What is wrong", "Fix", "Where to fix"]
CH_HEAD = ["Challan Serial No", "Tax Period", "Payment Code", "Section", "TDS as per Books", "Deposited", "Short / (Excess) Deposit",
           "TDS Reported Against Challan", "Consumed in Statements", "Balance Available", "Due Date", "Deposit Date", "Months Late",
           "Interest on Late Deposit", "Interest on Short Deposit", "Issues"]


def _sheet(wb, title, header, rows, money=(), dates=(), widths=None, wrap=False):
    ws = wb.create_sheet(title)
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = HF, HB
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(list(r))
    for i, h in enumerate(header, 1):
        L = get_column_letter(i)
        for c in ws[L][1:]:
            if h in money:
                c.number_format = INR
            elif h in dates:
                c.number_format = DT
            if wrap:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[L].width = (widths or {}).get(h, max(11, min(36, len(h) + 2)))
    ws.freeze_panes = "B2"
    ws.row_dimensions[1].height = 32
    return ws


def _total(ws, cols):
    n = ws.max_row
    row = [""] * ws.max_column
    row[0] = "Total"
    for c in cols:
        L = get_column_letter(c)
        row[c - 1] = f"=SUM({L}2:{L}{n})"
    ws.append(row)
    for c in ws[ws.max_row]:
        c.font = BOLD
        if c.column in cols:
            c.number_format = INR
    return ws.max_row


def write_workbook(res, path) -> str:
    wb = Workbook()
    wb.remove(wb.active)
    d = res.detail
    money = ("Taxable Value", "TDS as per Law", "TDS as per Books", "TDS as per Return", "TDS Deposited per Return", "Correct TDS Base")
    tw = _sheet(wb, "Three-Way Recon", list(d.columns), d.itertuples(index=False), money, ("Posting Date",),
                {"Vendor Name": 32, "Three-Way Result": 30, "Law vs Books Exception": 26, "Books vs Return Exception": 24,
                 "Explanation": 80, "Action": 60, "Match Basis": 30, "Classified By": 26, "Books vs Return": 16})
    nT = tw.max_row
    tT = _total(tw, [list(d.columns).index(c) + 1 for c in ("Taxable Value", "TDS as per Law", "TDS as per Books", "TDS as per Return", "TDS Deposited per Return")])
    for row in tw.iter_rows(min_row=2, max_row=nT):
        if row[13].value or row[14].value:
            for c in row:
                c.fill = RED
        elif "Deposit" in str(row[12].value):
            for c in row:
                c.fill = AMBER
    ex = res.exceptions
    es = _sheet(wb, "Exceptions", EXC_HEAD, ex.itertuples(index=False),
                ("TDS as per Law", "TDS as per Books", "TDS as per Return", "Difference", "Interest (indicative)"), (),
                {"Exception Code": 26, "Reference": 26, "Vendor": 30, "What is wrong": 70, "Fix": 55, "Where to fix": 24}, wrap=True)
    nE = es.max_row
    ch = res.challans
    cs = _sheet(wb, "Challan Recon", CH_HEAD, ch.itertuples(index=False) if len(ch) else [],
                ("TDS as per Books", "Deposited", "Short / (Excess) Deposit", "TDS Reported Against Challan", "Consumed in Statements",
                 "Balance Available", "Interest on Late Deposit", "Interest on Short Deposit"), ("Due Date", "Deposit Date"), {"Issues": 40})
    tC = _total(cs, [5, 6, 7, 8, 9, 10, 14, 15])
    v = res.vendors
    vs = _sheet(wb, "Vendor Recon", list(v.columns), v.itertuples(index=False),
                ("TDS as per Law", "TDS as per Books", "Books - Filed Quarters", "Return - Filed Quarters", "Books - Law", "Return - Books"), (),
                {"Vendor Name": 40})
    tV = _total(vs, [4, 5, 6, 7, 9, 10])
    q = res.quarter_section
    qs = _sheet(wb, "Quarter-Section Summary", list(q.columns) + ["Books - Law", "Return - Books"],
                [list(r) + [f"=D{i}-C{i}", f'=IF(E{i}="","",E{i}-D{i})'] for i, r in enumerate(q.itertuples(index=False), 2)],
                ("TDS as per Law", "TDS as per Books", "TDS as per Return", "Deposited per Return", "Books - Law", "Return - Books"))
    tQ = _total(qs, [3, 4, 5, 6, 7, 8])
    asm = _sheet(wb, "Assumptions", ["Assumptions, judgement calls and data notes"], [[a] for a in res.assumptions], widths={
        "Assumptions, judgement calls and data notes": 140}, wrap=True)
    for rep in res.ingest:
        asm.append([rep.summary()])
        for i in rep.issues:
            asm.append([f"Issue: {i}"])

    # ---- Summary: formulas only
    T = "'Three-Way Recon'"
    col = {c: get_column_letter(i + 1) for i, c in enumerate(d.columns)}

    def rng(c):
        return f"{T}!{col[c]}2:{col[c]}{nT}"
    sm = wb.create_sheet("Summary", 0)
    lines = [
        [f"TDSIQ three-way TDS reconciliation - {res.org.name}", ""],
        [f"Engine {__version__} · rules {RULE_VERSION} · run {res.run_id} · {res.run_at} · filed statements: {', '.join(res.filed) or 'none'}", ""],
        ["Totals", "Amount (Rs)"],
        ["A. TDS as per law (recomputed from the purchase register)", f"={T}!{col['TDS as per Law']}{tT}"],
        ["B. TDS as per books", f"={T}!{col['TDS as per Books']}{tT}"],
        ["   of which in filed quarters", "=" + ("+".join(f'SUMIFS({rng("TDS as per Books")},{rng("Quarter")},"{q}")' for q in res.filed) or "0")],
        ["C. TDS as per filed statements", f"={T}!{col['TDS as per Return']}{tT}"],
        ["D. TDS deposited per filed statements", f"={T}!{col['TDS Deposited per Return']}{tT}"],
        ["E. Total deposited in challans", f"='Challan Recon'!F{tC}"],
        ["", ""],
        ["Differences", ""],
        ["Books - Law (net)", "=B5-B4"],
        ["   Short deduction", f'=SUMPRODUCT(({rng("TDS as per Law")}>{rng("TDS as per Books")})*({rng("TDS as per Law")}-{rng("TDS as per Books")}))'],
        ["   Excess deduction", f'=SUMPRODUCT(({rng("TDS as per Books")}>{rng("TDS as per Law")})*({rng("TDS as per Books")}-{rng("TDS as per Law")}))'],
        ["Return - Books (filed quarters)", "=B7-B6"],
        ["Books - Challans deposited", "=B5-B9"],
        ["", ""],
        ["Interest (indicative)", ""],
        ["Late deposit", f"='Challan Recon'!N{tC}"],
        ["Short deposit", f"='Challan Recon'!O{tC}"],
        ["Short deduction", f'=SUMIF(Exceptions!A2:A{nE},"Law vs Books",Exceptions!J2:J{nE})'],
        ["Total interest", "=SUM(B19:B21)"],
        ["", ""],
        ["Counts", ""],
        ["Bills in the purchase register", f'=COUNTIF({rng("Doc No")},"<>Not in books")'],
    ] + [[f"   {label}", f'=COUNTIF({rng("Three-Way Result")},"{label}")'] for label in
         ("All three agree", "Law vs books exception", "Books vs return exception", "Deposit short",
          "Law vs books + books vs return exception", "Not filed: law and books agree", "Not filed: law vs books exception")] + [
        ["Statement rows not in books", f'=COUNTIF({rng("Three-Way Result")},"Not in books")'],
        ["Law vs books exceptions", f'=COUNTIF(Exceptions!A2:A{nE},"Law vs Books")'],
        ["Books vs return exceptions", f'=COUNTIF(Exceptions!A2:A{nE},"Books vs Return")'],
        ["Challan exceptions", f'=COUNTIF(Exceptions!A2:A{nE},"Challan")'],
        ["", ""],
        ["Checks (all should be TRUE)", ""],
        ["Books - Law = Excess - Short", "=B12=B14-B13"],
        ["Every bill has one three-way result", f"=B25=SUM(B26:B32)"],
        ["Law total ties to Vendor Recon", f"=B4='Vendor Recon'!D{tV}"],
        ["Books total ties to Vendor Recon", f"=B5='Vendor Recon'!E{tV}"],
        ["Books total ties to Quarter-Section Summary", f"=B5='Quarter-Section Summary'!D{tQ}"],
        ["Return total ties to Quarter-Section Summary", f"=B7='Quarter-Section Summary'!E{tQ}"],
        ["Books - challans ties to Challan Recon", f"=B16='Challan Recon'!G{tC}"],
    ]
    for ln in lines:
        sm.append(ln)
    sm.column_dimensions["A"].width = 64
    sm.column_dimensions["B"].width = 18
    for row in sm.iter_rows():
        if row[0].value in ("Totals", "Differences", "Interest (indicative)", "Counts", "Checks (all should be TRUE)") or row[0].row == 1:
            row[0].font = BOLD
        if 4 <= row[0].row <= 22:
            row[1].number_format = INR
    sm["B3"].font = BOLD
    sm["A2"].font = Font(italic=True, color="5B6573")
    wb.active = 0
    wb.save(path)
    return str(path)

"""TDS console extract: statement status by quarter, deductee rows as filed, and challans."""
from __future__ import annotations

import re

import pandas as pd
from openpyxl import load_workbook

from .common import code_str, find_header, map_columns, norm, to_date, to_num
from .report import IngestReport

D_ALIASES = {
    "quarter": ["quarter", "qtr"],
    "sr": ["deducteesrno", "srno", "deducteeserialno"],
    "challan_sr": ["challanserialno", "challanno", "challanserial"],
    "pan": ["deducteepan", "pan"],
    "name": ["deducteename", "name"],
    "code": ["paymentcode", "sectioncode", "code"],
    "section": ["section"],
    "date": ["dateofpaymentcredit", "dateofpayment", "dateofcredit", "creditdate"],
    "amount": ["amountpaidcredited", "amountpaid", "amountcredited", "amount"],
    "rate": ["tdsrate", "rate"],
    "tds": ["tdsdeducted", "taxdeducted"],
    "deposited": ["tdsdeposited", "taxdeposited"],
    "remark": ["reasonforlowernondeduction", "remarks", "reason"],
    "cert": ["certificateno", "certificate"],
}
C_ALIASES = {
    "challan_sr": ["challanserialno", "challanno", "challanserial"],
    "bsr": ["bsrcode", "bsr"],
    "date": ["dateofdeposit", "depositdate"],
    "code": ["paymentcode", "sectioncode", "code"],
    "period": ["taxperiod", "period", "month"],
    "tax": ["tax", "taxamount"],
    "interest": ["interest"],
    "consumed": ["amountconsumedinfiledstatements", "amountconsumed", "consumed"],
    "balance": ["balanceavailable", "balance"],
}


DEDUCTEE_FIELDS = ["quarter", "sr", "challan_sr", "pan", "name", "code", "date", "amount", "rate", "tds", "deposited", "remark", "cert", "src_row"]
CHALLAN_FIELDS = ["challan_sr", "bsr", "date", "code", "period", "tax", "interest", "consumed", "balance"]


def _sheet(wb, hint):
    return next((wb[n] for n in wb.sheetnames if hint in n.lower()), None)


def quarter_key(label) -> str:
    m = re.search(r"Q([1-4])", str(label or ""), re.I)
    return f"Q{m.group(1)}" if m else ""


def read_console(path):
    rep = IngestReport(source=f"TDS console ({getattr(path, 'name', path)})")
    wb = load_workbook(path, data_only=True)
    out = {}
    # statement status
    ws = _sheet(wb, "status")
    filed = []
    if ws is not None:
        vals = [list(r) for r in ws.iter_rows(values_only=True)]
        head = [norm(c) for c in vals[0]]
        qi, si = head.index("quarter"), head.index("status")
        for r in vals[1:]:
            if r[qi]:
                if str(r[si] or "").lower().startswith("filed"):
                    filed.append(quarter_key(r[qi]))
        out["statements"] = pd.DataFrame(vals[1:], columns=vals[0])
    else:
        rep.notes.append("No statement status tab: quarters present in the deductee rows are treated as filed.")
    # deductee rows
    ws = _sheet(wb, "deductee")
    if ws is None:
        rep.issues.append("No deductee details tab found in the TDS console file.")
        out["deductees"] = pd.DataFrame(columns=DEDUCTEE_FIELDS)
    else:
        vals = [list(r) for r in ws.iter_rows(values_only=True)]
        h = find_header(vals, [{"deducteepan", "pan"}, {"tdsdeducted", "taxdeducted"}])
        cols = map_columns(vals[h], D_ALIASES)
        rows = []
        for i, r in enumerate(vals[h + 1:], start=h + 2):
            get = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else None  # noqa: E731
            if not get("pan"):
                if any(c not in (None, "") for c in r):
                    rep.skipped.append((i, "total or blank row"))
                continue
            rows.append({"quarter": quarter_key(get("quarter")), "sr": get("sr"), "challan_sr": code_str(get("challan_sr")),
                         "pan": str(get("pan")).strip().upper(), "name": str(get("name") or "").strip(),
                         "code": code_str(get("code")), "date": to_date(get("date")), "amount": to_num(get("amount")),
                         "rate": to_num(get("rate")), "tds": to_num(get("tds")), "deposited": to_num(get("deposited")),
                         "remark": str(get("remark") or "").strip(), "cert": str(get("cert") or "").strip(), "src_row": i})
        out["deductees"] = pd.DataFrame(rows, columns=DEDUCTEE_FIELDS)
        rep.rows_read = len(rows)
        if not filed:
            filed = sorted(out["deductees"]["quarter"].unique()) if rows else []
        if not rows:
            rep.notes.append("The deductee details sheet is empty: no filed statement rows to reconcile.")
    # challans
    ws = _sheet(wb, "challan")
    if ws is None:
        rep.issues.append("No challan details tab found in the TDS console file.")
        out["challans"] = pd.DataFrame(columns=CHALLAN_FIELDS)
    else:
        vals = [list(r) for r in ws.iter_rows(values_only=True)]
        h = find_header(vals, [{"challanserialno", "challanno"}, {"tax", "taxamount"}])
        cols = map_columns(vals[h], C_ALIASES)
        rows = []
        for r in vals[h + 1:]:
            get = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else None  # noqa: E731
            if not get("challan_sr") or norm(get("challan_sr")) == "total":
                continue
            rows.append({"challan_sr": code_str(get("challan_sr")), "bsr": code_str(get("bsr")), "date": to_date(get("date")),
                         "code": code_str(get("code")), "period": str(get("period") or "").strip(), "tax": to_num(get("tax")),
                         "interest": to_num(get("interest")), "consumed": to_num(get("consumed")), "balance": to_num(get("balance"))})
        out["challans"] = pd.DataFrame(rows, columns=CHALLAN_FIELDS)
    out["filed_quarters"] = sorted(set(q for q in filed if q))
    return out, rep

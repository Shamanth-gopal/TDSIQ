"""Purchase register with TDS as per books. Columns are found by name, so ERP exports with other
column orders work. Total and blank rows are skipped and disclosed."""
from __future__ import annotations

import re

import pandas as pd

from .common import code_str, find_header, map_columns, norm, sheet_rows, to_date, to_num
from .report import IngestReport

ALIASES = {
    "doc_no": ["docno", "voucherno", "documentno", "vchno", "doc"],
    "posting_date": ["postingdate", "voucherdate", "vchdate", "date"],
    "invoice_no": ["invoiceno", "billno", "supplierinvoiceno", "vendorinvoiceno"],
    "invoice_date": ["invoicedate", "billdate", "supplierinvoicedate"],
    "vendor_code": ["vendorcode", "partycode", "suppliercode"],
    "vendor_name": ["vendorname", "partyname", "suppliername", "vendor", "party", "particulars"],
    "pan": ["pan", "vendorpan", "panno", "partypan"],
    "voucher_type": ["vouchertype", "vchtype"],
    "expense_head": ["expensehead", "purchaseledger", "ledger", "expenseledger", "glaccount", "account"],
    "nature": ["natureofexpense", "narration", "description", "nature", "particulars"],
    "taxable": ["taxablevalue", "assessablevalue", "taxableamount", "basicamount", "amountbeforetax"],
    "gst": ["gstamount", "totalgst", "gst", "taxamount"],
    "total": ["invoicetotal", "grosstotal", "grossamount", "totalamount", "invoicevalue"],
    "igst": ["igst", "integratedtax"], "cgst": ["cgst", "centraltax"], "sgst": ["sgst", "sgstutgst", "utgst"], "cess": ["cess"],
    "bk_section": ["tdssectionbooks", "tdssection", "section"],
    "bk_code": ["paymentcodebooks", "tdspaymentcode", "paymentcode", "tdscode"],
    "bk_rate": ["tdsratebooks", "tdsrate", "rate"],
    "bk_base": ["tdsbasebooks", "tdsbase", "tdsassessablevalue"],
    "bk_tds": ["tdsamountbooks", "tdsamount", "tdsdeducted", "tds"],
}
REQUIRED = ["doc_no", "posting_date", "vendor_name", "taxable"]


def _formula_value(f, row_vals, col_of):
    """Evaluate the simple formulas ERP exports use (=ROUND(Q2*P2/100,0), =J2+L2, =M2-R2) when the
    file was saved without calculated values."""
    if not isinstance(f, str) or not f.startswith("="):
        return None
    expr = f[1:].upper()
    expr = re.sub(r"ROUND\(", "round(", expr)

    def cell(m):
        c = col_of(m.group(1))
        v = row_vals[c] if c is not None and c < len(row_vals) else 0
        return repr(to_num(v))
    expr = re.sub(r"\$?([A-Z]{1,2})\$?\d+", cell, expr)
    try:
        return float(eval(expr, {"__builtins__": {}}, {"round": lambda x, n=0: float(round(x + 1e-9, int(n)))}))  # noqa: S307
    except Exception:
        return None


def read_books(path) -> tuple[pd.DataFrame, IngestReport]:
    rep = IngestReport(source=f"Books ({getattr(path, 'name', path)})")
    vals, fml, sheet = sheet_rows(path, "purchase", formulas=True)
    try:
        h = find_header(vals, [{"docno", "voucherno", "documentno", "vchno"}, {"taxablevalue", "assessablevalue", "taxableamount", "basicamount"}])
    except ValueError:
        rep.issues.append("Could not find the header row of the purchase register (need a document number and a taxable value column).")
        return pd.DataFrame(), rep
    cols = map_columns(vals[h], ALIASES)
    missing = [c for c in REQUIRED if c not in cols]
    if missing:
        rep.issues.append(f"Purchase register is missing columns: {', '.join(missing)}")
        return pd.DataFrame(), rep
    if "bk_tds" not in cols:
        rep.notes.append("No TDS-as-per-books columns found: the run covers TDS as per law only.")
    from openpyxl.utils import column_index_from_string

    def col_of(letter):
        try:
            return column_index_from_string(letter) - 1
        except ValueError:
            return None
    recomputed = 0
    out = []
    for i in range(h + 1, len(vals)):
        r = vals[i]
        get = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else None  # noqa: E731
        doc = get("doc_no")
        if doc is None or str(doc).strip() == "":
            if any(c not in (None, "") for c in r):
                rep.skipped.append((i + 1, "no document number"))
            continue
        if norm(doc) in ("total", "grandtotal", "subtotal"):
            rep.skipped.append((i + 1, "total row"))
            continue
        work = list(r) + [None] * max(0, len(fml[i]) - len(r) if fml else 0)
        for k in ("taxable", "gst", "total", "bk_base", "bk_tds"):     # dependency order
            c = cols.get(k)
            if c is not None and work[c] is None and fml is not None and c < len(fml[i]):
                v = _formula_value(fml[i][c], [x if x is not None else 0 for x in work], col_of)
                if v is not None:
                    work[c] = v
                    recomputed += 1
        rec = {k: work[cols[k]] if cols[k] < len(work) else None for k in cols}
        vtype = str(rec.get("voucher_type") or "").lower()
        if "debit note" in vtype or "credit note" in vtype or to_num(rec.get("taxable")) < 0:
            rep.skipped.append((i + 1, "supplier credit note (TDS on credit notes is not handled yet)"))
            continue
        if "gst" not in cols and any(k in cols for k in ("igst", "cgst", "sgst")):
            rec["gst"] = sum(to_num(rec.get(k)) for k in ("igst", "cgst", "sgst", "cess"))
        out.append({
            "doc_no": str(doc).strip(), "posting_date": to_date(rec.get("posting_date")),
            "invoice_no": str(rec.get("invoice_no") or "").strip(), "invoice_date": to_date(rec.get("invoice_date")),
            "vendor_code": str(rec.get("vendor_code") or "").strip(), "vendor_name": str(rec.get("vendor_name") or "").strip(),
            "pan": str(rec.get("pan") or "").strip().upper(), "expense_head": str(rec.get("expense_head") or "").strip(),
            "nature": str(rec.get("nature") or "").strip(), "taxable": to_num(rec.get("taxable")), "gst": to_num(rec.get("gst")),
            "total": to_num(rec.get("total")) or to_num(rec.get("taxable")) + to_num(rec.get("gst")),
            "bk_section": str(rec.get("bk_section") or "").strip(), "bk_code": code_str(rec.get("bk_code")),
            "bk_rate": to_num(rec.get("bk_rate")), "bk_base": to_num(rec.get("bk_base")), "bk_tds": to_num(rec.get("bk_tds")),
            "src_row": i + 1, "src_sheet": sheet,
        })
    if recomputed:
        rep.notes.append(f"{recomputed} formula cells had no saved value and were recomputed from their formulas.")
    df = pd.DataFrame(out)
    if len(df) and df["doc_no"].duplicated().any():
        multi = df["doc_no"][df["doc_no"].duplicated()].nunique()
        first = lambda s: next((x for x in s if x not in ("", 0, 0.0, None)), s.iloc[0])  # noqa: E731
        agg = {c: "sum" for c in ("taxable", "gst", "total", "bk_base", "bk_tds")}
        agg.update({c: first for c in df.columns if c not in agg and c != "doc_no"})
        df = df.groupby("doc_no", sort=False, as_index=False).agg(agg)[list(out[0].keys())]
        rep.notes.append(f"{multi} vouchers had more than one line (for example one per GST rate) and were combined into one bill each.")
    bad_dates = df["posting_date"].isna().sum() if len(df) else 0
    if bad_dates:
        rep.issues.append(f"{bad_dates} rows have no readable posting date.")
    rep.rows_read = len(df)
    return df, rep

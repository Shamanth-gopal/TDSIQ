"""Vendor master (PAN, entity type, declarations and certificates) and optional ledger master
(expense head -> nature of payment)."""
from __future__ import annotations

import re

import pandas as pd

from .common import find_header, map_columns, norm, sheet_rows, to_date, to_num
from .report import IngestReport

V_ALIASES = {
    "vendor_code": ["vendorcode", "partycode", "code"],
    "vendor_name": ["vendorname", "partyname", "name", "vendor"],
    "pan": ["pan", "panno"],
    "entity_type": ["entitytype", "deducteetype", "type", "status"],
    "nature": ["natureofsupply", "nature", "service"],
    "notes": ["declarationscertificates", "declarations", "certificates", "remarks", "notes"],
    "tds_nature": ["tdsnature", "natureofpayment"],
    "ldc_cert": ["lowerdeductioncertificateno", "ldccertificateno", "certificateno"],
    "ldc_rate": ["certificaterate", "ldcrate"],
    "ldc_limit": ["certificatelimit", "ldclimit"],
    "ldc_from": ["certificatevalidfrom", "ldcvalidfrom"],
    "ldc_to": ["certificatevalidto", "ldcvalidto"],
    "transporter": ["transporterdeclaration", "transporter"],
}
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def pan_valid(pan: str) -> bool:
    return bool(PAN_RE.match(str(pan or "").upper()))


def parse_declarations(text: str) -> dict:
    """Read a lower deduction certificate (number, rate, limit, validity) or a transporter declaration
    from free text in the vendor master."""
    t = str(text or "")
    out = {}
    if re.search(r"lower deduction|certificate|\bLDC\b|s\.?\s*197", t, re.I) and re.search(r"\d+(\.\d+)?\s*%", t):
        cert = re.search(r"(LDC/[\w/.-]+|certificate (?:no\.?\s*)?([A-Z0-9/-]{6,}))", t)
        rate = re.search(r"(\d+(?:\.\d+)?)\s*%", t)
        limit = re.search(r"up to (?:Rs\.?|INR|₹)\s*([\d,]+)", t, re.I)
        valid = re.findall(r"(\d{1,2}-[A-Za-z]{3}-\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})", t)
        out["ldc"] = {
            "cert": (cert.group(2) or cert.group(1)) if cert else "",
            "rate": float(rate.group(1)) if rate else None,
            "limit": to_num(limit.group(1)) if limit else None,
            "valid_from": to_date(valid[0]) if len(valid) > 0 else None,
            "valid_to": to_date(valid[1]) if len(valid) > 1 else None,
        }
    if re.search(r"transporter", t, re.I) and re.search(r"(not more than|upto|up to|<=|≤)\s*(10|ten)|10 or fewer", t, re.I):
        out["transporter"] = True
    return out


def read_vendor_master(path) -> tuple[pd.DataFrame, IngestReport]:
    rep = IngestReport(source=f"Vendor master ({getattr(path, 'name', path)})")
    vals, _, _ = sheet_rows(path, "vendor")
    try:
        h = find_header(vals, [{"pan", "panno"}, {"vendorname", "partyname", "name", "vendor", "vendorcode"}])
    except ValueError:
        rep.issues.append("Could not find the vendor master header (need PAN and vendor name or code).")
        return pd.DataFrame(), rep
    cols = map_columns(vals[h], V_ALIASES)
    out = []
    for r in vals[h + 1:]:
        get = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else None  # noqa: E731
        if not any(get(k) for k in ("vendor_code", "vendor_name")):
            continue
        pan = str(get("pan") or "").strip().upper()
        d = parse_declarations(get("notes"))
        if get("ldc_cert") or get("ldc_rate"):
            d["ldc"] = {"cert": str(get("ldc_cert") or "").strip(),
                        "rate": to_num(get("ldc_rate")) if get("ldc_rate") not in (None, "") else None,
                        "limit": to_num(get("ldc_limit")) if get("ldc_limit") not in (None, "") else None,
                        "valid_from": to_date(get("ldc_from")), "valid_to": to_date(get("ldc_to"))}
        if str(get("transporter") or "").strip().upper().startswith("Y"):
            d["transporter"] = True
        out.append({"vendor_code": str(get("vendor_code") or "").strip(), "vendor_name": str(get("vendor_name") or "").strip(),
                    "pan": pan, "pan_valid": pan_valid(pan), "entity_type": str(get("entity_type") or "").strip(),
                    "nature": str(get("nature") or "").strip(), "notes": str(get("notes") or "").strip(),
                    "ldc": d.get("ldc"), "transporter": d.get("transporter", False),
                    "tds_nature": str(get("tds_nature") or "").strip().lower().replace(" ", "_")})
    df = pd.DataFrame(out)
    rep.rows_read = len(df)
    for _, v in df.iterrows():
        if v["ldc"] and (v["ldc"]["rate"] is None or v["ldc"]["limit"] is None):
            rep.issues.append(f"{v['vendor_name']}: certificate found but its rate or limit could not be read.")
    return df, rep


def read_ledger_master(path) -> tuple[dict, IngestReport]:
    rep = IngestReport(source=f"Ledger master ({getattr(path, 'name', path)})")
    vals, _, _ = sheet_rows(path, "ledger")
    head = [norm(c) for c in vals[0]]
    try:
        hi = next(i for i, c in enumerate(head) if c in ("expensehead", "ledger", "account", "glaccount"))
        ni = next(i for i, c in enumerate(head) if c in ("tdsnature", "nature", "category", "natureofpayment"))
    except StopIteration:
        rep.issues.append("Ledger master needs 'Expense Head' and 'TDS Nature' columns.")
        return {}, rep
    m = {str(r[hi]).strip().lower(): str(r[ni]).strip().lower().replace(" ", "_") for r in vals[1:] if r and r[hi]}
    rep.rows_read = len(m)
    return m, rep

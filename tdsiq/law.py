"""Layer 1 - TDS as per law, recomputed from the purchase register and vendor master.

Bills are processed in posting-date order with a running total per payee (PAN), financial year and
section (per month for rent), so
thresholds and the catch-up on earlier bills come out right. Books TDS columns are never read here.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from .config import Organisation
from .readers.masters import pan_valid
from .rules.sections import CATEGORY_ALIASES, CATEGORY_LABEL, SECTIONS, classify_nature, section_for


def rnd(x: float) -> int:
    return int(Decimal(str(round(x, 6))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def inr(x: float) -> str:
    x = float(x or 0)
    n = f"{abs(x):.0f}"
    if len(n) > 3:
        last3, rest = n[-3:], n[:-3]
        rest = ",".join([rest[max(0, i - 2):i] for i in range(len(rest), 0, -2)][::-1])
        n = rest + "," + last3
    return ("-Rs " if x < 0 else "Rs ") + n


def _vendor_lookup(vendors: pd.DataFrame):
    by_code, by_pan, by_name = {}, {}, {}
    for _, v in vendors.iterrows():
        if v["vendor_code"]:
            by_code[v["vendor_code"]] = v
        if v["pan_valid"]:
            by_pan[v["pan"]] = v
        by_name[v["vendor_name"].lower()] = v

    def find(row):
        for d, k in ((by_code, row["vendor_code"]), (by_pan, row["pan"]), (by_name, row["vendor_name"].lower())):
            if k and k in d:
                return d[k]
        return None
    return find


def compute_law(books: pd.DataFrame, vendors: pd.DataFrame, ledger: dict | None, org: Organisation) -> pd.DataFrame:
    s = org.settings
    find = _vendor_lookup(vendors) if len(vendors) else (lambda r: None)
    df = books.copy()
    order = df.sort_values(["posting_date", "doc_no"], kind="stable").index
    cum, untaxed, crossed, ldc_used, seen = {}, {}, {}, {}, {}
    m_cum, m_untaxed, m_crossed = {}, {}, {}
    res = {}
    for idx in order:
        r = df.loc[idx]
        v = find(r)
        pan = (v["pan"] if v is not None and v["pan"] else r["pan"]).upper()
        pan_ok = v["pan_valid"] if v is not None else pan_valid(pan)
        entity = v["entity_type"] if v is not None else ""
        vid = (v["vendor_code"] or v["vendor_name"]) if v is not None else (r["vendor_code"] or r["pan"] or r["vendor_name"])
        # Thresholds are per payee: one PAN booked under several vendor codes is one deductee.
        agg = pan if pan_ok else vid
        pdate = r["posting_date"]
        fy = pdate.year if pdate.month >= 4 else pdate.year - 1     # yearly totals restart on 1 April
        cat, src = classify_nature(r["nature"], r["expense_head"], ledger)
        vnat = v.get("tds_nature", "") if v is not None else ""
        if vnat and not src.startswith("ledger"):
            cat, src = CATEGORY_ALIASES.get(vnat, vnat), f"vendor master (TDS Nature: {vnat})"
        key = section_for(cat, pan if pan_ok else "", entity, org.turnover_above_10cr)
        out = dict(vendor_id=vid, vendor_in_master=v is not None, pan_law=pan if pan_ok else "", pan_ok=bool(pan_ok),
                   category=cat or "", class_source=src, law_key=key or "", law_base=0.0, law_rate=0.0, law_tds=0,
                   is_dup=False, dup_of="", ldc_cert="", note="", transporter=bool(v is not None and v["transporter"]))
        dkey = (agg, "".join(ch for ch in r["invoice_no"].lower() if ch.isalnum()), r["invoice_date"], round(r["taxable"], 2))
        if r["invoice_no"] and dkey in seen:
            out.update(is_dup=True, dup_of=seen[dkey], law_key=key or "",
                       note=f"Duplicate of {seen[dkey]}: same vendor, invoice no., invoice date and amount. No TDS; left out of yearly totals.")
            res[idx] = out
            continue
        seen.setdefault(dkey, r["doc_no"])
        if cat is None:
            out["note"] = "Nature of expense not recognised - add the expense head to the ledger master."
            res[idx] = out
            continue
        if cat == "goods" and key is None:
            out["note"] = "Purchase of goods: 194Q does not apply (buyer turnover not above Rs 10 crore)."
            res[idx] = out
            continue
        sec = SECTIONS[key]
        base = 0.0
        ck = (agg, fy, key if not key.startswith("194C") else "194C")
        prev = cum.get(ck, 0.0)
        cum[ck] = prev + r["taxable"]
        label = CATEGORY_LABEL.get(cat, cat)
        if cat == "transport" and out["transporter"] and pan_ok:
            out["note"] = "Transporter declaration (not more than 10 goods carriages) and PAN on file - no TDS under 194C."
            out["law_key"] = "NIL"
            res[idx] = out
            continue
        if sec.monthly_limit:
            # Rent threshold is per payee per month: bills for the same month are added together,
            # and the bill that takes the month above the limit also carries the month's earlier bills.
            mk = (agg, key, pdate.year, pdate.month)
            m_cum[mk] = m_cum.get(mk, 0.0) + r["taxable"]
            if m_crossed.get(mk):
                base = r["taxable"]
                out["note"] = f"{sec.old}: {label} for the month already above Rs 50,000 - TDS on the full bill."
            elif m_cum[mk] > sec.monthly_limit:
                earlier = m_untaxed.get(mk, 0.0)
                base = r["taxable"] + earlier
                m_untaxed[mk] = 0.0
                m_crossed[mk] = True
                out["note"] = (f"{sec.old}: {label} for the month totals {inr(m_cum[mk])}, above Rs 50,000"
                               + (f" - includes earlier untaxed bills of {inr(earlier)} for the same month." if earlier else "."))
            else:
                m_untaxed[mk] = m_untaxed.get(mk, 0.0) + r["taxable"]
                out["note"] = f"{sec.old}: rent for the month so far {inr(m_cum[mk])}, within Rs 50,000 - no TDS."
        elif sec.excess_over:
            if prev >= sec.excess_over:
                base = r["taxable"]
                out["note"] = f"194Q: purchases from this seller already above Rs 50 lakh - 0.1% on the full bill."
            elif cum[ck] > sec.excess_over:
                base = cum[ck] - sec.excess_over
                out["note"] = (f"194Q: purchases cross Rs 50 lakh on this bill (year to date {inr(cum[ck])}) - "
                               f"TDS only on the excess of {inr(base)}.")
            else:
                out["note"] = f"194Q: year-to-date purchases {inr(cum[ck])} within Rs 50 lakh - no TDS."
        else:
            if crossed.get(ck):
                base = r["taxable"]
                out["note"] = f"{sec.old}: {label}; yearly threshold already crossed - TDS on the full bill."
            elif (sec.single_limit and r["taxable"] > sec.single_limit) or cum[ck] > sec.yearly_limit:
                earlier = untaxed.get(ck, 0.0)
                if cum[ck] > sec.yearly_limit:
                    base = r["taxable"] + earlier
                    untaxed[ck] = 0.0
                    crossed[ck] = True
                    out["note"] = (f"{sec.old}: yearly total {inr(cum[ck])} crosses {inr(sec.yearly_limit)} on this bill"
                                   + (f" - catch-up on earlier untaxed bills of {inr(earlier)}." if earlier else "."))
                else:
                    base = r["taxable"]
                    out["note"] = f"{sec.old}: {label}; single bill above {inr(sec.single_limit)}."
            else:
                untaxed[ck] = untaxed.get(ck, 0.0) + r["taxable"]
                lim = (f"single bill {inr(r['taxable'])} within {inr(sec.single_limit)} and " if sec.single_limit else "")
                out["note"] = f"{sec.old}: {lim}year to date {inr(cum[ck])} within {inr(sec.yearly_limit)} - no TDS yet."
        rate = sec.rate
        if not pan_ok and base:
            rate = s.no_pan_rate_194q if key == "194Q" else s.no_pan_rate
            out["note"] += f" No valid PAN - higher rate {rate:g}%."
        tds = rnd(base * rate / 100)
        ldc = v["ldc"] if v is not None and isinstance(v["ldc"], dict) else None
        if ldc and base and ldc.get("rate") is not None and pan_ok:
            vf, vt = ldc.get("valid_from"), ldc.get("valid_to")
            in_validity = (vf is None or r["posting_date"] >= vf) and (vt is None or r["posting_date"] <= vt)
            if in_validity:
                used = ldc_used.get(agg, 0.0)
                room = max((ldc.get("limit") or 0) - used, 0.0)
                at_l = min(room, base)
                at_n = base - at_l
                ldc_used[agg] = used + at_l
                tds = rnd(at_l * ldc["rate"] / 100 + at_n * sec.rate / 100)
                out["ldc_cert"] = ldc.get("cert", "")
                if at_n == 0:
                    rate = ldc["rate"]
                    out["note"] += f" Lower deduction certificate {ldc.get('cert', '')}: {ldc['rate']:g}% (used {inr(ldc_used[agg])} of {inr(ldc.get('limit'))})."
                elif at_l == 0:
                    out["note"] += f" Certificate limit of {inr(ldc.get('limit'))} already used - normal rate {sec.rate:g}%."
                else:
                    rate = round(tds / base * 100, 4)
                    out["note"] += (f" Certificate limit runs out on this bill: {inr(at_l)} at {ldc['rate']:g}% + "
                                    f"{inr(at_n)} at {sec.rate:g}%.")
            else:
                out["note"] += " Certificate not valid on this date - normal rate."
        out.update(law_base=base, law_rate=rate if base else 0.0, law_tds=tds)
        res[idx] = out
    law = pd.DataFrame.from_dict(res, orient="index")
    df = df.join(law)
    df["law_code"] = [SECTIONS[k].code if k in SECTIONS and t else "" for k, t in zip(df["law_key"], df["law_tds"])]
    df["law_section"] = [SECTIONS[k].old if k in SECTIONS else ("Exempt" if k == "NIL" else "") for k in df["law_key"]]
    df["law_new_ref"] = [SECTIONS[k].new_ref if k in SECTIONS else "" for k in df["law_key"]]
    return df

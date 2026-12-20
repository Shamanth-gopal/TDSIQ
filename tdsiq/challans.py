"""Layer 4 - books vs challans, and interest.

TDS booked for a month and payment code is compared with the challans deposited for that tax
period and code. Interest is indicative, per month or part of a month, to the cut-off date.
"""
from __future__ import annotations

import calendar
import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from .law import inr
from .rules.sections import CODE_TO_KEY, SECTIONS


def rnd(x) -> int:
    return int(Decimal(str(round(x, 6))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def months_incl(a: dt.date, b: dt.date) -> int:
    return max((b.year - a.year) * 12 + b.month - a.month + 1, 0)


def period_label(y: int, m: int) -> str:
    return f"{calendar.month_abbr[m]}-{y}"


def parse_period(s: str):
    try:
        d = dt.datetime.strptime(str(s).strip()[:8], "%b-%Y").date()
        return d.year, d.month
    except ValueError:
        return None


def due_date(y: int, m: int, settings) -> dt.date:
    if m == 3:
        return dt.date(y, *settings.march_due)
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    return dt.date(ny, nm, settings.deposit_due_day)


def challan_recon(detail: pd.DataFrame, challans: pd.DataFrame, deductees: pd.DataFrame, matches: dict,
                  filed: list[str], settings) -> tuple[pd.DataFrame, list]:
    cut = settings.interest_cutoff
    bk = detail[detail["bk_tds"] > 0].copy()
    bk["y"], bk["m"] = [d.year for d in bk["posting_date"]], [d.month for d in bk["posting_date"]]
    booked = bk.groupby(["y", "m", "bk_code"])["bk_tds"].sum().to_dict()
    ch = challans.copy()
    ch["ym"] = ch["period"].map(parse_period) if len(ch) else pd.Series(dtype=object)
    rows, exceptions = [], []
    by_key = {}
    for _, c in ch.iterrows():
        if c["ym"]:
            by_key.setdefault((c["ym"][0], c["ym"][1], c["code"]), []).append(c)
    reported = deductees.groupby("challan_sr")["tds"].sum().to_dict() if len(deductees) else {}
    codes_against = deductees.groupby("challan_sr")["code"].agg(lambda s: sorted(set(s))).to_dict() if len(deductees) else {}
    missing_rows = {i: m for i, m in matches.items() if m["code"] == "RETURN-MISSING"}
    late_by_month = {}
    for key in sorted(set(booked) | set(by_key)):
        y, m, code = key
        b = int(round(booked.get(key, 0)))
        cs = by_key.get(key, [])
        tax = sum(c["tax"] for c in cs)
        dep_date = max((c["date"] for c in cs if c["date"]), default=None)
        due = due_date(y, m, settings)
        q = {4: "Q1", 5: "Q1", 6: "Q1", 7: "Q2", 8: "Q2", 9: "Q2", 10: "Q3", 11: "Q3", 12: "Q3"}.get(m, "Q4")
        months_late = months_incl(dt.date(y, m, 1), dep_date) if dep_date and dep_date > due else 0
        late_int = rnd(min(tax, b) * settings.late_deposit_rate / 100 * months_late) if months_late else 0
        short = b - tax
        short_int = rnd(short * settings.late_deposit_rate / 100 * months_incl(dt.date(y, m, 1), cut)) if short > 0 else 0
        consumed = sum(c["consumed"] for c in cs)
        balance = sum(c["balance"] for c in cs)
        rep = sum(reported.get(c["challan_sr"], 0) for c in cs)
        issues = []
        if months_late:
            issues.append("LATE-DEPOSIT")
            lm = late_by_month.setdefault((y, m), dict(booked=0, interest=0, challans=[], date=dep_date, due=due, months=months_late))
            lm["booked"] += b
            lm["interest"] += late_int
            lm["challans"] += [c["challan_sr"] for c in cs]
        if not cs and b:
            issues.append("NO-CHALLAN")
            exceptions.append(dict(layer="Challan", code="NO-CHALLAN", ref=f"{period_label(y, m)} / {code}", vendor="-", quarter=q,
                                   law=None, books=b, ret=None, diff=b, interest=short_int,
                                   expl=f"No challan found for {period_label(y, m)} code {code}; {inr(b)} booked.",
                                   fix="Deposit with interest at 1.5% a month.", where="Challan"))
        elif short > 0:
            issues.append("SHORT-DEPOSIT")
            exceptions.append(dict(layer="Challan", code="SHORT-DEPOSIT", ref=f"Challan {', '.join(c['challan_sr'] for c in cs)}",
                                   vendor="-", quarter=q, law=None, books=b, ret=rep or None, diff=short, interest=short_int,
                                   expl=f"{period_label(y, m)} code {code}: TDS booked {inr(b)}, deposited {inr(tax)} - {inr(short)} short.",
                                   fix="Deposit the shortfall with interest at 1.5% a month and tag it to the affected statement rows.",
                                   where="Challan + correction statement" if q in filed else "Challan"))
        elif short < 0:
            issues.append("EXCESS-DEPOSIT")
        other_codes = [k for c in cs for k in codes_against.get(c["challan_sr"], []) if k != code]
        if other_codes:
            issues.append("CODE-MISMATCH")
        keyed_low = {i: detail.loc[i, "bk_tds"] - deductees.loc[mm["row"], "tds"] for i, mm in matches.items()
                     if mm["code"] == "RETURN-TDS-MISMATCH" and mm["row"] is not None
                     and detail.loc[i, "posting_date"].month == m and detail.loc[i, "bk_code"] == code
                     and deductees.loc[mm["row"], "tds"] < detail.loc[i, "bk_tds"]}
        if q in filed and balance > 0 and keyed_low and abs(sum(keyed_low.values()) - balance) < 1:
            issues.append("UNUSED-BALANCE (explained by " + ", ".join(detail.loc[i, "doc_no"] for i in keyed_low) + ")")
        elif q in filed and balance > 0:
            issues.append("UNUSED-BALANCE")
            link = [detail.loc[i, "doc_no"] for i, mm in missing_rows.items()
                    if detail.loc[i, "posting_date"].month == m and detail.loc[i, "bk_code"] == code]
            exceptions.append(dict(layer="Challan", code="UNUSED-BALANCE", ref=f"Challan {', '.join(c['challan_sr'] for c in cs)}",
                                   vendor="-", quarter=q, law=None, books=b, ret=rep, diff=balance, interest=0,
                                   expl=f"{inr(balance)} of the {period_label(y, m)} code {code} challan is not used in any filed statement"
                                        + (f" - it belongs to {', '.join(link)}, which is missing from the statement." if link else "."),
                                   fix="Tag the balance when the missing row is added in the correction statement." if link
                                   else "Find the books entry this deposit relates to and report it.",
                                   where="Correction statement"))
        rows.append(dict(challan=", ".join(c["challan_sr"] for c in cs), period=period_label(y, m), code=code,
                         section=SECTIONS[CODE_TO_KEY[code]].old if code in CODE_TO_KEY else "", booked=b, deposited=tax,
                         short=short, reported=rep if q in filed else None, consumed=consumed if q in filed else None,
                         balance=balance, due=due, deposit_date=dep_date, months_late=months_late, late_interest=late_int,
                         short_interest=short_int, issues=", ".join(issues)))
    for (y, m), lm in late_by_month.items():
        days = (lm["date"] - lm["due"]).days
        exceptions.append(dict(layer="Challan", code="LATE-DEPOSIT", ref=f"{period_label(y, m)} challans {', '.join(lm['challans'])}",
                               vendor="-", quarter={4: "Q1", 5: "Q1", 6: "Q1", 7: "Q2", 8: "Q2", 9: "Q2"}.get(m, "Q3"), law=None,
                               books=lm["booked"], ret=None, diff=0, interest=lm["interest"],
                               expl=f"All {period_label(y, m)} TDS ({inr(lm['booked'])}) deposited on {lm['date']:%d-%b-%Y}, "
                                    f"{days} days after the {lm['due']:%d-%b-%Y} due date. Interest runs for {lm['months']} months "
                                    f"(month of deduction to month of deposit).",
                               fix=f"Pay interest of {inr(lm['interest'])} at 1.5% a month.", where="Challan (interest)"))
    return pd.DataFrame(rows), exceptions

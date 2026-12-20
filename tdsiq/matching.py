"""Layer 3 - books vs filed statements.

Statements carry no invoice number, so rows are matched to books on PAN, payment code, date and
amount. The statement is compared with the BOOKS (what was booked should have been reported), never
with the purchase register. Each problem is reported once, under its root cause.

  R-01 exact:    PAN + code + date + amount + TDS all agree
  R-02 partial:  all but one field agree -> RETURN-PAN-ERROR / -CODE-ERROR / -TDS-MISMATCH / -DATE-ERROR
  R-03 quarter:  same PAN, code, amount and TDS; dates within a few days either side of a quarter end
  R-04 leftover: books entry with no row -> RETURN-MISSING; row with no books entry -> EXTRA-RETURN
"""
from __future__ import annotations

import pandas as pd

from .law import inr

RETURN_CODES = {
    "RETURN-MISSING": "Books TDS not reported in the filed statement",
    "EXTRA-RETURN": "Statement row with no books entry",
    "RETURN-PAN-ERROR": "PAN in the statement differs from the vendor master",
    "RETURN-CODE-ERROR": "Payment code in the statement differs from the books",
    "RETURN-TDS-MISMATCH": "TDS amount in the statement differs from the books",
    "RETURN-QUARTER-ERROR": "Reported in the wrong quarter",
    "RETURN-DATE-ERROR": "Date of credit in the statement differs from the books",
}


def quarter_of(d) -> str:
    return {4: "Q1", 5: "Q1", 6: "Q1", 7: "Q2", 8: "Q2", 9: "Q2", 10: "Q3", 11: "Q3", 12: "Q3"}.get(d.month, "Q4")


def books_entries(detail: pd.DataFrame, filed: list[str]) -> pd.DataFrame:
    """Books lines that should appear in a filed statement: TDS deducted, or a reportable nil
    deduction (transporter declaration)."""
    d = detail[detail["quarter"].isin(filed)]
    return d[(d["bk_tds"] > 0) | (d["transporter"] & (d["law_key"] == "NIL"))]


def match_returns(detail: pd.DataFrame, deductees: pd.DataFrame, filed: list[str], window_days: int = 7):
    """Returns (per-doc dict, extra rows list). Per-doc: row index, code, explanation, fix, basis."""
    B = books_entries(detail, filed)
    R = deductees.copy()
    used = set()
    res = {}

    def bfields(b):
        nil = b["bk_tds"] == 0
        return dict(pan=b["pan_law"] or b["pan"] or "PANNOTAVBL", code=None if nil else b["bk_code"], date=b["posting_date"],
                    amt=round(b["taxable"] if nil else b["bk_base"], 2), tds=int(round(b["bk_tds"])))

    def rfields(r):
        return dict(pan=r["pan"], code=r["code"], date=r["date"], amt=round(r["amount"], 2), tds=int(round(r["tds"])))

    bf = {i: bfields(b) for i, b in B.iterrows()}
    rf = {j: rfields(r) for j, r in R.iterrows()}

    def diffs(b, r):
        out = [k for k in ("pan", "date", "amt", "tds") if b[k] != r[k]]
        if b["code"] is not None and b["code"] != r["code"]:
            out.append("code")
        return out

    # R-01 exact
    index = {}
    for j, r in rf.items():
        index.setdefault((r["pan"], r["date"], r["amt"], r["tds"]), []).append(j)
    for i, b in bf.items():
        for j in index.get((b["pan"], b["date"], b["amt"], b["tds"]), []):
            if j not in used and (b["code"] is None or rf[j]["code"] == b["code"]):
                used.add(j)
                res[i] = dict(row=j, code="", basis="PAN, payment code, date and amount agree")
                break
    # R-02 / R-03 partial, one field at a time
    for i, b in bf.items():
        if i in res:
            continue
        cands = []
        for j, r in rf.items():
            if j in used:
                continue
            d = diffs(b, r)
            if d in (["pan"], ["code"], ["tds"], ["amt", "tds"]):
                cands.append((0, j, d))
            elif d == ["date"] and abs((r["date"] - b["date"]).days) <= window_days:
                cands.append((abs((r["date"] - b["date"]).days), j, d))
        if not cands:
            continue
        cands.sort()
        _, j, d = cands[0]
        used.add(j)
        r = R.loc[j]
        bq = quarter_of(b["date"])
        if d == ["pan"]:
            res[i] = dict(row=j, code="RETURN-PAN-ERROR", basis="Payment code, date and amount agree; PAN differs",
                          expl=f"Statement shows PAN {r['pan']}; vendor master has {b['pan']}. The credit goes to the wrong PAN.",
                          fix=f"Correct the PAN in a {r['quarter']} correction statement.")
        elif d == ["code"]:
            res[i] = dict(row=j, code="RETURN-CODE-ERROR", basis="PAN, date and amount agree; payment code differs",
                          expl=f"Reported under code {r['code']}; booked and deposited under {b['code']}"
                               + (f" (challan {r['challan_sr']} is a {b['code']} challan)." if r["challan_sr"] else "."),
                          fix=f"Correct the payment code to {b['code']} in a {r['quarter']} correction statement.")
        elif d in (["tds"], ["amt", "tds"]):
            gap = (f" Only {inr(r['deposited'])} could be tagged as deposited - a side effect of the same keying error."
                   if r["deposited"] < r["tds"] else
                   (f" The challan keeps an unused balance of {inr(b['tds'] - r['tds'])}, which the correction will use."
                    if r["tds"] < b["tds"] else ""))
            res[i] = dict(row=j, code="RETURN-TDS-MISMATCH", basis="PAN, payment code and date agree; TDS differs",
                          expl=f"Statement reports TDS of {inr(r['tds'])}; books show {inr(b['tds'])}.{gap}",
                          fix=f"Correct the TDS amount in a {r['quarter']} correction statement.")
        else:
            rq = r["quarter"] or quarter_of(r["date"])
            if rq != bq:
                res[i] = dict(row=j, code="RETURN-QUARTER-ERROR", basis="PAN, payment code and amount agree; date differs across a quarter end",
                              expl=f"Credited on {b['date']:%d-%b-%Y} ({bq}) but reported in {rq} dated {r['date']:%d-%b-%Y}.",
                              fix=f"Delete the row from the {rq} statement and add it to {bq} through correction statements.")
            else:
                res[i] = dict(row=j, code="RETURN-DATE-ERROR", basis="PAN, payment code and amount agree; date differs",
                              expl=f"Credited on {b['date']:%d-%b-%Y}; statement shows {r['date']:%d-%b-%Y}.",
                              fix=f"Correct the date in a {rq} correction statement.")
    # R-04 leftovers
    for i, b in bf.items():
        if i not in res:
            res[i] = dict(row=None, code="RETURN-MISSING", basis="No statement row found",
                          expl=f"TDS of {inr(b['tds'])} deducted on {b['date']:%d-%b-%Y} under code {b['code']} is not in the {quarter_of(b['date'])} statement; the deductee gets no credit.",
                          fix=f"Add the row in a {quarter_of(b['date'])} correction statement, tagged to the existing challan.")
    extras = []
    matched_doc = {res[i]["row"]: B.loc[i, "doc_no"] for i in res if res[i]["row"] is not None}
    for j, r in rf.items():
        if j in used:
            continue
        twin = next((matched_doc[k] for k in matched_doc if rf[k] == r), None)
        rr = R.loc[j]
        extras.append(dict(row=j, code="EXTRA-RETURN", repeats=twin or "",
                           expl=(f"Repeats the row for {twin} (same PAN, code, date and amount); no second bill in the books."
                                 if twin else f"Statement row (PAN {r['pan']}, code {r['code']}, {r['date']:%d-%b-%Y}, {inr(r['amt'])}) matches no books entry."),
                           fix=f"Delete the row in a {rr['quarter']} correction statement."))
    for i, m in res.items():
        m.setdefault("expl", "")
        m.setdefault("fix", "")
        if m["row"] is not None:
            r = R.loc[m["row"]]
            m["deposit_short"] = r["deposited"] < r["tds"] and m["code"] != "RETURN-TDS-MISMATCH"
        else:
            m["deposit_short"] = False
    return res, extras

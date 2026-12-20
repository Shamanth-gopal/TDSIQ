"""Score a run against an answer key. Answer keys ship with the synthetic samples and are built by
the generator from its own ground truth, independently of the engine.

Checks per bill: TDS as per law, law-vs-books exception, books-vs-return exception and three-way
result. Plus: statement rows not in books, challan exceptions and headline totals."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from openpyxl import load_workbook


@dataclass
class Score:
    expected: int
    correct: int
    misses: pd.DataFrame

    @property
    def accuracy(self) -> float:
        return self.correct / self.expected if self.expected else 0.0

    def __str__(self) -> str:
        return f"{self.correct}/{self.expected}"


def _rows(ws):
    rows = list(ws.iter_rows(values_only=True))
    return [dict(zip(rows[0], r)) for r in rows[1:] if r and r[0] is not None]


TOTAL_MAP = {"TDS as per law": "law", "TDS as per books": "books", "TDS as per books - filed quarters": "books_filed",
             "TDS as per filed statements": "return", "TDS deposited per filed statements": "return_deposited",
             "Total deposited in challans": "challans", "Short deduction": "short", "Excess deduction": "excess"}


def score(result, answer_key_path) -> Score:
    wb = load_workbook(answer_key_path, data_only=True)
    det = result.detail.set_index("Doc No", drop=False)
    det = det[det["Doc No"] != "Not in books"]
    exp_n, ok, misses = 0, 0, []

    def check(what, ref, expected, got):
        nonlocal exp_n, ok
        exp_n += 1
        e = expected if expected not in (None,) else ""
        g = got if got not in (None,) else ""
        if str(e) == str(g):
            ok += 1
        else:
            misses.append({"Check": what, "Reference": ref, "Expected": e, "Engine": g})

    for k in _rows(wb["Expected Bills"]):
        doc = k["Doc No"]
        if str(doc).startswith("Return"):
            continue
        if doc not in det.index:
            check("bill present", doc, "present", "missing")
            continue
        r = det.loc[doc]
        check("TDS as per law", doc, int(k["TDS as per Law"]), int(r["TDS as per Law"]))
        check("Law vs books exception", doc, k["Law vs Books Exception"], r["Law vs Books Exception"])
        check("Books vs return exception", doc, k["Books vs Return Exception"], r["Books vs Return Exception"])
        check("Three-way result", doc, k["Three-Way Result"], r["Three-Way Result"])
    extra_exp = sum(1 for k in _rows(wb["Expected Bills"]) if str(k["Doc No"]).startswith("Return"))
    check("Statement rows not in books", "count", extra_exp, int((result.detail["Doc No"] == "Not in books").sum()))
    got_ch = set()
    for _, e in result.exceptions[result.exceptions["layer"] == "Challan"].iterrows():
        period = e["ref"].split(" ")[0] if e["code"] == "LATE-DEPOSIT" else None
        got_ch.add((e["code"], period or e["expl"][:8], ""))
    ch = result.challans
    for k in _rows(wb["Expected Challans"]):
        code, period, pcode = k["Exception Code"], k["Tax Period"], k.get("Payment Code") or ""
        if code == "LATE-DEPOSIT":
            hit = any(c == code and p == period for c, p, _ in got_ch)
        else:
            hit = bool(len(ch[(ch["period"] == period) & (ch["code"] == str(pcode)) & ch["issues"].str.contains(code + r"(?:$|,)", regex=True)]))
            hit = hit and any(e == code for e in result.exceptions["code"])
        check("Challan exception", f"{code} {period} {pcode}".strip(), "found", "found" if hit else "not found")
    n_ch_exp = len(_rows(wb["Expected Challans"]))
    check("Challan exceptions raised", "count", n_ch_exp, int((result.exceptions["layer"] == "Challan").sum()))
    for k in _rows(wb["Expected Totals"]):
        key = TOTAL_MAP.get(k["Measure"])
        if key:
            check("Total", k["Measure"], int(k["Amount"]), int(result.totals[key]))
    return Score(expected=exp_n, correct=ok, misses=pd.DataFrame(misses))

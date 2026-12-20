"""Synthetic TDS test-set generator (ground truth is computed here, independently of the engine).

A case module defines the deductor, the vendors and where errors are planted. `build(case, out_dir)`
writes the five input files and the answer key for one organisation.
"""
from __future__ import annotations

import calendar
import csv
import datetime as dt
import json
import random
from collections import OrderedDict, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

D = dt.date


def rnd(x) -> int:
    return int(Decimal(str(x)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def r100(x) -> int:
    return int(round(x / 100.0)) * 100


# key -> (old section, payment code, rate %)
SEC = {
    "194C-IND": ("194C", "1023", 1.0), "194C-OTH": ("194C", "1024", 2.0),
    "194J-FTS": ("194J(a)", "1026", 2.0), "194J-PROF": ("194J(b)", "1027", 10.0),
    "194I-PM": ("194I(a)", "1008", 2.0), "194I-LB": ("194I(b)", "1009", 10.0),
    "194H": ("194H", "1006", 2.0), "194Q": ("194Q", "1031", 0.1), "194A": ("194A", "1022", 10.0),
    "NIL": ("-", "", 0.0),
}
C2S = {v[1]: v[0] for k, v in SEC.items() if v[1]}
LDC_LIMIT = 1600000


def qtr(d) -> str:
    return {1: "Q4", 2: "Q4", 3: "Q4", 4: "Q1", 5: "Q1", 6: "Q1", 7: "Q2", 8: "Q2", 9: "Q2"}.get(d.month, "Q3")


def months_incl(a: dt.date, b: dt.date) -> int:
    return (b.year - a.year) * 12 + b.month - a.month + 1


def generate(case) -> dict:
    random.seed(case.SEED)
    V = case.VENDORS
    VM = {v["code"]: v for v in V}
    MONTHS = [(2026, m) for m in range(4, 12)]

    inv = []

    def add(code, y, m, base, day=None, narr=None):
        d = D(y, m, day) if day else D(y, m, random.randint(1, 26))
        inv.append(dict(vendor=code, date=d, base=base, narr=narr or VM[code]["nature"]))

    for y, m in MONTHS:
        for spec in case.SCHEDULE:
            code, months, amount = spec[0], spec[1], spec[2]
            day = spec[3] if len(spec) > 3 else None
            narr = spec[4] if len(spec) > 4 else None
            if months != "all" and m not in months:
                continue
            base = amount(m) if callable(amount) else amount
            add(code, y, m, base, day, narr)
    inv.sort(key=lambda r: (r["date"], r["vendor"]))

    vcount = {}
    for r in inv:
        v = VM[r["vendor"]]
        vcount[r["vendor"]] = vcount.get(r["vendor"], 0) + 1
        prefix = "".join(w[0] for w in v["name"].split()[:2]).upper()
        r["inv_no"] = f"{prefix}/26-27/{vcount[r['vendor']]:03d}"
        r["gst_rate"] = v["gst"]
        r["gst"] = rnd(r["base"] * v["gst"] / 100)
        r["total"] = r["base"] + r["gst"]
        last = calendar.monthrange(r["date"].year, r["date"].month)[1]
        r["post"] = min(r["date"] + dt.timedelta(days=random.randint(0, 3)), D(r["date"].year, r["date"].month, last))

    # duplicate posting
    src = next(r for r in inv if r["vendor"] == case.DUPLICATE[0] and r["date"].month == case.DUPLICATE[1])
    dup = dict(src)
    dup["post"] = src["post"] + dt.timedelta(days=9)
    dup["is_dup"] = True
    inv.append(dup)
    inv.sort(key=lambda r: (r["post"], r["vendor"]))
    for n, r in enumerate(inv, 1):
        r["doc"] = f"{case.DOC_PREFIX}-{n:04d}"
    dup["dup_of"] = src["doc"]

    # ---------------- correct TDS (ground truth) ----------------
    cum, untaxed, crossed = {}, {}, {}
    ldc_used = 0.0
    for r in inv:
        v = VM[r["vendor"]]
        key = v["key"]
        code = r["vendor"]
        r.update(exp_key=key, exp_base=0, exp_rate=0.0, exp_tds=0, exp_note="")
        if r.get("is_dup"):
            r["exp_note"] = f"Duplicate of {r['dup_of']}"
            continue
        prev = cum.get(code, 0)
        cum[code] = prev + r["base"]
        nopan = not v["pan"]
        if key == "NIL":
            continue
        if key in ("194C-IND", "194C-OTH"):
            if r["base"] > 30000 or crossed.get(code):
                b = r["base"]
                if not crossed.get(code) and cum[code] > 100000:
                    b += untaxed.get(code, 0)
                    untaxed[code] = 0
                    crossed[code] = True
                r["exp_base"] = b
            elif cum[code] > 100000:
                r["exp_base"] = r["base"] + untaxed.get(code, 0)
                untaxed[code] = 0
                crossed[code] = True
            else:
                untaxed[code] = untaxed.get(code, 0) + r["base"]
            r["exp_rate"] = 20.0 if nopan else SEC[key][2]
        elif key in ("194J-PROF", "194J-FTS", "194H", "194A"):
            thr = {"194J-PROF": 50000, "194J-FTS": 50000, "194H": 20000, "194A": 10000}[key]
            if crossed.get(code):
                r["exp_base"] = r["base"]
            elif cum[code] > thr:
                r["exp_base"] = r["base"] + untaxed.get(code, 0)
                untaxed[code] = 0
                crossed[code] = True
            else:
                untaxed[code] = untaxed.get(code, 0) + r["base"]
            r["exp_rate"] = 20.0 if nopan else SEC[key][2]
            if v.get("ldc"):
                room = max(v.get("ldc_limit", LDC_LIMIT) - ldc_used, 0)
                at_l = min(room, r["exp_base"])
                at_n = r["exp_base"] - at_l
                ldc_used += at_l
                r["exp_tds"] = rnd(at_l * 0.02 + at_n * SEC[key][2] / 100)
                r["exp_rate"] = 2.0 if at_n == 0 else (SEC[key][2] if at_l == 0 else round(r["exp_tds"] / r["exp_base"] * 100, 4))
                continue
        elif key in ("194I-LB", "194I-PM"):
            if r["base"] > 50000:
                r["exp_base"] = r["base"]
                r["exp_rate"] = SEC[key][2]
        elif key == "194Q":
            if prev >= 5000000:
                r["exp_base"] = r["base"]
            elif cum[code] > 5000000:
                r["exp_base"] = cum[code] - 5000000
            r["exp_rate"] = 0.1 if r["exp_base"] else 0.0
        r["exp_tds"] = rnd(r["exp_base"] * r["exp_rate"] / 100)

    # ---------------- books (planted errors) ----------------
    E = case.BOOK_ERRORS
    for r in inv:
        code, m = r["vendor"], r["post"].month
        r.update(bk_key=r["exp_key"], bk_base=r["exp_base"], bk_rate=r["exp_rate"], err=None)
        v = VM[code]
        if v.get("ldc"):
            r["bk_base"], r["bk_rate"] = r["base"], 2.0
            if r["exp_rate"] != 2.0:
                r["err"] = "CERTIFICATE-CAP-EXCEEDED"
        if code == E["firm_at_individual_rate"]:
            r["bk_key"], r["bk_rate"], r["err"] = "194C-IND", 1.0, "194C-ENTITY-RATE"
        if (code, m) == E["professional_as_contract"]:
            r["bk_key"], r["bk_rate"], r["err"] = "194C-OTH", 2.0, "SECTION-MISCLASSIFIED"
        if (code, m) == E["rent_not_deducted"]:
            r["bk_key"], r["bk_base"], r["bk_rate"], r["err"] = "NIL", 0, 0.0, "TDS-OMITTED"
        if (code, m) == E["gst_in_base"]:
            r["bk_base"], r["err"] = r["total"], "GST-IN-TDS-BASE"
        if code == E["catchup_missed"] and r["exp_base"] > r["base"]:
            r["bk_base"], r["err"] = r["base"], "CATCH-UP-MISSED"
        if code == E["goods_194q"] and 0 < r["exp_base"] < r["base"]:
            r["bk_base"], r["err"] = r["base"], "194Q-FULL-BILL"
        if code == E["no_pan"]:
            r["bk_rate"] = 1.0
            if r["exp_base"]:
                r["err"] = "NO-PAN-RATE"
        if code == E["deducted_below_threshold"]:
            r["bk_key"], r["bk_base"], r["bk_rate"], r["err"] = "194J-PROF", r["base"], 10.0, "DEDUCTED-BELOW-THRESHOLD"
        if (code, m) == E["machinery_at_building_rate"]:
            r["bk_key"], r["bk_rate"], r["err"] = "194I-LB", 10.0, "RENT-RATE"
        if r.get("is_dup"):
            r["bk_key"], r["bk_base"], r["bk_rate"], r["err"] = VM[code]["key"], r["base"], SEC[VM[code]["key"]][2], "DUPLICATE-BILL"
        r["bk_tds"] = rnd(r["bk_base"] * r["bk_rate"] / 100)
        r["net"] = r["total"] - r["bk_tds"]

    # ---------------- challans ----------------
    chal = OrderedDict()
    random.seed(case.CHALLAN_SEED)
    serial = case.CHALLAN_START
    for (y, m) in MONTHS:
        by = defaultdict(int)
        for r in inv:
            if r["post"].month == m and r["bk_tds"]:
                by[SEC[r["bk_key"]][1]] += r["bk_tds"]
        for c in sorted(by):
            serial += 1
            due = D(2026, m + 1, 7)
            dep = D(2026, m + 1, case.LATE_DAY) if m == case.LATE_MONTH else D(2026, m + 1, random.choice([4, 5, 6]))
            short = case.SHORT_DEPOSIT[2] if (m, c) == case.SHORT_DEPOSIT[:2] else 0
            chal[(m, c)] = dict(sr=f"{serial:05d}", bsr=case.BSR, date=dep, due=due, code=c, booked=by[c], tax=by[c] - short, m=m)

    # ---------------- filed statements (Q1, Q2) ----------------
    R = case.RETURN_ERRORS

    def pick(vendor, month):
        return next(r for r in inv if r["vendor"] == vendor and r["post"].month == month and not r.get("is_dup"))
    missing = pick(*R["missing"])["doc"]
    panerr = pick(*R["pan"])["doc"]
    coderr = pick(*R["code"])["doc"]
    amterr = pick(*R["tds"])["doc"]
    qtrerr = pick(*R["quarter"])["doc"]
    extra_src = pick(*R["extra"])["doc"]
    bkmap = {r["doc"]: r["bk_tds"] for r in inv}
    ret = []
    for r in inv:
        q = qtr(r["post"])
        if q not in case.FILED_QUARTERS:
            continue
        v = VM[r["vendor"]]
        transporter = v.get("transporter", False)
        if not r["bk_tds"] and not transporter:
            continue
        if r["doc"] == missing:
            continue
        bkcode = SEC[r["bk_key"]][1] if r["bk_tds"] else "1023"
        row = dict(doc=r["doc"], q=q, pan=v["pan"] or "PANNOTAVBL", name=v["name"], code=bkcode, date=r["post"],
                   amt=r["bk_base"] if r["bk_tds"] else r["base"], rate=r["bk_rate"] if r["bk_tds"] else 0, tds=r["bk_tds"],
                   ded_date=r["post"] if r["bk_tds"] else None, remark="", cert="", m=r["post"].month,
                   chal_code=bkcode if r["bk_tds"] else None, rerr=None)
        if transporter:
            row["remark"] = "T - transporter, no deduction (PAN furnished)"
        if v.get("ldc") and r["bk_rate"] == 2.0:
            row["remark"], row["cert"] = "A - lower deduction certificate", v["ldc"]
        if r["doc"] == panerr:
            p = row["pan"]
            row["pan"], row["rerr"] = p[:6] + p[7] + p[6] + p[8:], "RETURN-PAN-ERROR"
        if r["doc"] == coderr:
            row["code"], row["rerr"] = case.WRONG_RETURN_CODE, "RETURN-CODE-ERROR"
        if r["doc"] == amterr:
            t = str(row["tds"])
            row["tds"] = int(t[:-2] + t[-1] + t[-2]) if t[-1] != t[-2] else row["tds"] - 90
            row["rerr"] = "RETURN-TDS-MISMATCH"
        if r["doc"] == qtrerr:
            nq = {"Q1": ("Q2", D(2026, 7, 1)), "Q2": ("Q3", D(2026, 10, 1))}[q]
            row["q"], row["date"], row["ded_date"], row["rerr"] = nq[0], nq[1], nq[1], "RETURN-QUARTER-ERROR"
        ret.append(row)
        if r["doc"] == extra_src:
            x = dict(row)
            x.update(doc=None, rerr="EXTRA-RETURN", extra_of=r["doc"])
            ret.append(x)
    cons = defaultdict(int)
    for row in sorted(ret, key=lambda x: (x["q"], x["date"], x["doc"] or "ZZZ")):
        if not row["tds"]:
            row["dep"], row["ch"] = 0, None
            continue
        ch = chal[(row["m"], row["chal_code"])]
        avail = ch["tax"] - cons[(row["m"], row["chal_code"])]
        own = bkmap.get(row["doc"], 0)
        row["dep"] = max(min(row["tds"], own, avail), 0)
        cons[(row["m"], row["chal_code"])] += row["dep"]
        row["ch"] = ch
    ret.sort(key=lambda x: (x["q"], x["date"], x["name"]))
    for i, row in enumerate(ret, 1):
        row["sr"] = i
    return dict(inv=inv, chal=chal, ret=ret, VM=VM, V=V,
                planted=dict(missing=missing, pan=panerr, code=coderr, tds=amterr, quarter=qtrerr, extra=extra_src))


# ============================================================ writers
HF = Font(bold=True, color="FFFFFF")
HB = PatternFill("solid", fgColor="1F3864")
INR = '#,##0;(#,##0);"-"'
DTF = "dd-mmm-yyyy"


def _sheet(wb, title, header, rows, fmts=None, widths=None, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = HF, HB
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(r)
    for i, h in enumerate(header, 1):
        L = get_column_letter(i)
        if fmts and h in fmts:
            for c in ws[L][1:]:
                c.number_format = fmts[h]
        ws.column_dimensions[L].width = (widths or {}).get(h, max(11, min(40, len(h) + 2)))
    ws.freeze_panes = "B2"
    return ws


def write_inputs(case, g, out: Path):
    inv, VM, V, chal, ret = g["inv"], g["VM"], g["V"], g["chal"], g["ret"]
    out.mkdir(parents=True, exist_ok=True)
    # 1. books
    wb = Workbook()
    H = ["Doc No", "Posting Date", "Invoice No", "Invoice Date", "Vendor Code", "Vendor Name", "PAN", "Expense Head",
         "Nature of Expense", "Taxable Value", "GST %", "GST Amount", "Invoice Total", "TDS Section (Books)",
         "Payment Code (Books)", "TDS Rate % (Books)", "TDS Base (Books)", "TDS Amount (Books)", "Net Payable"]
    rows = []
    for r in inv:
        v = VM[r["vendor"]]
        has = r["bk_tds"] > 0
        rows.append([r["doc"], r["post"], r["inv_no"], r["date"], v["code"], v["name"], v["pan"] or "PANNOTAVBL", v["head"],
                     r["narr"], r["base"], r["gst_rate"], r["gst"], r["total"], SEC[r["bk_key"]][0] if has else "",
                     SEC[r["bk_key"]][1] if has else "", r["bk_rate"] if has else 0, r["bk_base"] if has else 0,
                     r["bk_tds"], r["net"]])
    rows.append(["Total"] + [""] * 8 + [sum(r["base"] for r in inv), "", sum(r["gst"] for r in inv), sum(r["total"] for r in inv),
                 "", "", "", sum(r["bk_base"] for r in inv if r["bk_tds"]), sum(r["bk_tds"] for r in inv), sum(r["net"] for r in inv)])
    _sheet(wb, "Purchase Register", H, rows,
           {h: INR for h in ("Taxable Value", "GST Amount", "Invoice Total", "TDS Base (Books)", "TDS Amount (Books)", "Net Payable")}
           | {"Posting Date": DTF, "Invoice Date": DTF},
           {"Vendor Name": 34, "Nature of Expense": 40, "Expense Head": 24, "Invoice No": 16}, first=True)
    wb.save(out / "books.xlsx")
    # 2. vendor master
    with open(out / "vendor_master.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Vendor Code", "Vendor Name", "PAN", "Entity Type", "Nature of Supply", "Declarations / Certificates"])
        for v in V:
            w.writerow([v["code"], v["name"], v["pan"] or "PANNOTAVBL", v["entity"], v["nature"], v.get("notes", "")])
    # 3. ledger master (optional)
    if getattr(case, "LEDGER_MASTER", None):
        with open(out / "ledger_master.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Expense Head", "TDS Nature"])
            for k, val in case.LEDGER_MASTER.items():
                w.writerow([k, val])
    # 4. console
    cw = Workbook()
    q_rows = []
    for q, label, filed, due, token in case.STATEMENTS:
        rs = [x for x in ret if x["q"] == q]
        q_rows.append([label, "Filed - regular" if filed else "Not yet filed", token, filed, due, len(rs),
                       sum(x["tds"] for x in rs), sum(x["dep"] for x in rs)])
    _sheet(cw, "Statement Status", ["Quarter", "Status", "Token / Acknowledgement No", "Date Filed", "Due Date", "Deductee Rows",
                                    "TDS Deducted (Reported)", "TDS Deposited (Reported)"], q_rows,
           {"Date Filed": DTF, "Due Date": DTF, "TDS Deducted (Reported)": INR, "TDS Deposited (Reported)": INR},
           {"Quarter": 20, "Token / Acknowledgement No": 26}, first=True)
    dd = [[x["q"], x["sr"], x["ch"]["sr"] if x["ch"] else "", x["ch"]["bsr"] if x["ch"] else "", x["ch"]["date"] if x["ch"] else None,
           x["pan"], x["name"], x["code"], C2S.get(x["code"], "194C"), x["date"], x["amt"], x["rate"], x["tds"], x["dep"],
           x["ded_date"], x["remark"], x["cert"]] for x in ret]
    _sheet(cw, "Deductee Details", ["Quarter", "Deductee Sr No", "Challan Serial No", "BSR Code", "Challan Deposit Date",
                                    "Deductee PAN", "Deductee Name", "Payment Code", "Section", "Date of Payment / Credit",
                                    "Amount Paid / Credited", "TDS Rate %", "TDS Deducted", "TDS Deposited", "Date of Deduction",
                                    "Reason for Lower / Non-deduction", "Certificate No"], dd,
           {"Challan Deposit Date": DTF, "Date of Payment / Credit": DTF, "Amount Paid / Credited": INR, "TDS Deducted": INR,
            "TDS Deposited": INR, "Date of Deduction": DTF},
           {"Deductee Name": 34, "Reason for Lower / Non-deduction": 36, "Certificate No": 24})
    used = defaultdict(int)
    for x in ret:
        if x["ch"]:
            used[x["ch"]["sr"]] += x["dep"]
    ch_rows = [[ch["sr"], ch["bsr"], ch["date"], c, C2S[c], f"{calendar.month_abbr[m]}-2026", ch["tax"], 0, 0, ch["tax"],
                used.get(ch["sr"], 0), ch["tax"] - used.get(ch["sr"], 0)] for (m, c), ch in chal.items()]
    _sheet(cw, "Challan Details", ["Challan Serial No", "BSR Code", "Date of Deposit", "Payment Code", "Section", "Tax Period",
                                   "Tax", "Interest", "Fee", "Total Deposited", "Amount Consumed in Filed Statements",
                                   "Balance Available"], ch_rows,
           {"Date of Deposit": DTF, "Tax": INR, "Interest": INR, "Fee": INR, "Total Deposited": INR,
            "Amount Consumed in Filed Statements": INR, "Balance Available": INR})
    cw.save(out / "tds_console.xlsx")
    # 5. org.json
    (out / "org.json").write_text(json.dumps(case.ORG, indent=2))


def three_way_result(law_status, ret_status, filed):
    if not filed:
        return "Not filed: law and books agree" if law_status == "ok" else "Not filed: law vs books exception"
    lb, br, dep = law_status != "ok", ret_status == "mismatch", ret_status == "deposit"
    if not (lb or br or dep):
        return "All three agree"
    if lb and br:
        return "Law vs books + books vs return exception"
    if lb:
        return "Law vs books exception"
    if br:
        return "Books vs return exception"
    return "Deposit short"


def write_answer_key(case, g, out: Path):
    """Answer key in the engine's vocabulary, built from the generator's own ground truth."""
    inv, ret, chal, P = g["inv"], g["ret"], g["chal"], g["planted"]
    by_doc = {x["doc"]: x for x in ret if x["doc"]}
    rows = []
    for r in inv:
        q = qtr(r["post"])
        filed = q in case.FILED_QUARTERS
        x = by_doc.get(r["doc"])
        rcode = ""
        ret_status = "ok"
        if filed:
            if r["doc"] == P["missing"]:
                rcode, ret_status = "RETURN-MISSING", "mismatch"
            elif x and x["rerr"]:
                rcode, ret_status = x["rerr"], "mismatch"
            elif x and x["dep"] < x["tds"]:
                ret_status = "deposit"
        rows.append([r["doc"], r["exp_tds"], r["bk_tds"], r["err"] or "", rcode,
                     three_way_result("bad" if r["err"] else "ok", ret_status, filed)])
    for x in ret:
        if x["doc"] is None:
            rows.append([f"Return {x['q']} Sr {x['sr']}", 0, 0, "", "EXTRA-RETURN", "Not in books"])
    ch_rows = []
    late = sorted({ch["m"] for ch in chal.values() if ch["date"] > ch["due"]})
    for m in late:
        ch_rows.append(["LATE-DEPOSIT", f"{calendar.month_abbr[m]}-2026", ""])
    for (m, c), ch in chal.items():
        if ch["booked"] > ch["tax"]:
            ch_rows.append(["SHORT-DEPOSIT", f"{calendar.month_abbr[m]}-2026", c])
    miss = next(r for r in inv if r["doc"] == P["missing"])
    ch_rows.append(["UNUSED-BALANCE", f"{calendar.month_abbr[miss['post'].month]}-2026", SEC[miss["bk_key"]][1]])
    filedq = case.FILED_QUARTERS
    tot = [["TDS as per law", sum(r["exp_tds"] for r in inv)],
           ["TDS as per books", sum(r["bk_tds"] for r in inv)],
           ["TDS as per books - filed quarters", sum(r["bk_tds"] for r in inv if qtr(r["post"]) in filedq)],
           ["TDS as per filed statements", sum(x["tds"] for x in ret)],
           ["TDS deposited per filed statements", sum(x["dep"] for x in ret)],
           ["Total deposited in challans", sum(ch["tax"] for ch in chal.values())],
           ["Short deduction", sum(max(r["exp_tds"] - r["bk_tds"], 0) for r in inv)],
           ["Excess deduction", sum(max(r["bk_tds"] - r["exp_tds"], 0) for r in inv)]]
    wb = Workbook()
    _sheet(wb, "Expected Bills", ["Doc No", "TDS as per Law", "TDS as per Books", "Law vs Books Exception",
                                  "Books vs Return Exception", "Three-Way Result"], rows,
           {"TDS as per Law": INR, "TDS as per Books": INR}, {"Three-Way Result": 40, "Law vs Books Exception": 28,
                                                                "Books vs Return Exception": 26}, first=True)
    _sheet(wb, "Expected Challans", ["Exception Code", "Tax Period", "Payment Code"], ch_rows)
    _sheet(wb, "Expected Totals", ["Measure", "Amount"], tot, {"Amount": INR}, {"Measure": 40})
    wb.save(out / "answer_key.xlsx")


def build(case, out_dir):
    g = generate(case)
    write_inputs(case, g, Path(out_dir))
    write_answer_key(case, g, Path(out_dir))
    return g

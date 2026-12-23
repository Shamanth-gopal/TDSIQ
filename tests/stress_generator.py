# Random TDSIQ datasets with an independent oracle - used by tests/test_stress_random.py.
"""Random TDSIQ stress datasets with an independent oracle (no TDSIQ code imported).

The oracle follows TDSIQ's documented rulebook (docs/rules.md). Separate 'probe' datasets test
points of law where the rulebook and the Act may differ.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import random
import string
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd

D = dt.date
NATURE_HEAD = {"contract": "Housekeeping Contract", "transport": "Freight Inward", "professional": "Legal & Professional",
               "technical": "IT Support Services", "rent_building": "Office Rent", "rent_machinery": "Equipment Hire",
               "commission": "Sales Commission", "goods": "Raw Material Purchase", "interest": "Interest on ICD"}
SEC = {  # key: (old section, code, rate, single, yearly, monthly, excess)
    "194C-IND": ("194C", "1023", 1.0, 30000, 100000, 0, 0), "194C-OTH": ("194C", "1024", 2.0, 30000, 100000, 0, 0),
    "194J-FTS": ("194J(a)", "1026", 2.0, 0, 50000, 0, 0), "194J-PROF": ("194J(b)", "1027", 10.0, 0, 50000, 0, 0),
    "194I-PM": ("194I(a)", "1008", 2.0, 0, 0, 50000, 0), "194I-LB": ("194I(b)", "1009", 10.0, 0, 0, 50000, 0),
    "194H": ("194H", "1006", 2.0, 0, 20000, 0, 0), "194Q": ("194Q", "1031", 0.1, 0, 0, 0, 5000000),
    "194A": ("194A", "1022", 10.0, 0, 10000, 0, 0),
}
ENTITY_CHAR = {"Company": "C", "Firm": "F", "LLP": "F", "Individual": "P", "HUF": "H", "Trust": "T"}


def rnd(x):
    return int(Decimal(str(round(x, 6))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def quarter(d):
    return {4: "Q1", 5: "Q1", 6: "Q1", 7: "Q2", 8: "Q2", 9: "Q2", 10: "Q3", 11: "Q3", 12: "Q3"}.get(d.month, "Q4")


def key_for(nature, entity, turnover):
    if nature in ("contract", "transport"):
        return "194C-IND" if entity in ("Individual", "HUF") else "194C-OTH"
    return {"professional": "194J-PROF", "technical": "194J-FTS", "rent_building": "194I-LB", "rent_machinery": "194I-PM",
            "commission": "194H", "interest": "194A", "goods": "194Q" if turnover else None}[nature]


class TdsScenario:
    def __init__(self, seed, n_vendors=24, turnover=True, plant=True, start=D(2026, 4, 1), end=D(2026, 11, 30),
                 probes=()):
        self.R = random.Random(seed)
        self.seed, self.turnover, self.start, self.end = seed, turnover, start, end
        self.vendors, self.bills = [], []
        self.planted_l2, self.planted_l3, self.planted_l4 = [], [], []
        self.probes = probes
        self._vendors(n_vendors)
        self._bills()
        self._oracle()
        self._books(plant)

    # ---------------------------------------------------------------- data
    def _pan(self, entity):
        R = self.R
        return "".join(R.choice(string.ascii_uppercase) for _ in range(3)) + ENTITY_CHAR[entity] + R.choice(string.ascii_uppercase) \
            + f"{R.randint(1000, 9999)}" + R.choice(string.ascii_uppercase)

    def _vendors(self, n):
        R = self.R
        natures = ["contract", "contract", "contract", "transport", "transport", "professional", "professional", "technical",
                   "rent_building", "rent_building", "rent_machinery", "commission", "interest", "goods"]
        for i in range(n):
            nat = natures[i % len(natures)] if i < len(natures) else R.choice(natures)
            ent = R.choice(["Company", "Company", "Firm", "LLP", "Individual", "Individual", "HUF"])
            v = dict(code=f"V{i + 1:03d}", name=f"Vendor {i + 1:03d} {nat.title()} {ent}", entity=ent, nature=nat,
                     pan=self._pan(ent), ldc=None, transporter=False)
            self.vendors.append(v)
        # special vendors
        tr = [v for v in self.vendors if v["nature"] == "transport"]
        tr[0]["transporter"] = True
        nopan = [v for v in self.vendors if v["nature"] in ("contract", "professional")][-1]
        nopan["pan"] = "PANNOTAVBL"
        ldc_v = [v for v in self.vendors if v["nature"] in ("professional", "contract") and v["pan"] != "PANNOTAVBL"][0]
        ldc_v["ldc"] = dict(cert=f"LDC/{self.seed}/01", rate=self.R.choice([0.5, 1.0]), limit=self.R.choice([150000, 250000]),
                            valid_from=self.start, valid_to=D(self.end.year + 1, 3, 31))
        if self.turnover is False:
            for v in self.vendors:
                if v["nature"] == "goods":
                    v["nature"] = "contract"
        self.V = {v["code"]: v for v in self.vendors}

    def _date(self):
        return self.start + dt.timedelta(days=self.R.randint(0, (self.end - self.start).days))

    def _bills(self):
        R = self.R
        for v in self.vendors:
            n = v["nature"]
            if n in ("rent_building", "rent_machinery"):
                m = self.start
                while m <= self.end:
                    amt = R.choice([30000, 45000, 50000, 60000, 90000, 150000]) if n == "rent_building" else R.choice([20000, 40000, 55000, 64000])
                    self.bills.append(dict(v=v["code"], date=m.replace(day=min(28, R.randint(1, 10))), amt=float(amt)))
                    m = (m.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
            elif n == "goods":
                for _ in range(R.randint(6, 10)):
                    self.bills.append(dict(v=v["code"], date=self._date(), amt=float(R.randint(4, 14) * 100000)))
            elif n == "interest":
                for _ in range(R.randint(3, 6)):
                    self.bills.append(dict(v=v["code"], date=self._date(), amt=float(R.randint(15, 45) * 100)))
            elif n == "commission":
                for _ in range(R.randint(2, 6)):
                    self.bills.append(dict(v=v["code"], date=self._date(), amt=float(R.randint(20, 120) * 100)))
            elif n in ("professional", "technical"):
                for _ in range(R.randint(1, 5)):
                    self.bills.append(dict(v=v["code"], date=self._date(), amt=float(R.randint(5, 60) * 1000)))
            else:  # contract / transport
                for _ in range(R.randint(2, 8)):
                    amt = R.choice([R.randint(5, 29) * 1000, R.randint(31, 180) * 1000, 30000])
                    self.bills.append(dict(v=v["code"], date=self._date(), amt=float(amt)))
        # one duplicate bill
        b0 = R.choice([b for b in self.bills if self.V[b["v"]]["nature"] in ("contract", "professional")])
        self.bills.sort(key=lambda b: b["date"])
        for i, b in enumerate(self.bills, start=1):
            b["inv"] = f"{b['v']}/INV/{i:04d}"
            b["inv_date"] = b["date"] - dt.timedelta(days=self.R.randint(0, 4))
        dup = dict(b0)
        dup["date"] = min(self.end, b0["date"] + dt.timedelta(days=self.R.randint(1, 20)))
        dup["dup"] = True
        self.bills.append(dup)
        self.bills.sort(key=lambda b: (b["date"], b.get("dup", False)))
        for i, b in enumerate(self.bills, start=1):
            b["doc"] = f"PV-{i:04d}"
            b["gst"] = round(b["amt"] * 0.18, 2) if self.V[b["v"]]["nature"] not in ("interest",) else 0.0

    # ---------------------------------------------------------------- oracle (rulebook)
    def _oracle(self):
        cum, untaxed, crossed, ldc_used, seen = {}, {}, {}, {}, {}
        for b in sorted(self.bills, key=lambda b: (b["date"], b["doc"])):
            v = self.V[b["v"]]
            pan_ok = v["pan"] != "PANNOTAVBL"
            key = key_for(v["nature"], v["entity"], self.turnover)
            b.update(law_key=key, law_base=0.0, law_rate=0.0, law_tds=0, catchup=False, is_dup=False, ldc_split=False, crossing=False)
            dk = (v["code"], b["inv"], b["inv_date"], b["amt"])
            if dk in seen:
                b["is_dup"] = True
                continue
            seen[dk] = b["doc"]
            if key is None:
                continue
            old, code, rate, single, yearly, monthly, excess = SEC[key]
            ck = (v["code"], "194C" if old == "194C" else key)
            prev = cum.get(ck, 0.0)
            cum[ck] = prev + b["amt"]
            if v["nature"] == "transport" and v["transporter"] and pan_ok:
                b["law_key"] = "NIL"
                continue
            base = 0.0
            if monthly:
                base = b["amt"] if b["amt"] > monthly else 0.0
            elif excess:
                if prev >= excess:
                    base = b["amt"]
                elif cum[ck] > excess:
                    base = cum[ck] - excess
                    b["crossing"] = True
            else:
                if crossed.get(ck):
                    base = b["amt"]
                elif cum[ck] > yearly:
                    base = b["amt"] + untaxed.get(ck, 0.0)
                    b["catchup"] = untaxed.get(ck, 0.0) > 0
                    untaxed[ck] = 0.0
                    crossed[ck] = True
                elif single and b["amt"] > single:
                    base = b["amt"]
                else:
                    untaxed[ck] = untaxed.get(ck, 0.0) + b["amt"]
            if not pan_ok and base:
                rate = 5.0 if key == "194Q" else 20.0
            tds = rnd(base * rate / 100)
            if v["ldc"] and base and pan_ok:
                l = v["ldc"]
                if l["valid_from"] <= b["date"] <= l["valid_to"]:
                    used = ldc_used.get(v["code"], 0.0)
                    at_l = min(max(l["limit"] - used, 0.0), base)
                    ldc_used[v["code"]] = used + at_l
                    tds = rnd(at_l * l["rate"] / 100 + (base - at_l) * rate / 100)
                    b["ldc_split"] = 0 < at_l < base or at_l == 0
                    rate = l["rate"] if at_l == base else round(tds / base * 100, 4)
            b.update(law_base=base, law_rate=rate if base else 0.0, law_tds=tds)

    # ---------------------------------------------------------------- books (correct, then planted errors)
    def _books(self, plant):
        for b in self.bills:
            k = b["law_key"]
            if b["law_tds"] and k in SEC:
                old, code, rate = SEC[k][0], SEC[k][1], b["law_rate"]
                b.update(bk_sec=old, bk_code=code, bk_rate=rate, bk_base=b["law_base"], bk_tds=b["law_tds"])
            else:
                b.update(bk_sec="", bk_code="", bk_rate=0.0, bk_base=0.0, bk_tds=0)
        if not plant:
            return
        R = self.R
        used = set()

        def pick(cond):
            c = [b for b in self.bills if b["doc"] not in used and cond(b)]
            if not c:
                return None
            b = R.choice(c)
            used.add(b["doc"])
            return b

        V = self.V
        plain = lambda b: not b["is_dup"] and not b["catchup"] and not b["crossing"] and not V[b["v"]]["ldc"] \
            and V[b["v"]]["pan"] != "PANNOTAVBL"
        b = pick(lambda b: plain(b) and b["law_key"] == "194C-OTH" and b["law_tds"] > 0)
        if b:
            b.update(bk_code="1023", bk_rate=1.0, bk_tds=rnd(b["bk_base"] * 0.01)); self.planted_l2.append(("194C-ENTITY-RATE", b["doc"]))
        b = pick(lambda b: plain(b) and b["law_key"] == "194J-PROF" and b["law_tds"] > 0)
        if b:
            b.update(bk_sec="194C", bk_code="1024", bk_rate=2.0, bk_tds=rnd(b["bk_base"] * 0.02)); self.planted_l2.append(("SECTION-MISCLASSIFIED", b["doc"]))
        b = pick(lambda b: plain(b) and b["law_key"] == "194I-LB" and b["law_tds"] > 0)
        if b:
            b.update(bk_sec="194I(a)", bk_code="1008", bk_rate=2.0, bk_tds=rnd(b["bk_base"] * 0.02)); self.planted_l2.append(("RENT-RATE", b["doc"]))
        b = pick(lambda b: plain(b) and b["law_tds"] > 0 and b["law_key"] != "194Q")
        if b:
            b.update(bk_sec="", bk_code="", bk_rate=0.0, bk_base=0.0, bk_tds=0); self.planted_l2.append(("TDS-OMITTED", b["doc"]))
        b = pick(lambda b: plain(b) and b["law_tds"] == 0 and b["law_key"] in ("194C-OTH", "194C-IND", "194J-FTS", "194H"))
        if b:
            old, code, rate = SEC[b["law_key"]][:3]
            b.update(bk_sec=old, bk_code=code, bk_rate=rate, bk_base=b["amt"], bk_tds=rnd(b["amt"] * rate / 100))
            self.planted_l2.append(("DEDUCTED-BELOW-THRESHOLD", b["doc"]))
        b = pick(lambda b: b["law_key"] == "NIL")
        if b:
            rate = 1.0 if V[b["v"]]["entity"] in ("Individual", "HUF") else 2.0
            b.update(bk_sec="194C", bk_code="1023" if rate == 1 else "1024", bk_rate=rate, bk_base=b["amt"], bk_tds=rnd(b["amt"] * rate / 100))
            self.planted_l2.append(("TDS-NOT-APPLICABLE", b["doc"]))
        b = pick(lambda b: plain(b) and b["law_tds"] > 0 and b["gst"] > 0 and b["law_base"] == b["amt"] and b["law_key"] != "194Q")
        if b:
            tot = b["amt"] + b["gst"]
            b.update(bk_base=tot, bk_tds=rnd(tot * b["bk_rate"] / 100)); self.planted_l2.append(("GST-IN-TDS-BASE", b["doc"]))
        b = pick(lambda b: b["catchup"] and not V[b["v"]]["ldc"] and V[b["v"]]["pan"] != "PANNOTAVBL")
        if b:
            b.update(bk_base=b["amt"], bk_tds=rnd(b["amt"] * b["bk_rate"] / 100)); self.planted_l2.append(("CATCH-UP-MISSED", b["doc"]))
        b = pick(lambda b: b["crossing"])
        if b:
            b.update(bk_base=b["amt"], bk_tds=rnd(b["amt"] * b["bk_rate"] / 100)); self.planted_l2.append(("194Q-FULL-BILL", b["doc"]))
        b = pick(lambda b: V[b["v"]]["pan"] == "PANNOTAVBL" and b["law_tds"] > 0 and not b["is_dup"])
        if b:
            nr = SEC[b["law_key"]][2]
            b.update(bk_rate=nr, bk_tds=rnd(b["bk_base"] * nr / 100)); self.planted_l2.append(("NO-PAN-RATE", b["doc"]))
        b = pick(lambda b: V[b["v"]]["ldc"] and b["law_tds"] > 0 and b["law_rate"] > V[b["v"]]["ldc"]["rate"] and not b["is_dup"])
        if b:
            lr = V[b["v"]]["ldc"]["rate"]
            b.update(bk_rate=lr, bk_tds=rnd(b["bk_base"] * lr / 100)); self.planted_l2.append(("CERTIFICATE-CAP-EXCEEDED", b["doc"]))
        b = next((b for b in self.bills if b["is_dup"]), None)
        if b and b["doc"] not in used:
            orig = next(o for o in self.bills if not o.get("dup") and o["inv"] == b["inv"])
            if orig["law_key"] in SEC:
                old, code, rate = SEC[orig["law_key"]][:3]
                b.update(bk_sec=old, bk_code=code, bk_rate=rate, bk_base=b["amt"], bk_tds=rnd(b["amt"] * rate / 100))
                used.add(b["doc"]); self.planted_l2.append(("DUPLICATE-BILL", b["doc"]))
        self.used = used

    # ---------------------------------------------------------------- console (statements + challans)
    def console(self, plant=True):
        R = self.R
        filed = ["Q1", "Q2"]
        rows = []
        for b in self.bills:
            v = self.V[b["v"]]
            q = quarter(b["date"])
            nil_t = b["law_key"] == "NIL" and b["bk_tds"] == 0
            if q not in filed or not (b["bk_tds"] > 0 or nil_t):
                continue
            rows.append(dict(doc=b["doc"], ch_code=b["bk_code"] or "1024", quarter=q, pan=v["pan"], name=v["name"], code=b["bk_code"] or "1024",
                             section=b["bk_sec"] or "194C", date=b["date"], amount=b["amt"] if nil_t else b["bk_base"],
                             rate=b["bk_rate"], tds=b["bk_tds"], reason="T" if nil_t else ""))
        used = set(self.used)
        if plant:
            cands = [r for r in rows if r["tds"] > 0 and r["doc"] not in used and r["pan"] != "PANNOTAVBL"]
            R.shuffle(cands)
            it = iter(cands)
            r = next(it); used.add(r["doc"]); r["pan"] = r["pan"][:-1] + ("A" if r["pan"][-1] != "A" else "B")
            self.planted_l3.append(("RETURN-PAN-ERROR", r["doc"]))
            r = next(it); used.add(r["doc"]); r["code"] = "1027" if r["code"] != "1027" else "1026"
            self.planted_l3.append(("RETURN-CODE-ERROR", r["doc"]))
            r = next(it); used.add(r["doc"]); r["tds"] = r["tds"] - max(1, r["tds"] // 10)
            self.planted_l3.append(("RETURN-TDS-MISMATCH", r["doc"]))
            r = next(it); used.add(r["doc"]); rows.remove(r)
            self.planted_l3.append(("RETURN-MISSING", r["doc"]))
            r = next(r for r in it if r["date"].day not in (1, 2, 29, 30, 31) and 3 <= r["date"].day <= 25)
            used.add(r["doc"]); r["date"] = r["date"] + dt.timedelta(days=2)
            self.planted_l3.append(("RETURN-DATE-ERROR", r["doc"]))
            extra = dict(next(it))
            extra["doc"] = None
            rows.append(extra)
            self.planted_l3.append(("EXTRA-RETURN", None))
        # challans: one per month and code, deposited on the 5th of next month
        groups = {}
        for b in self.bills:
            if b["bk_tds"] > 0:
                groups.setdefault((b["date"].year, b["date"].month, b["bk_code"]), 0)
                groups[(b["date"].year, b["date"].month, b["bk_code"])] += b["bk_tds"]
        challans = []
        for n, ((y, m, code), amt) in enumerate(sorted(groups.items()), start=1):
            ny, nm = (y + (m == 12), 1 if m == 12 else m + 1)
            challans.append(dict(sr=f"{60000 + n}", y=y, m=m, code=code, tax=amt, date=D(ny, nm, 5)))
        if plant:
            late = R.choice([c for c in challans if c["m"] in (5, 8)])
            late["date"] = late["date"] + dt.timedelta(days=12)
            self.planted_l4.append(("LATE-DEPOSIT", f"{late['m']}"))
            short = R.choice([c for c in challans if c is not late and c["m"] in (4, 6, 7, 9) and c["tax"] > 100])
            short["tax"] -= 100
            self.planted_l4.append(("SHORT-DEPOSIT", short["sr"]))
        ch_by = {(c["y"], c["m"], c["code"]): c for c in challans}
        for r in rows:
            c = ch_by.get((r["date"].year, r["date"].month, r.get("ch_code", r["code"])))
            r["challan"] = c["sr"] if c else ""
            r["cdate"] = c["date"] if c else None
        self.console_rows, self.challans, self.filed = rows, challans, filed

    # ---------------------------------------------------------------- write files
    def write(self, folder, messy=False):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.console()
        org = dict(org_id=f"stress{self.seed}", name=f"Stress TDS {self.seed} (synthetic)", tan="BLRS12345A",
                   deductor_type="Company", turnover_above_10cr=self.turnover, period_start=str(self.start),
                   period_end=str(self.end), ledger_master="ledger_master.csv", settings={"interest_cutoff": str(self.end)})
        (folder / "org.json").write_text(json.dumps(org, indent=1))
        with open(folder / "ledger_master.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Expense Head", "TDS Nature"])
            for n, h in NATURE_HEAD.items():
                w.writerow([h, n])
        with open(folder / "vendor_master.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["Vendor Code", "Vendor Name", "PAN", "Entity Type", "Nature of Supply", "TDS Nature",
                        "Lower Deduction Certificate No", "Certificate Rate %", "Certificate Limit", "Certificate Valid From",
                        "Certificate Valid To", "Transporter Declaration", "Remarks"])
            for v in self.vendors:
                l = v["ldc"] or {}
                w.writerow([v["code"], v["name"], v["pan"], v["entity"], NATURE_HEAD[v["nature"]], "",
                            l.get("cert", ""), l.get("rate", ""), l.get("limit", ""),
                            l["valid_from"].strftime("%d-%m-%Y") if l else "", l["valid_to"].strftime("%d-%m-%Y") if l else "",
                            "Yes" if v["transporter"] else "", ""])
        books = []
        for b in self.bills:
            v = self.V[b["v"]]
            books.append([b["doc"], b["date"], b["inv"], b["inv_date"], v["code"], v["name"], v["pan"], NATURE_HEAD[v["nature"]],
                          f"{v['nature']} services", b["amt"], 18 if b["gst"] else 0, b["gst"], b["amt"] + b["gst"],
                          b["bk_sec"] or None, b["bk_code"] or None, b["bk_rate"] or None, b["bk_base"] or None, b["bk_tds"],
                          b["amt"] + b["gst"] - b["bk_tds"]])
        cols = ["Doc No", "Posting Date", "Invoice No", "Invoice Date", "Vendor Code", "Vendor Name", "PAN", "Expense Head",
                "Nature of Expense", "Taxable Value", "GST %", "GST Amount", "Invoice Total", "TDS Section (Books)",
                "Payment Code (Books)", "TDS Rate % (Books)", "TDS Base (Books)", "TDS Amount (Books)", "Net Payable"]
        df = pd.DataFrame(books, columns=cols)
        if messy:
            df = df[cols[::-1]]                                           # reversed column order
            df.columns = [c.upper() for c in df.columns]                  # shouted headers
            df["Posting Date".upper()] = [d.strftime("%d/%m/%Y") for d in df["POSTING DATE"]]   # dates as text
            df["TAXABLE VALUE"] = [f"{x:,.2f}" for x in df["TAXABLE VALUE"]]                    # numbers as text with commas
            df.insert(0, "Branch", "Bengaluru")                                                   # extra column
            tot = {c: "" for c in df.columns}
            tot["DOC NO"] = "Grand Total"
            df = pd.concat([df.iloc[: len(df) // 2], pd.DataFrame([{c: None for c in df.columns}]), df.iloc[len(df) // 2:],
                            pd.DataFrame([tot])])                         # blank row and a total row
        with pd.ExcelWriter(folder / "books.xlsx") as xw:
            if messy:
                pd.DataFrame([["Stress TDS Pvt Ltd"], ["Purchase register 01-04-2026 to 30-11-2026"], [None]]).to_excel(
                    xw, sheet_name="Purchase Register", index=False, header=False)
                df.to_excel(xw, sheet_name="Purchase Register", index=False, startrow=3)
            else:
                df.to_excel(xw, sheet_name="Purchase Register", index=False)
        qlab = {"Q1": "Q1 (Apr-Jun 2026)", "Q2": "Q2 (Jul-Sep 2026)", "Q3": "Q3 (Oct-Dec 2026)"}
        status = [[qlab["Q1"], "Filed - regular", "ACK1", D(2026, 7, 30), D(2026, 7, 31)],
                  [qlab["Q2"], "Filed - regular", "ACK2", D(2026, 10, 28), D(2026, 10, 31)],
                  [qlab["Q3"], "Not yet filed", None, None, D(2027, 1, 31)]]
        ded = [[r["quarter"], i + 1, r["challan"], "6390009", r["cdate"], r["pan"], r["name"], r["code"], r["section"], r["date"],
                r["amount"], r["rate"], r["tds"], r["tds"], r["date"], r["reason"] or None, None]
               for i, r in enumerate(self.console_rows)]
        consumed = {}
        for r in self.console_rows:
            consumed[r["challan"]] = consumed.get(r["challan"], 0) + r["tds"]
        ch = [[c["sr"], "6390009", c["date"], c["code"], next(v[0] for k, v in SEC.items() if v[1] == c["code"]),
               f"{D(c['y'], c['m'], 1):%b-%Y}", c["tax"], 0, 0, c["tax"], min(consumed.get(c["sr"], 0), c["tax"]),
               c["tax"] - min(consumed.get(c["sr"], 0), c["tax"])] for c in self.challans]
        with pd.ExcelWriter(folder / "tds_console.xlsx") as xw:
            pd.DataFrame(status, columns=["Quarter", "Status", "Token / Acknowledgement No", "Date Filed", "Due Date"]).to_excel(
                xw, sheet_name="Statement Status", index=False)
            pd.DataFrame(ded, columns=["Quarter", "Deductee Sr No", "Challan Serial No", "BSR Code", "Challan Deposit Date",
                                       "Deductee PAN", "Deductee Name", "Payment Code", "Section", "Date of Payment / Credit",
                                       "Amount Paid / Credited", "TDS Rate %", "TDS Deducted", "TDS Deposited", "Date of Deduction",
                                       "Reason for Lower / Non-deduction", "Certificate No"]).to_excel(
                xw, sheet_name="Deductee Details", index=False)
            pd.DataFrame(ch, columns=["Challan Serial No", "BSR Code", "Date of Deposit", "Payment Code", "Section", "Tax Period",
                                      "Tax", "Interest", "Fee", "Total Deposited", "Amount Consumed in Filed Statements",
                                      "Balance Available"]).to_excel(xw, sheet_name="Challan Details", index=False)
        return folder

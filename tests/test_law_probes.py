"""Points of law checked with small hand-worked registers (stress review, Dec 2026)."""
import csv
import datetime as dt
import json

import pandas as pd
import pytest

from tdsiq.config import Organisation
from tdsiq.pipeline import run

D = dt.date
COLS = ["Doc No", "Posting Date", "Invoice No", "Invoice Date", "Vendor Code", "Vendor Name", "PAN", "Expense Head",
        "Nature of Expense", "Taxable Value", "GST %", "GST Amount", "Invoice Total", "TDS Section (Books)",
        "Payment Code (Books)", "TDS Rate % (Books)", "TDS Base (Books)", "TDS Amount (Books)", "Net Payable"]
VCOLS = ["Vendor Code", "Vendor Name", "PAN", "Entity Type", "Lower Deduction Certificate No", "Certificate Rate %",
         "Certificate Limit", "Certificate Valid From", "Certificate Valid To", "Transporter Declaration"]
HEADS = {"contract": "Housekeeping Contract", "rent_building": "Office Rent", "transport": "Freight Inward",
         "professional": "Legal & Professional", "goods": "Raw Material Purchase"}


def law(tmp_path, bills, vendors, start, end, vendor_header="Vendor Name"):
    (tmp_path / "org.json").write_text(json.dumps(dict(org_id="p", name="p", period_start=str(start), period_end=str(end),
                                                       settings={"interest_cutoff": str(end)})))
    with open(tmp_path / "ledger.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["Expense Head", "TDS Nature"]); [w.writerow([h, n]) for n, h in HEADS.items()]
    with open(tmp_path / "vendors.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(VCOLS); [w.writerow([v.get(c, "") for c in VCOLS]) for v in vendors]
    rows = [[b.get("doc", f"PV-{i:03d}"), b["date"], b.get("inv", f"INV-{i:03d}"), b["date"], b["code"], b["name"], b["pan"],
             HEADS[b["nature"]], b["nature"], b["amt"], 18, b["amt"] * .18, b["amt"] * 1.18, None, None, None, None, 0, b["amt"] * 1.18]
            for i, b in enumerate(bills, start=1)]
    cols = [vendor_header if c == "Vendor Name" else c for c in COLS]
    pd.DataFrame(rows, columns=cols).to_excel(tmp_path / "books.xlsx", index=False, sheet_name="Purchase Register")
    r = run(tmp_path / "books.xlsx", None, tmp_path / "vendors.csv", tmp_path / "ledger.csv", Organisation.load(tmp_path))
    return {d: int(t) for d, t in zip(r.detail["Doc No"], r.detail["TDS as per Law"])}


def test_rent_threshold_is_per_month_not_per_bill(tmp_path):
    v = [{"Vendor Code": "L1", "Vendor Name": "Landlord", "PAN": "ABCPL1234K", "Entity Type": "Individual"}]
    b = [dict(code="L1", name="Landlord", pan="ABCPL1234K", nature="rent_building", date=D(2026, 5, 2), amt=40000),
         dict(code="L1", name="Landlord", pan="ABCPL1234K", nature="rent_building", date=D(2026, 5, 3), amt=30000),
         dict(code="L1", name="Landlord", pan="ABCPL1234K", nature="rent_building", date=D(2026, 6, 2), amt=40000)]
    assert law(tmp_path, b, v, D(2026, 4, 1), D(2026, 6, 30)) == {"PV-001": 0, "PV-002": 7000, "PV-003": 0}


def test_thresholds_aggregate_per_pan_across_vendor_codes(tmp_path):
    v = [{"Vendor Code": "C1", "Vendor Name": "Clean Co N", "PAN": "ABCFC1234K", "Entity Type": "Firm"},
         {"Vendor Code": "C2", "Vendor Name": "Clean Co S", "PAN": "ABCFC1234K", "Entity Type": "Firm"}]
    b = [dict(code=c, name=n, pan="ABCFC1234K", nature="contract", date=D(2026, m, 10), amt=a)
         for c, n, m, a in [("C1", "Clean Co N", 4, 28000), ("C2", "Clean Co S", 5, 29000), ("C1", "Clean Co N", 6, 27000),
                            ("C2", "Clean Co S", 7, 26000)]]
    assert law(tmp_path, b, v, D(2026, 4, 1), D(2026, 7, 31))["PV-004"] == 2200


def test_yearly_totals_restart_on_1_april(tmp_path):
    v = [{"Vendor Code": "P1", "Vendor Name": "Legal LLP", "PAN": "ABCFP1234K", "Entity Type": "LLP"}]
    b = [dict(code="P1", name="Legal LLP", pan="ABCFP1234K", nature="professional", date=d, amt=30000)
         for d in (D(2027, 2, 10), D(2027, 4, 10))]
    assert law(tmp_path, b, v, D(2027, 1, 1), D(2027, 5, 31)) == {"PV-001": 0, "PV-002": 0}


def test_certificate_expiry_transporter_without_pan_and_194q_no_pan(tmp_path):
    v = [{"Vendor Code": "A1", "Vendor Name": "Advisor", "PAN": "ABCFA1234K", "Entity Type": "LLP",
          "Lower Deduction Certificate No": "LDC/1", "Certificate Rate %": 2, "Certificate Limit": 1000000,
          "Certificate Valid From": "01-04-2026", "Certificate Valid To": "30-06-2026"},
         {"Vendor Code": "T1", "Vendor Name": "Trucker", "PAN": "PANNOTAVBL", "Entity Type": "Individual", "Transporter Declaration": "Yes"},
         {"Vendor Code": "G1", "Vendor Name": "Goods Co", "PAN": "PANNOTAVBL", "Entity Type": "Company"}]
    b = [dict(code="A1", name="Advisor", pan="ABCFA1234K", nature="professional", date=D(2026, 5, 10), amt=60000),
         dict(code="A1", name="Advisor", pan="ABCFA1234K", nature="professional", date=D(2026, 7, 10), amt=60000),
         dict(code="T1", name="Trucker", pan="PANNOTAVBL", nature="transport", date=D(2026, 5, 11), amt=40000),
         dict(code="G1", name="Goods Co", pan="PANNOTAVBL", nature="goods", date=D(2026, 4, 12), amt=4000000),
         dict(code="G1", name="Goods Co", pan="PANNOTAVBL", nature="goods", date=D(2026, 5, 12), amt=2000000)]
    assert law(tmp_path, b, v, D(2026, 4, 1), D(2026, 7, 31)) == {"PV-001": 1200, "PV-002": 6000, "PV-003": 8000,
                                                                  "PV-004": 0, "PV-005": 50000}


def test_particulars_header_is_the_vendor_name(tmp_path):
    v = [{"Vendor Code": "C9", "Vendor Name": "Event Co", "PAN": "ABCCE1234K", "Entity Type": "Company"}]
    b = [dict(code="C9", name="Event Co", pan="ABCCE1234K", nature="contract", date=D(2026, 6, 1), amt=35000)]
    assert law(tmp_path, b, v, D(2026, 4, 1), D(2026, 6, 30), vendor_header="Particulars") == {"PV-001": 700}


def test_unreadable_register_gives_a_readable_error(tmp_path):
    (tmp_path / "org.json").write_text(json.dumps(dict(org_id="p", name="p")))
    pd.DataFrame({"x": [1]}).to_excel(tmp_path / "junk.xlsx", index=False)
    with pytest.raises(ValueError, match="header row"):
        run(tmp_path / "junk.xlsx", None, None, None, Organisation.load(tmp_path))

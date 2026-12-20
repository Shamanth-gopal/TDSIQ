"""TDSIQ input templates: the TDS console extract (filed statements and challans) and the vendor master.

The examples line up with the purchase register template's example, so the three filled templates
together reconcile cleanly (all three agree).

    python templates/build_tds_templates.py
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

VERSION = "1.0"
D = dt.date
HF, HB = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
REQ = PatternFill("solid", fgColor="38761D")
DATE_FMT, NUM_FMT = "dd-mm-yyyy", "#,##0.00;-#,##0.00"
CODES = ["1023", "1024", "1026", "1027", "1008", "1009", "1006", "1031", "1022"]

# ---------------------------------------------------------------- TDS console extract
# (header, required, format, what to enter)
STATUS_COLS = [
    ("Quarter", True, "list", "Q1 (Apr-Jun 2026), Q2 (Jul-Sep 2026), Q3 (Oct-Dec 2026) or Q4 (Jan-Mar 2027)."),
    ("Status", True, "list", "'Filed - regular', 'Filed - correction' or 'Not yet filed'. Only quarters starting with 'Filed' are reconciled."),
    ("Token / Acknowledgement No", False, "text", "Acknowledgement number of the statement."),
    ("Date Filed", False, "date", "Date the statement was filed."),
    ("Due Date", False, "date", "Due date of the statement."),
]
DEDUCTEE_COLS = [
    ("Quarter", True, "list", "Quarter of the statement the row was reported in, e.g. Q1."),
    ("Deductee Sr No", False, "number", "Serial number of the row in the statement."),
    ("Challan Serial No", False, "text", "Challan the row is tagged to."),
    ("BSR Code", False, "text", "BSR code of the bank branch."),
    ("Challan Deposit Date", False, "date", "Date of that challan."),
    ("Deductee PAN", True, "text", "PAN as reported. PANNOTAVBL if none."),
    ("Deductee Name", True, "text", "Name as reported."),
    ("Payment Code", True, "list", "Payment code (section code) as reported, e.g. 1024."),
    ("Section", False, "text", "Old section for reference, e.g. 194C."),
    ("Date of Payment / Credit", True, "date", "Date of payment or credit as reported."),
    ("Amount Paid / Credited", True, "number", "Amount on which TDS was deducted."),
    ("TDS Rate %", False, "number", "2 for 2%."),
    ("TDS Deducted", True, "number", "TDS deducted as reported. 0 for a nil-deduction row (reason T or A)."),
    ("TDS Deposited", True, "number", "TDS deposited as tagged to the challan."),
    ("Date of Deduction", False, "date", "Date TDS was deducted."),
    ("Reason for Lower / Non-deduction", False, "list", "A - lower deduction certificate; T - transporter; B - declaration; blank otherwise."),
    ("Certificate No", False, "text", "Lower deduction certificate number when reason is A."),
]
CHALLAN_COLS = [
    ("Challan Serial No", True, "text", "Challan serial number."),
    ("BSR Code", False, "text", "BSR code of the bank branch."),
    ("Date of Deposit", True, "date", "Date the challan was paid. Decides late deposit and interest."),
    ("Payment Code", True, "list", "Payment code the challan was paid under."),
    ("Section", False, "text", "Old section for reference."),
    ("Tax Period", True, "text", "Month the TDS relates to, as Mmm-YYYY, e.g. Apr-2026."),
    ("Tax", True, "number", "Tax portion of the challan."),
    ("Interest", False, "number", "Interest paid in the challan."),
    ("Fee", False, "number", "Late fee paid in the challan."),
    ("Total Deposited", False, "number", "Tax + interest + fee."),
    ("Amount Consumed in Filed Statements", False, "number", "Amount of the challan used in filed statements (from the console)."),
    ("Balance Available", False, "number", "Unused balance (from the console)."),
]
QUARTERS = ["Q1 (Apr-Jun 2026)", "Q2 (Jul-Sep 2026)", "Q3 (Oct-Dec 2026)", "Q4 (Jan-Mar 2027)"]
STATUS_EXAMPLE = [
    ["Q1 (Apr-Jun 2026)", "Filed - regular", "ACK26Q1EXAMPLE01", D(2026, 7, 28), D(2026, 7, 31)],
    ["Q2 (Jul-Sep 2026)", "Not yet filed", "", None, D(2026, 10, 31)],
]
DEDUCTEE_EXAMPLE = [
    ["Q1", 1, "00001", "0510308", D(2026, 5, 5), "AEXPS6678N", "K. Srinivasan (landlord)", "1009", "194I(b)", D(2026, 4, 1), 240000, 10, 24000, 24000, D(2026, 4, 1), "", ""],
    ["Q1", 2, "00002", "0510308", D(2026, 5, 5), "AAMCS6612T", "Shield Security Services Pvt Ltd", "1024", "194C", D(2026, 4, 2), 120000, 2, 2400, 2400, D(2026, 4, 2), "", ""],
    ["Q1", 3, "00003", "0510308", D(2026, 5, 5), "AAJFS8834Q", "Sharma & Associates, Chartered Accountants", "1027", "194J(b)", D(2026, 4, 5), 175000, 10, 17500, 17500, D(2026, 4, 5), "", ""],
]
CHALLAN_EXAMPLE = [
    ["00001", "0510308", D(2026, 5, 5), "1009", "194I(b)", "Apr-2026", 24000, 0, 0, 24000, 24000, 0],
    ["00002", "0510308", D(2026, 5, 5), "1024", "194C", "Apr-2026", 2400, 0, 0, 2400, 2400, 0],
    ["00003", "0510308", D(2026, 5, 5), "1027", "194J(b)", "Apr-2026", 17500, 0, 0, 17500, 17500, 0],
]

# ---------------------------------------------------------------- vendor master
VENDOR_COLS = [
    ("Vendor Code", True, "text", "Same code as the Vendor Code column of the purchase register."),
    ("Vendor Name", True, "text", "Name as in the books."),
    ("PAN", True, "text", "10-character PAN. PANNOTAVBL if the vendor has not given one (20% rate applies)."),
    ("Entity Type", True, "list", "Individual, HUF, Firm / LLP, Company, AOP / BOI, Trust, Government or Other. Used when the PAN is missing."),
    ("Nature of Supply", False, "text", "What the vendor supplies, in plain words."),
    ("TDS Nature", False, "list", "Optional override of how this vendor's bills are classified (see Instructions). Blank = decide from the ledger master or the bill narration."),
    ("Lower Deduction Certificate No", False, "text", "Certificate number (old s.197), if any."),
    ("Certificate Rate %", False, "number", "Rate on the certificate, e.g. 2."),
    ("Certificate Limit", False, "number", "Amount the certificate covers."),
    ("Certificate Valid From", False, "date", "Start of validity."),
    ("Certificate Valid To", False, "date", "End of validity."),
    ("Transporter Declaration", False, "list", "Y if the vendor is a transporter who has declared owning not more than 10 goods carriages (no TDS under 194C with a PAN)."),
    ("Remarks", False, "text", "Anything else. Free-text certificate or declaration notes here are also read."),
]
ENTITY = ["Individual", "HUF", "Firm / LLP", "Company", "AOP / BOI", "Trust", "Government", "Other"]
NATURES = ["contract", "transport", "professional", "technical", "rent_building", "rent_machinery", "commission", "goods", "interest"]
VENDOR_EXAMPLE = [
    ["V002", "Ravi Roadlines (Prop. Ravi Kumar)", "BQRPK7712D", "Individual", "Inward freight", "transport", "", None, None, None, None, "Y", ""],
    ["V006", "Sharma & Associates, Chartered Accountants", "AAJFS8834Q", "Firm / LLP", "Tax advisory and audit", "", "", None, None, None, None, "N", ""],
    ["V009", "InfraConsult Advisors Pvt Ltd", "AAGCI4478B", "Company", "Supply-chain consulting", "professional", "LDC/BLR/2026-27/004512", 2, 1600000, D(2026, 4, 1), D(2027, 3, 31), "N", ""],
    ["V011", "K. Srinivasan (landlord)", "AEXPS6678N", "Individual", "Office rent - Indiranagar", "rent_building", "", None, None, None, None, "N", ""],
    ["V014", "Vardhman Fabrics Ltd", "AAACV2219P", "Company", "Fabric (goods)", "goods", "", None, None, None, None, "N", ""],
    ["V016", "Lakshmi Electricals", "PANNOTAVBL", "Individual", "Electrical repairs", "contract", "", None, None, None, None, "N", "PAN not furnished"],
    ["V018", "Shield Security Services Pvt Ltd", "AAMCS6612T", "Company", "Security guards", "", "", None, None, None, None, "N", ""],
]
LISTS = {"Quarter": None, "Status": ["Filed - regular", "Filed - correction", "Not yet filed"], "Payment Code": CODES,
         "Reason for Lower / Non-deduction": ["A", "T", "B"], "Entity Type": ENTITY, "TDS Nature": NATURES,
         "Transporter Declaration": ["Y", "N"]}


def _sheet(wb, title, cols, rows, quarter_list=None):
    ws = wb.create_sheet(title)
    ws.append([c[0] for c in cols])
    for i, c in enumerate(ws[1]):
        c.font, c.fill = HF, (REQ if cols[i][1] else HB)
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(r)
    for i, (h, _, fmt, _) in enumerate(cols, 1):
        L = get_column_letter(i)
        ws.column_dimensions[L].width = max(12, min(34, len(h) + 4))
        for c in ws[L][1:max(ws.max_row, 1000)]:
            c.number_format = DATE_FMT if fmt == "date" else (NUM_FMT if fmt == "number" else c.number_format)
        opts = LISTS.get(h, "none")
        if h == "Quarter":
            opts = quarter_list
        if fmt == "list" and opts:
            dv = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True, showErrorMessage=False)
            dv.add(f"{L}2:{L}5000")
            ws.add_data_validation(dv)
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 34
    return ws


def _instructions(wb, title, intro, groups):
    ins = wb.create_sheet("Instructions", 0)
    ins.append([title])
    ins["A1"].font = Font(bold=True, size=13)
    for line in intro + [""]:
        ins.append([line])
    for name, cols in groups:
        ins.append([name])
        ins[ins.max_row][0].font = Font(bold=True)
        ins.append(["Column", "Required", "Format", "What to enter"])
        for c in ins[ins.max_row]:
            c.font, c.fill = HF, HB
        for h, req, fmt, what in cols:
            ins.append([h, "Yes" if req else "", fmt, what])
        ins.append([""])
    for L, w in zip("ABCD", (34, 10, 9, 110)):
        ins.column_dimensions[L].width = w


def build_console(path, filled=False) -> Path:
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Statement Status", STATUS_COLS, STATUS_EXAMPLE if filled else [], QUARTERS)
    _sheet(wb, "Deductee Details", DEDUCTEE_COLS, DEDUCTEE_EXAMPLE if filled else [], ["Q1", "Q2", "Q3", "Q4"])
    _sheet(wb, "Challan Details", CHALLAN_COLS, CHALLAN_EXAMPLE if filled else [])
    _sheet(wb, "Example - Statement Status", STATUS_COLS, STATUS_EXAMPLE, QUARTERS)
    _sheet(wb, "Example - Deductee Details", DEDUCTEE_COLS, DEDUCTEE_EXAMPLE, ["Q1", "Q2", "Q3", "Q4"])
    _sheet(wb, "Example - Challan Details", CHALLAN_COLS, CHALLAN_EXAMPLE)
    _instructions(wb, f"TDS console template v{VERSION} - filed statements and challans for TDSIQ", [
        "Copy what the TDS console (TRACES / income-tax portal) shows into the three green-and-navy sheets, keeping each header row as it is.",
        "Statement Status: one row per quarter. Only quarters whose status starts with 'Filed' are reconciled against the books.",
        "Deductee Details: one row per deductee entry in the filed non-salary statements (the old Form 26Q), across all filed quarters.",
        "Challan Details: one row per challan for the period, including challans for quarters not filed yet.",
        "Green headers are required; navy headers are optional. Columns can be in any order; extra columns are ignored.",
        "The 'Example' sheets show a filled Q1 that matches the purchase register template's example. They are never read as data.",
    ], [("Statement Status", STATUS_COLS), ("Deductee Details", DEDUCTEE_COLS), ("Challan Details", CHALLAN_COLS)])
    wb.active = 1
    path = Path(path)
    wb.save(path)
    return path


def build_vendor_master(path, filled=False) -> Path:
    wb = Workbook()
    wb.remove(wb.active)
    _sheet(wb, "Vendor Master", VENDOR_COLS, VENDOR_EXAMPLE if filled else [])
    _sheet(wb, "Example", VENDOR_COLS, VENDOR_EXAMPLE)
    _instructions(wb, f"Vendor master template v{VERSION} - for TDSIQ", [
        "One row per vendor. The Vendor Code links each bill in the purchase register to its PAN, entity type and certificates.",
        "PAN decides the 194C rate (4th character P or H = individual / HUF, 1%; others 2%) and the 20% no-PAN rate.",
        "A lower deduction certificate is applied only within its validity and up to its limit; the bill that crosses the limit is split.",
        "TDS Nature (optional) fixes how a vendor's bills are classified. Order of precedence: ledger master, then this column, then keywords "
        "in the bill narration. Values: " + ", ".join(NATURES) + ".",
        "Green headers are required; navy headers are optional.",
    ], [("Vendor Master", VENDOR_COLS)])
    wb.active = 1
    path = Path(path)
    wb.save(path)
    return path


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    print("Written", build_console(here / "tds_console_template.xlsx"))
    print("Written", build_vendor_master(here / "vendor_master_template.xlsx"))

"""Common purchase register template for GSTIQ and TDSIQ.

One layout carries the GST fields GSTIQ needs and the TDS fields TDSIQ needs, so the same export
from the books can be reconciled by either tool. This file is identical in both repositories.

    python templates/build_template.py            # writes templates/purchase_register_template.xlsx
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

# (header, used by, required for, format, what to enter)
COLUMNS = [
    ("Voucher Date", "Both", "Both", "date", "Posting date in the books. Decides the GST return month and the TDS date of credit."),
    ("Voucher Type", "Both", "-", "list", "Purchase, Debit Note (supplier credit note, entered with negative values) or Journal."),
    ("Voucher No", "Both", "Both", "text", "Unique voucher number. Repeat it on each line of a multi-rate invoice."),
    ("Party Name", "Both", "Both", "text", "Supplier name as in the vendor master."),
    ("Vendor Code", "TDSIQ", "-", "text", "Vendor master code. Links the bill to PAN, certificates and declarations."),
    ("Party GSTIN", "GSTIQ", "GSTIQ", "text", "15-character GSTIN. Leave blank for unregistered suppliers and imports."),
    ("Party PAN", "TDSIQ", "TDSIQ", "text", "10-character PAN. Write PANNOTAVBL if the vendor has not given one."),
    ("Supplier Invoice No", "Both", "Both", "text", "Invoice or credit note number exactly as on the supplier's document."),
    ("Supplier Invoice Date", "Both", "-", "date", "Date on the supplier's document."),
    ("Place of Supply", "GSTIQ", "-", "text", "State name, e.g. Karnataka."),
    ("Purchase Ledger", "Both", "-", "text", "Expense or purchase ledger. Used by both ledger masters to decide ITC policy and TDS nature."),
    ("HSN/SAC", "GSTIQ", "-", "text", "HSN or SAC code."),
    ("Narration", "Both", "-", "text", "What was bought, in plain words (e.g. 'Security guard services contract'). TDSIQ reads it when there is no ledger master."),
    ("Taxable Value", "Both", "Both", "number", "Value before GST. Negative on a supplier credit note."),
    ("GST Rate %", "GSTIQ", "-", "number", "18 for 18%. One line per rate for a multi-rate invoice."),
    ("IGST", "GSTIQ", "GSTIQ", "number", "Integrated tax. Fill IGST, or CGST and SGST."),
    ("CGST", "GSTIQ", "GSTIQ", "number", "Central tax."),
    ("SGST", "GSTIQ", "GSTIQ", "number", "State or UT tax."),
    ("Cess", "GSTIQ", "-", "number", "Compensation cess, if any."),
    ("Gross Total", "Both", "-", "number", "Taxable value plus GST charged by the supplier."),
    ("Reverse Charge", "GSTIQ", "-", "list", "Y or N."),
    ("ITC Eligibility", "GSTIQ", "-", "list", "Inputs, Input Services, Capital Goods or Ineligible."),
    ("TDS Section", "TDSIQ", "-", "list", "Section the books deducted under, e.g. 194C. Blank if no TDS."),
    ("TDS Payment Code", "TDSIQ", "-", "list", "Payment code used in the books, e.g. 1024."),
    ("TDS Rate %", "TDSIQ", "-", "number", "2 for 2%."),
    ("TDS Base", "TDSIQ", "-", "number", "Amount the books deducted TDS on."),
    ("TDS Amount", "TDSIQ", "TDSIQ*", "number", "TDS deducted in the books. *Needed for the law-vs-books layer; 0 or blank if none."),
    ("Net Payable", "TDSIQ", "-", "number", "Gross total less TDS."),
]
HEADERS = [c[0] for c in COLUMNS]

LISTS = {
    "Voucher Type": ["Purchase", "Debit Note", "Journal"],
    "Reverse Charge": ["Y", "N"],
    "ITC Eligibility": ["Inputs", "Input Services", "Capital Goods", "Ineligible"],
    "TDS Section": ["194C", "194J(a)", "194J(b)", "194I(a)", "194I(b)", "194H", "194Q", "194A"],
    "TDS Payment Code": ["1023", "1024", "1026", "1027", "1008", "1009", "1006", "1031", "1022"],
}

# A small worked example: contract, professional fees, rent, a two-rate goods invoice from another
# state, and a supplier credit note.
EXAMPLE = [
    [D(2026, 4, 2), "Purchase", "PUR/26-27/0001", "Shield Security Services Pvt Ltd", "V018", "29AAMCS6612T1ZB", "AAMCS6612T",
     "SS/26-27/001", D(2026, 4, 1), "Karnataka", "Security Charges", "998525", "Security guard services contract",
     120000, 18, 0, 10800, 10800, 0, 141600, "N", "Input Services", "194C", "1024", 2, 120000, 2400, 139200],
    [D(2026, 4, 5), "Purchase", "PUR/26-27/0002", "Sharma & Associates, Chartered Accountants", "V006", "29AAJFS8834Q1Z2", "AAJFS8834Q",
     "SA/26-27/014", D(2026, 4, 4), "Karnataka", "Professional Fees", "998221", "Tax advisory and audit fees",
     175000, 18, 0, 15750, 15750, 0, 206500, "N", "Input Services", "194J(b)", "1027", 10, 175000, 17500, 189000],
    [D(2026, 4, 1), "Purchase", "PUR/26-27/0003", "K. Srinivasan (landlord)", "V011", "29AEXPS6678N1ZV", "AEXPS6678N",
     "KS/RENT/04", D(2026, 4, 1), "Karnataka", "Rent - Office", "997212", "Office rent - Indiranagar, April",
     240000, 18, 0, 21600, 21600, 0, 283200, "N", "Input Services", "194I(b)", "1009", 10, 240000, 24000, 259200],
    [D(2026, 4, 10), "Purchase", "PUR/26-27/0004", "Vardhman Fabrics Ltd", "V014", "27AAACV2219P1Z1", "AAACV2219P",
     "VF/26-27/0451", D(2026, 4, 9), "Maharashtra", "Purchases - Raw Material", "5208", "Fabric purchase (goods)",
     500000, 5, 25000, 0, 0, 0, 525000, "N", "Inputs", "", "", 0, 0, 0, 525000],
    [D(2026, 4, 10), "Purchase", "PUR/26-27/0004", "Vardhman Fabrics Ltd", "V014", "27AAACV2219P1Z1", "AAACV2219P",
     "VF/26-27/0451", D(2026, 4, 9), "Maharashtra", "Purchases - Raw Material", "5407", "Fabric purchase (goods) - synthetic blend",
     100000, 12, 12000, 0, 0, 0, 112000, "N", "Inputs", "", "", 0, 0, 0, 112000],
    [D(2026, 4, 20), "Debit Note", "DN/26-27/0001", "Shield Security Services Pvt Ltd", "V018", "29AAMCS6612T1ZB", "AAMCS6612T",
     "SS/CN/26-27/001", D(2026, 4, 18), "Karnataka", "Security Charges", "998525", "Credit note - short deployment of guards",
     -12000, 18, 0, -1080, -1080, 0, -14160, "N", "Input Services", "", "", 0, 0, 0, -14160],
]

HF, HB = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
GST_FILL, TDS_FILL = PatternFill("solid", fgColor="DDEBF7"), PatternFill("solid", fgColor="E2EFDA")
DATE_FMT, NUM_FMT = "dd-mm-yyyy", "#,##0.00;-#,##0.00"


def _register(ws, rows):
    ws.append(HEADERS)
    for c in ws[1]:
        c.font, c.fill = HF, HB
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(r)
    for i, (h, _, _, fmt, _) in enumerate(COLUMNS, 1):
        L = get_column_letter(i)
        ws.column_dimensions[L].width = max(12, min(34, len(h) + 4))
        for c in ws[L][1:max(ws.max_row, 2000)]:
            if fmt == "date":
                c.number_format = DATE_FMT
            elif fmt == "number":
                c.number_format = NUM_FMT
    ws.column_dimensions["D"].width = 36
    ws.column_dimensions["M"].width = 40
    ws.freeze_panes = "E2"
    ws.row_dimensions[1].height = 34
    for name, opts in LISTS.items():
        L = get_column_letter(HEADERS.index(name) + 1)
        dv = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True, showErrorMessage=False)
        dv.add(f"{L}2:{L}5000")
        ws.add_data_validation(dv)


def build(path: str | Path, filled: bool = False) -> Path:
    """Write the template. filled=True puts the worked example in the Purchase Register sheet (used by tests)."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Purchase Register"
    _register(ws, EXAMPLE if filled else [])
    ex = wb.create_sheet("Example")
    _register(ex, EXAMPLE)
    ins = wb.create_sheet("Instructions")
    ins.append([f"Purchase register template v{VERSION} - common to GSTIQ and TDSIQ"])
    ins["A1"].font = Font(bold=True, size=13)
    for line in [
        "Paste one row per purchase invoice line into the 'Purchase Register' sheet, keeping the header row exactly as it is.",
        "A multi-rate invoice takes one row per GST rate, with the same Voucher No. TDS Base and TDS Amount are added up per voucher, so split them across the lines or put them on the first line only.",
        "A supplier credit note is a Debit Note voucher with negative values. Totals and blank rows are skipped.",
        "Columns can be in any order, and extra columns are ignored: both tools find columns by their header names.",
        "Header colours: blue columns are read by GSTIQ only, green by TDSIQ only, navy by both. See the 'Example' sheet.",
        "",
    ]:
        ins.append([line])
    ins.append(["Column", "Used by", "Required for", "Format", "What to enter"])
    for c in ins[ins.max_row]:
        c.font, c.fill = HF, HB
    for col in COLUMNS:
        ins.append(list(col))
        fill = GST_FILL if col[1] == "GSTIQ" else (TDS_FILL if col[1] == "TDSIQ" else None)
        if fill:
            for c in ins[ins.max_row][:2]:
                c.fill = fill
    for L, w in zip("ABCDE", (24, 10, 13, 9, 110)):
        ins.column_dimensions[L].width = w
    for sheet in (ws, ex):
        for i, (h, used, _, _, _) in enumerate(COLUMNS, 1):
            if used in ("GSTIQ", "TDSIQ"):
                sheet.cell(1, i).fill = PatternFill("solid", fgColor="2F5597" if used == "GSTIQ" else "38761D")
    wb.move_sheet("Instructions", offset=-2)
    wb.active = 1
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


if __name__ == "__main__":
    out = build(Path(__file__).resolve().parent / "purchase_register_template.xlsx")
    print(f"Written {out}")

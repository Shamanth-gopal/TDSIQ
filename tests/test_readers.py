from pathlib import Path

from conftest import NIMBUS

from tdsiq.readers import read_books, read_console, read_vendor_master
from tdsiq.readers.masters import parse_declarations


def test_books_reader_skips_total_row_and_reads_tds_columns():
    b, rep = read_books(NIMBUS / "books.xlsx")
    assert len(b) == 111 and rep.skipped == [(113, "total row")]
    assert b["bk_tds"].sum() == 431123


def test_uncalculated_formulas_are_recomputed(tmp_path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["Doc No", "Posting Date", "Vendor Name", "Taxable Value", "GST Amount", "Invoice Total", "TDS Rate % (Books)",
               "TDS Base (Books)", "TDS Amount (Books)"])
    ws.append(["D1", "2026-04-02", "X", 31025, "=ROUND(D2*18/100,0)", "=D2+E2", 2, 31025, "=ROUND(H2*G2/100,0)"])
    p = tmp_path / "f.xlsx"
    wb.save(p)
    b, rep = read_books(p)
    assert b.loc[0, "gst"] == 5585 and b.loc[0, "total"] == 36610 and b.loc[0, "bk_tds"] == 621
    assert any("recomputed" in n for n in rep.notes)


def test_certificate_and_transporter_parsed_from_free_text():
    d = parse_declarations("Lower deduction certificate LDC/BLR/2026-27/004512 (old s.197): 2% on payments up to Rs 16,00,000; "
                           "valid 01-Apr-2026 to 31-Mar-2027")
    assert d["ldc"]["rate"] == 2.0 and d["ldc"]["limit"] == 1600000 and d["ldc"]["cert"] == "LDC/BLR/2026-27/004512"
    assert parse_declarations("Transporter declaration on file: owns not more than 10 goods carriages")["transporter"]


def test_console_reader_finds_filed_quarters():
    c, rep = read_console(NIMBUS / "tds_console.xlsx")
    assert c["filed_quarters"] == ["Q1", "Q2"] and len(c["deductees"]) == 66 and len(c["challans"]) == 59


def test_vendor_master_flags_missing_pan():
    v, _ = read_vendor_master(NIMBUS / "vendor_master.csv")
    assert v.set_index("vendor_code").loc["V016", "pan_valid"] is False or not v.set_index("vendor_code").loc["V016", "pan_valid"]

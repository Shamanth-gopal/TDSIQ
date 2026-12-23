# Changelog

## 0.1.3 — stress review fixes (rules 2026.12-r2)
- **Rent threshold per month:** the ₹50,000 limit for 194I is now tested on the payee's total rent for the month, not bill by bill. Rent of ₹40,000 plus ₹30,000 from one landlord in a month now gives ₹7,000 TDS instead of nil.
- **Thresholds per PAN:** yearly and monthly totals, duplicate checks and certificate limits are tracked per payee PAN, so one contractor booked under two vendor codes is one deductee.
- **Financial year reset:** yearly totals restart on 1 April when a register spans two financial years (previously February bills counted towards the next year).
- A `Particulars` column (Tally's default) is read as the vendor name, and an unreadable register now gives a clear message instead of an internal error.
- New random stress datasets (`tests/stress_generator.py`) with an independent law calculator: five deductors of about 140 bills each, a messy-format register and a 1,100-bill volume run. TDSIQ must reproduce the law column exactly and report exactly the planted law-vs-books, return and challan errors. Plus hand-worked law probes. 12 new tests (56 in all).

## 0.1.2 — TDS console and vendor master templates
- New `templates/tds_console_template.xlsx` (statement status, deductee details, challan details) and `templates/vendor_master_template.xlsx`, each with Instructions, dropdowns and a worked example. The three template examples reconcile to "All three agree" together. Guide in `docs/tds-templates.md`; all three templates download from the app's sidebar.
- Vendor master: lower deduction certificate (number, rate, limit, validity) and transporter declaration now read from their own columns as well as from free text. New optional **TDS Nature** column fixes how a vendor's bills are classified (after the ledger master, before keywords).
- An empty or partly filled console file no longer breaks a run.
- 5 new tests (44 in all).

## 0.1.1 — common purchase register template
- New `templates/purchase_register_template.xlsx`, shared with GSTIQ: one layout carrying the GST and TDS fields, with Instructions and a worked Example. Downloadable from the app's sidebar; guide in `docs/purchase-register-template.md`.
- The register reader takes the template's column names (Purchase Ledger, Gross Total, TDS Payment Code, IGST/CGST/SGST), combines multi-line vouchers into one bill, and skips supplier credit notes with a note.
- 3 new tests (39 in all).

## 0.1.0 — first release (rules 2026.12-r1)

Three-way TDS reconciliation engine, Streamlit demo, command line, two synthetic organisations with answer keys and 36 tests.

- Layer 1 recomputes TDS as per law from the purchase register and vendor master: section from the nature of the expense, entity rates from the PAN, thresholds with catch-up, 194Q on the excess, lower deduction certificates split at their limit, no-PAN rate, transporter exemption, duplicates, GST excluded from the base.
- Layer 2 classifies every law-vs-books difference by root cause, with amounts and a fix that fits.
- Layer 3 matches filed statement rows to the books without invoice numbers, and reports each problem once, including quarter errors across a quarter end.
- Layer 4 checks challans: late and short deposits, unused balances linked to the missing row, code mismatches, and indicative interest.
- Seven-tab workbook with a formula-driven Summary and tie-out checks.
- Scores 457/457 on both answer keys.

Built from three review rounds of an LLM agent on the Nimbus dataset; each weakness found is a regression test (see `docs/test-data.md`).

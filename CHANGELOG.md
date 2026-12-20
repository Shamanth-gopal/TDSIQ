# Changelog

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

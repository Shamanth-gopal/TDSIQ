# TDS console and vendor master templates (v1.0)

Together with the [purchase register template](purchase-register-template.md), these give TDSIQ all its inputs in a fixed layout. Download them from the **Input templates** panel in the demo's sidebar, or from the [`templates/`](../templates) folder. Each has an Instructions sheet, empty sheets to fill in (green headers are required, navy optional, with dropdowns where the values are fixed) and worked examples.

The three examples line up: filled in together they reconcile with **All three agree** on every bill, which a test checks.

## TDS console template — `tds_console_template.xlsx`

Copy what the TDS console shows for the filed non-salary statements (the old Form 26Q) and the challans. The 'Example' sheets are never read as data.

### Statement Status

| Column | Required | Format | What to enter |
|---|---|---|---|
| Quarter | Yes | list | Q1 (Apr-Jun 2026), Q2 (Jul-Sep 2026), Q3 (Oct-Dec 2026) or Q4 (Jan-Mar 2027). |
| Status | Yes | list | 'Filed - regular', 'Filed - correction' or 'Not yet filed'. Only quarters starting with 'Filed' are reconciled. |
| Token / Acknowledgement No |  | text | Acknowledgement number of the statement. |
| Date Filed |  | date | Date the statement was filed. |
| Due Date |  | date | Due date of the statement. |

### Deductee Details

| Column | Required | Format | What to enter |
|---|---|---|---|
| Quarter | Yes | list | Quarter of the statement the row was reported in, e.g. Q1. |
| Deductee Sr No |  | number | Serial number of the row in the statement. |
| Challan Serial No |  | text | Challan the row is tagged to. |
| BSR Code |  | text | BSR code of the bank branch. |
| Challan Deposit Date |  | date | Date of that challan. |
| Deductee PAN | Yes | text | PAN as reported. PANNOTAVBL if none. |
| Deductee Name | Yes | text | Name as reported. |
| Payment Code | Yes | list | Payment code (section code) as reported, e.g. 1024. |
| Section |  | text | Old section for reference, e.g. 194C. |
| Date of Payment / Credit | Yes | date | Date of payment or credit as reported. |
| Amount Paid / Credited | Yes | number | Amount on which TDS was deducted. |
| TDS Rate % |  | number | 2 for 2%. |
| TDS Deducted | Yes | number | TDS deducted as reported. 0 for a nil-deduction row (reason T or A). |
| TDS Deposited | Yes | number | TDS deposited as tagged to the challan. |
| Date of Deduction |  | date | Date TDS was deducted. |
| Reason for Lower / Non-deduction |  | list | A - lower deduction certificate; T - transporter; B - declaration; blank otherwise. |
| Certificate No |  | text | Lower deduction certificate number when reason is A. |

### Challan Details

| Column | Required | Format | What to enter |
|---|---|---|---|
| Challan Serial No | Yes | text | Challan serial number. |
| BSR Code |  | text | BSR code of the bank branch. |
| Date of Deposit | Yes | date | Date the challan was paid. Decides late deposit and interest. |
| Payment Code | Yes | list | Payment code the challan was paid under. |
| Section |  | text | Old section for reference. |
| Tax Period | Yes | text | Month the TDS relates to, as Mmm-YYYY, e.g. Apr-2026. |
| Tax | Yes | number | Tax portion of the challan. |
| Interest |  | number | Interest paid in the challan. |
| Fee |  | number | Late fee paid in the challan. |
| Total Deposited |  | number | Tax + interest + fee. |
| Amount Consumed in Filed Statements |  | number | Amount of the challan used in filed statements (from the console). |
| Balance Available |  | number | Unused balance (from the console). |

## Vendor master template — `vendor_master_template.xlsx`

| Column | Required | Format | What to enter |
|---|---|---|---|
| Vendor Code | Yes | text | Same code as the Vendor Code column of the purchase register. |
| Vendor Name | Yes | text | Name as in the books. |
| PAN | Yes | text | 10-character PAN. PANNOTAVBL if the vendor has not given one (20% rate applies). |
| Entity Type | Yes | list | Individual, HUF, Firm / LLP, Company, AOP / BOI, Trust, Government or Other. Used when the PAN is missing. |
| Nature of Supply |  | text | What the vendor supplies, in plain words. |
| TDS Nature |  | list | Optional override of how this vendor's bills are classified (see Instructions). Blank = decide from the ledger master or the bill narration. |
| Lower Deduction Certificate No |  | text | Certificate number (old s.197), if any. |
| Certificate Rate % |  | number | Rate on the certificate, e.g. 2. |
| Certificate Limit |  | number | Amount the certificate covers. |
| Certificate Valid From |  | date | Start of validity. |
| Certificate Valid To |  | date | End of validity. |
| Transporter Declaration |  | list | Y if the vendor is a transporter who has declared owning not more than 10 goods carriages (no TDS under 194C with a PAN). |
| Remarks |  | text | Anything else. Free-text certificate or declaration notes here are also read. |

**TDS Nature** values: `contract`, `transport`, `professional`, `technical`, `rent_building`, `rent_machinery`, `commission`, `goods`, `interest`. Precedence when classifying a bill: ledger master, then the vendor's TDS Nature, then keywords in the bill's narration and expense head.

Older vendor masters with certificates and declarations written as free text in a Remarks or Declarations column are still read.

To change these templates, edit `templates/build_tds_templates.py` and run `python templates/build_tds_templates.py`.

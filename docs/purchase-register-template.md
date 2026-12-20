# Purchase register template (v1.0)

GSTIQ and TDSIQ share one purchase register layout, so a single export from the books can be reconciled by either tool. Download it from the sidebar of either demo app, or use [`templates/purchase_register_template.xlsx`](../templates/purchase_register_template.xlsx).

The workbook has three sheets:

- **Instructions:** this column list.
- **Purchase Register:** the empty sheet you fill in, with dropdowns for voucher type, reverse charge, ITC eligibility, TDS section and payment code.
- **Example:** a worked example (contract, professional fees, rent, a two-rate interstate goods invoice and a supplier credit note).

## Rules

- One row per invoice line. A multi-rate invoice takes one row per GST rate with the same Voucher No.
- A supplier credit note is a **Debit Note** voucher with negative values. GSTIQ reverses the ITC; TDSIQ skips it and says so (TDS on credit notes is on its roadmap).
- TDS Base and TDS Amount are added up per voucher: split them across the lines, or put them on the first line only.
- Columns can be in any order and extra columns are ignored: both tools find columns by their header names. Totals and blank rows are skipped and disclosed.

## Columns

| Column | Used by | Required for | Format | What to enter |
|---|---|---|---|---|
| Voucher Date | Both | Both | date | Posting date in the books. Decides the GST return month and the TDS date of credit. |
| Voucher Type | Both | - | list | Purchase, Debit Note (supplier credit note, entered with negative values) or Journal. |
| Voucher No | Both | Both | text | Unique voucher number. Repeat it on each line of a multi-rate invoice. |
| Party Name | Both | Both | text | Supplier name as in the vendor master. |
| Vendor Code | TDSIQ | - | text | Vendor master code. Links the bill to PAN, certificates and declarations. |
| Party GSTIN | GSTIQ | GSTIQ | text | 15-character GSTIN. Leave blank for unregistered suppliers and imports. |
| Party PAN | TDSIQ | TDSIQ | text | 10-character PAN. Write PANNOTAVBL if the vendor has not given one. |
| Supplier Invoice No | Both | Both | text | Invoice or credit note number exactly as on the supplier's document. |
| Supplier Invoice Date | Both | - | date | Date on the supplier's document. |
| Place of Supply | GSTIQ | - | text | State name, e.g. Karnataka. |
| Purchase Ledger | Both | - | text | Expense or purchase ledger. Used by both ledger masters to decide ITC policy and TDS nature. |
| HSN/SAC | GSTIQ | - | text | HSN or SAC code. |
| Narration | Both | - | text | What was bought, in plain words (e.g. 'Security guard services contract'). TDSIQ reads it when there is no ledger master. |
| Taxable Value | Both | Both | number | Value before GST. Negative on a supplier credit note. |
| GST Rate % | GSTIQ | - | number | 18 for 18%. One line per rate for a multi-rate invoice. |
| IGST | GSTIQ | GSTIQ | number | Integrated tax. Fill IGST, or CGST and SGST. |
| CGST | GSTIQ | GSTIQ | number | Central tax. |
| SGST | GSTIQ | GSTIQ | number | State or UT tax. |
| Cess | GSTIQ | - | number | Compensation cess, if any. |
| Gross Total | Both | - | number | Taxable value plus GST charged by the supplier. |
| Reverse Charge | GSTIQ | - | list | Y or N. |
| ITC Eligibility | GSTIQ | - | list | Inputs, Input Services, Capital Goods or Ineligible. |
| TDS Section | TDSIQ | - | list | Section the books deducted under, e.g. 194C. Blank if no TDS. |
| TDS Payment Code | TDSIQ | - | list | Payment code used in the books, e.g. 1024. |
| TDS Rate % | TDSIQ | - | number | 2 for 2%. |
| TDS Base | TDSIQ | - | number | Amount the books deducted TDS on. |
| TDS Amount | TDSIQ | TDSIQ* | number | TDS deducted in the books. *Needed for the law-vs-books layer; 0 or blank if none. |
| Net Payable | TDSIQ | - | number | Gross total less TDS. |

To change the template, edit `templates/build_template.py` (identical in both repositories) and run `python templates/build_template.py`.

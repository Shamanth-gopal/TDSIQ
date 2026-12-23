# TDSIQ rulebook

Rule version **2026.12-r2**. Every exception in the output carries one of the codes on this page, so any decision can be traced back to a rule.

> Screening rules, not legal advice. Check them against the Income-tax Act, 2025, the rules and the notifications in force for the period before relying on them. Payment codes follow published rate charts; confirm them against the notified codes.

TDSIQ runs four layers. Each one compares against the right source, and each problem is reported once, in the layer where it occurs.

| Layer | Compares | Question |
|---|---|---|
| 1. Law | purchase register + vendor master | What TDS does the law require on each bill? |
| 2. Law vs books | layer 1 vs TDS as per books | Did the books deduct the right TDS? |
| 3. Books vs return | books vs filed statements | Was what the books show correctly reported? |
| 4. Books vs challans | books vs challans | Was it deposited, in full and on time? |

---

## 1. Inputs

| Input | Read how | Notes |
|---|---|---|
| Purchase register with TDS as per books | The [common template](purchase-register-template.md), or any register: header row found by name, columns mapped from aliases (`Voucher No`, `Bill No`, `Narration`, `TDS Amount`, …). | Lines with the same voucher number are combined into one bill. Supplier credit notes are skipped and listed. Total and blank rows are skipped and listed. Formula cells saved without values (common in ERP exports) are recomputed from their formulas and disclosed. |
| Vendor master | The [vendor master template](tds-templates.md), or CSV / XLSX with PAN and name | PAN, entity type, an optional TDS Nature override, a lower deduction certificate (number, rate, limit, validity) and a transporter declaration, from their own columns or from free text. |
| Ledger master (optional) | CSV or XLSX: `Expense Head`, `TDS Nature` | Overrides the keyword mapping. Natures: `contract`, `transport`, `professional`, `technical`, `rent_building`, `rent_machinery`, `commission`, `goods`, `interest`. |
| TDS console extract | The [TDS console template](tds-templates.md), or any XLSX with tabs named statement status, deductee details and challan details | Quarters marked "Filed" are reconciled; other quarters are checked against law only. |

## 2. Layer 1 — TDS as per law

Bills are processed in posting-date order. The posting date is the date of credit. Thresholds are tested **per payee (PAN)**: one PAN booked under several vendor codes is one deductee; a vendor without a valid PAN is tracked by its vendor code. Every yearly total starts at zero on 1 April, also when the register spans two financial years. The TDS base is the taxable value, excluding GST shown separately. TDS is rounded to the nearest rupee per bill, half up.

### Section

The nature of the expense decides the section, not the GL name alone. The ledger master is used first, then the vendor master's TDS Nature, then keywords in the description and expense head, checked in this order:

| Order | Nature | Example keywords | Section |
|---|---|---|---|
| 1 | transport | freight, transport, cargo, carriage | 194C |
| 2 | interest | interest | 194A |
| 3 | commission | commission, brokerage | 194H |
| 4 | rent_machinery | hire / rent + equipment, machinery, forklift, refrigeration | 194I(a) |
| 5 | rent_building | rent, lease, premises | 194I(b) |
| 6 | goods | goods, purchase, raw material | 194Q |
| 7 | technical | technical, software, IT support, ERP | 194J(a) |
| 8 | professional | legal, audit, advisory, consulting, chartered | 194J(b) |
| 9 | contract | housekeeping, security, advertising, event, catering, repair, design, photography | 194C |

Anything unmatched is flagged `NATURE-UNCLASSIFIED`, and no TDS is guessed. Photography, design and similar commissioned work are treated as 194C contract work: they are not notified professions under 194J. Map them to `professional` in the ledger master to take the other view.

### Rates and thresholds (Tax Year 2026-27)

| Section | Payment code | Rate | Threshold |
|---|---|---|---|
| 194C individual / HUF | 1023 | 1% | ₹30,000 single bill or ₹1,00,000 in the year |
| 194C others | 1024 | 2% | same |
| 194J(a) technical services | 1026 | 2% | ₹50,000 in the year |
| 194J(b) professional fees | 1027 | 10% | ₹50,000 in the year |
| 194I(a) plant, machinery, equipment | 1008 | 2% | ₹50,000 per month |
| 194I(b) land, building, furniture | 1009 | 10% | ₹50,000 per month |
| 194H commission | 1006 | 2% | ₹20,000 in the year |
| 194Q purchase of goods | 1031 | 0.1% | ₹50 lakh per seller in the year, TDS on the excess; only if the buyer's prior-year turnover exceeded ₹10 crore |
| 194A interest (not bank / post office) | 1022 | 10% | ₹10,000 in the year |
| No valid PAN | — | 20% (5% for 194Q) | replaces the normal rate |

The entity type comes from the 4th character of the PAN: `P` (individual) and `H` (HUF) take the 194C individual rate, all others the 2% rate. Without a PAN, the vendor master's entity type is used.

### Special rules

| Rule | Treatment |
|---|---|
| **Rent per month** | The ₹50,000 rent limit is tested on the payee's total rent for the month, not bill by bill. The bill that takes the month above ₹50,000 also carries the month's earlier untaxed rent bills; later bills that month are taxed in full. |
| **Catch-up** | When a yearly threshold is first crossed, the TDS base on the crossing bill is that bill plus every earlier untaxed bill to the same vendor in the year. This is tested on every bill, including a bill that is above the single-bill limit on its own. After crossing, every bill is taxed in full. |
| **194Q** | On the crossing bill, the base is only the amount above ₹50 lakh. |
| **Lower deduction certificate** | The certificate rate applies within its validity and up to its limit. A bill that crosses the limit is split: certificate rate up to the limit, normal rate on the rest. The normal rate applies after that. |
| **Transporter** | A transporter with a declaration (not more than 10 goods carriages) and a PAN has no TDS under 194C. The nil deduction is still reported with remark "T". |
| **Duplicate bill** | A bill matching an earlier one on vendor, invoice number, invoice date and amount gets nil TDS and is left out of yearly totals. |

## 3. Layer 2 — law vs books

| Code | Meaning | Typical fix |
|---|---|---|
| `194C-ENTITY-RATE` | Firm or company deducted at 1%, or individual at 2% | Deduct the shortfall from the next payment, deposit with interest |
| `SECTION-MISCLASSIFIED` | Payment booked under the wrong section | Deduct the shortfall under the right code; correct the statement |
| `RENT-RATE` | Machinery rent at the building rate, or the reverse | Correct the 194I clause |
| `TDS-OMITTED` | TDS due but not deducted | Deduct and deposit with interest; report it |
| `DEDUCTED-BELOW-THRESHOLD` | TDS deducted though no threshold was met | Stop deducting; the vendor claims credit |
| `TDS-NOT-APPLICABLE` | TDS deducted where none applies (for example a transporter) | Stop deducting |
| `GST-IN-TDS-BASE` | GST included in the base | Exclude GST shown separately |
| `CATCH-UP-MISSED` | Threshold crossed but earlier bills not taxed | Deduct the catch-up and deposit with interest |
| `194Q-FULL-BILL` | 194Q charged on the full bill, not the excess | Charge only on the excess |
| `NO-PAN-RATE` | No PAN but the normal rate used | Collect the PAN or deduct at 20% |
| `CERTIFICATE-CAP-EXCEEDED` | Certificate rate used beyond its limit or validity | Track use; normal rate beyond the limit |
| `DUPLICATE-BILL` | TDS deducted on a duplicate bill | Reverse the duplicate |
| `BASE-DIFFERENCE`, `RATE-DIFFERENCE` | Any other difference in base or rate | Stated with amounts |

## 4. Layer 3 — books vs filed statements

Only books lines with TDS (or a reportable nil, such as a transporter) in a filed quarter are expected in a statement. A books error that was reported as booked is a layer 2 issue only.

| Step | Rule |
|---|---|
| R-01 Exact | PAN, payment code, date, amount and TDS all agree |
| R-02 Partial | All but one field agree → `RETURN-PAN-ERROR`, `RETURN-CODE-ERROR` or `RETURN-TDS-MISMATCH` |
| R-03 Quarter | Same PAN, code, amount and TDS, dates within 7 days either side of a quarter end → **one** `RETURN-QUARTER-ERROR` (not a missing row plus an extra row). Within the same quarter → `RETURN-DATE-ERROR`. |
| R-04 Leftovers | A books entry with no row → `RETURN-MISSING`; a row with no books entry → `EXTRA-RETURN`, naming the row it repeats if there is one |

A side effect stays inside its root-cause exception. For example, a keying error that leaves part of a row undeposited, or a challan balance left unused, is explained in the `RETURN-TDS-MISMATCH` line, not raised separately. Rows whose challan was short show **Deposit short** at bill level.

## 5. Layer 4 — books vs challans and interest

| Code | Rule |
|---|---|
| `LATE-DEPOSIT` | Deposit after the 7th of the next month (30 April for March). One line per month, covering all its challans. |
| `SHORT-DEPOSIT` | Challan tax below the TDS booked for that month and code |
| `NO-CHALLAN` | TDS booked with no challan for the month and code |
| `UNUSED-BALANCE` | Challan balance in a filed quarter not used by any statement row, linked to the missing row that should use it |
| `CODE-MISMATCH` | Shown in the challan's issues when a row is reported against a challan with a different code |

Interest is indicative, per month or part of a month, counted by calendar month, to the cut-off date set for the organisation:

- **Late deposit:** 1.5% from the month of deduction to the month of deposit.
- **Short deposit:** 1.5% from the month of deduction to the cut-off.
- **Short deduction:** 1% from the month the TDS was deductible to the cut-off.

## 6. Three-way result

| Result | When |
|---|---|
| All three agree | Law, books and return agree, including a correct nil |
| Law vs books exception | Layer 2 exception; the return reflects the books |
| Books vs return exception | Layer 3 exception |
| Deposit short | Return agrees, but the challan behind the row is short |
| Law vs books + books vs return exception | Both |
| Not filed: law and books agree / law vs books exception | The quarter's statement is not filed yet |
| Not in books | A statement row with no books entry |

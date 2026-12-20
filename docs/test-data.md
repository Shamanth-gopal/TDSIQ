# Test data

Both sample organisations are fictional. All names, PANs, the TANs and challan numbers are made up. Regenerate them with:

```bash
python tools/synthetic_data/build_dataset.py
```

Each folder in `data/samples/` holds:

| File | What it is |
|---|---|
| `books.xlsx` | Purchase register for April to November 2026 with TDS as per books (section, payment code, rate, base, amount) |
| `vendor_master.csv` | PAN, entity type, nature of supply, certificates and declarations |
| `ledger_master.csv` | Expense head → TDS nature (Nimbus only; Dummy Foods has none, so its sections come from keywords) |
| `tds_console.xlsx` | Statement status (Q1 and Q2 filed, Q3 not yet due), deductee rows as filed, and all challans |
| `org.json` | Deductor profile: TAN, 194Q applicability, interest cut-off |
| `answer_key.xlsx` | Expected result for every bill, expected challan exceptions and headline totals, built by the generator from its own ground truth |

## What is planted

| | Nimbus Home Retail | Dummy Foods |
|---|---|---|
| Bills | 111 | 111 |
| Law vs books | 18: firm at 1% (×4), CA fees under 194C, rent not deducted, GST in base, catch-up missed, 194Q on full bill, no PAN at 1% (×2), certificate limit exceeded (×2), design charged 10% under 194J (×3), forklift hire at 10%, duplicate bill | 19: same types, different months, with a ₹14 lakh certificate that runs out inside Q2 |
| Books vs return | 6: missing row, PAN with swapped digits, wrong payment code, TDS keyed wrong, 30-Jun credit reported in Q2, row reported twice | 6: same types on different vendors, with a keying error that under-reports TDS |
| Challans | July deposited late, September code 1027 short by ₹15,000, unused balance from the missing row | October deposited late, August code 1009 short by ₹10,000, unused balance from the missing row |
| Correct cases (must not be flagged) | Transporter with declaration, photography under ₹1 lakh, commission, interest, packaging purchases under ₹50 lakh | Same types |

## Where the Nimbus set came from

The Nimbus set was first used to test an LLM agent built from the prompt in [agent-prompt.md](agent-prompt.md). Three review rounds found the problems below, and each one is now a regression test:

| Agent weakness | Test |
|---|---|
| Missed the 194C catch-up on earlier bills | `test_law.py::test_catch_up_applies_even_when_crossing_bill_alone_exceeds_single_limit` |
| Deducted TDS on a duplicate bill "pending confirmation" | `test_law.py::test_duplicate_bill_gets_nil_and_is_left_out_of_yearly_total` |
| Labelled every difference SHORT or EXCESS with generic text | `test_checks.py::test_every_root_cause_is_found_with_amounts`, `test_fixes_are_specific_never_generic` |
| Split a quarter error into a missing row plus an extra row | `test_matching.py::test_quarter_error_is_one_issue_not_missing_plus_extra` |
| Raised return errors for books errors that were reported as booked | `test_matching.py::test_books_errors_reported_correctly_are_not_return_errors` |
| Flagged clean nil bills and transporters as exceptions | `test_checks.py::test_clean_bills_carry_no_warning` |
| Counted a keying error twice, with a wrong "matched on amount" note | `test_matching.py::test_keying_error_is_one_exception_with_its_side_effect_explained` |
| Showed short-deposited bills as Matched | `test_matching.py::test_deposit_short_shows_at_bill_level` |
| Late-deposit text said 1 month while interest used 2 | `test_challans.py::test_late_deposit_is_one_line_per_month_with_matching_months` |
| Unused challan balance not linked to its cause | `test_challans.py::test_unused_balance_links_to_the_missing_statement_row` |

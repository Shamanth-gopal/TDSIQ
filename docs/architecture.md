# Architecture

TDSIQ is a plain Python package with no UI dependency. The Streamlit app and the command line are thin layers on top of `tdsiq.pipeline.run`.

```
readers/           files -> DataFrames + IngestReport (rows read, skipped, notes, issues)
rules/sections.py  sections, rates, thresholds, nature-of-expense mapping
law.py             layer 1: per-bill TDS as per law, in posting-date order
checks.py          layer 2: root-cause classification of law vs books
matching.py        layer 3: statement rows matched to books (R-01 … R-04)
challans.py        layer 4: challans, unused balances, interest
pipeline.py        orchestration; builds detail, exceptions, vendor and quarter tables, totals
report.py          seven-tab workbook; Summary is formulas only, with tie-out checks
evaluation.py      scores a run against an answer key
```

## Design choices

- **Law is computed blind to the books.** Layer 1 never reads the books TDS columns, so a books error cannot leak into the "correct" figure.
- **Each layer compares against the right source.** The return is compared with the books, never with the purchase register, so a books error reported as booked is not double-counted as a return error.
- **One exception per root cause.** Side effects (a deposit gap from a keying error, a challan balance left by a missing row) are explained inside the root-cause line, or linked to it.
- **Clean rows stay clean.** A bill where all three agree, including a correct nil, carries no warning text.
- **Matching without invoice numbers.** Statements don't carry invoice numbers, so matching uses PAN, payment code, date and amount, exact first, then one field at a time, with a narrow date window for quarter errors so recurring monthly bills (rent, retainers) can't be matched to the wrong month.
- **Readable, deterministic, reproducible.** The same inputs always give the same run ID (a hash of the inputs and rule version) and the same output.
- **Formula-driven Summary.** Every Summary figure is an Excel formula pointing at the detail tabs, and a Checks block proves the tabs tie.

## Extending

- **A new section:** add a `Section` in `rules/sections.py` and a nature category in `NATURE_RULES`. Thresholds with catch-up, monthly limits and excess-over limits are already handled generically in `law.py`.
- **A new exception:** add the code to `LAW_CODES` (`checks.py`) or `RETURN_CODES` (`matching.py`), with a test.
- **Another ERP's register:** add header aliases in `readers/books.py`.
- **A new test set:** add a case module in `tools/synthetic_data/` and list it in `build_dataset.py`.

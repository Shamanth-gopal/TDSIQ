<div align="center">

# TDSIQ — Intelligent TDS Reconciliation

**Three-way TDS reconciliation for Indian companies: TDS as per law (recomputed from the purchase register), TDS as per books, and TDS as per the filed quarterly statements and challans.**

![tests](https://img.shields.io/badge/tests-44%20passing-2E7D32) ![accuracy](https://img.shields.io/badge/answer%20keys-914%2F914-2E7D32) ![python](https://img.shields.io/badge/python-3.10%2B-1F3864) ![streamlit](https://img.shields.io/badge/demo-Streamlit-1F3864) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

[Run the demo](#run-the-demo) · [Rulebook](docs/rules.md) · [Architecture](docs/architecture.md) · [Test data](docs/test-data.md) · [Agent prompt](docs/agent-prompt.md) · [Input templates](#input-templates)

</div>

![TDSIQ overview](docs/screenshots/overview.png)

## Why this exists

Every quarter, finance teams match TDS in the books against what was filed and deposited. Most tools stop there, and miss the expensive mistakes:

- **The books can be wrong and still "match".** A firm deducted at the 1% individual rate, professional fees booked under 194C, or a catch-up missed when a contractor crossed ₹1 lakh for the year, all reconcile perfectly to the return, because the return was prepared from the same books.
- **Returns drift from the books.** A PAN with two digits swapped, a row under the wrong payment code, a 30 June credit reported in Q2 or a row keyed twice. Each one costs the vendor their credit and needs a correction statement.
- **Challans hide their own problems.** Late deposits, short challans and unused balances only make sense when traced back to the bills and statement rows behind them.

TDSIQ recomputes the TDS that the law requires from the purchase register and vendor master, independently of the books. It then compares the books against that figure, and the filed statements and challans against the books. Every exception names its root cause, its amount, the fix and where to make it.

## What it does

| | |
|---|---|
| **Recomputes TDS as per law** | Section from the nature of the expense (ledger master or keywords), rate from the PAN's entity type, thresholds with a running total per payee (PAN) and financial year (per month for rent), **catch-up on earlier bills** when a yearly limit is crossed, 194Q only on the excess over ₹50 lakh, lower deduction certificates split at their limit, 20% without a PAN, the transporter exemption, duplicate bills, GST kept out of the base. |
| **Law vs books** | Classifies each difference by cause: entity rate, wrong section, machinery vs building rent, TDS omitted, below threshold, GST in base, catch-up missed, 194Q on the full bill, no-PAN rate, certificate limit exceeded, duplicate. |
| **Books vs filed statements** | Matches statement rows to the books on PAN, payment code, date and amount (statements carry no invoice number). Finds missing and extra rows, PAN, code and amount errors, and pairs a misdated row across a quarter end as **one** quarter error. |
| **Books vs challans** | Late and short deposits, unused challan balances linked to the statement row that should have used them, and rows reported against a challan with a different code. Interest is worked out to a cut-off date. |
| **Produces the workbook** | Seven tabs: Summary (all formulas, with TRUE/FALSE tie-out checks), Three-Way Recon, Exceptions, Challan Recon, Vendor Recon, Quarter-Section Summary and Assumptions. |

## Results on the synthetic test sets

Two fictional companies, April to November 2026, with Q1 and Q2 statements filed:

| Organisation | Bills | Law vs books | Books vs return | Challan | Checks passed |
|---|---|---|---|---|---|
| Nimbus Home Retail Pvt Ltd | 111 | 18 | 6 | 3 | **457 / 457** |
| Dummy Foods Pvt Ltd (no ledger master: sections classified from descriptions) | 111 | 19 | 6 | 3 | **457 / 457** |

Each answer key is built by the data generator from its own ground truth, independently of the engine. The checks cover TDS as per law, both exception layers and the three-way result for every bill, plus statement rows not in books, challan exceptions and headline totals.

TDSIQ came out of testing an LLM agent on the same task. The Nimbus dataset is the one that agent was scored against, and every weakness found in its three review rounds is now a test here. See [Test data](docs/test-data.md).

| Every bill explains itself | Exceptions by layer and cause |
|---|---|
| ![detail](docs/screenshots/detail.png) | ![exceptions](docs/screenshots/exceptions.png) |
| **Challans, interest and unused balances** | **Assumptions and data notes, stated** |
| ![challans](docs/screenshots/challans.png) | ![assumptions](docs/screenshots/assumptions.png) |

## Input templates

TDSIQ takes three inputs, each with a template in [`templates/`](templates) and in the demo's sidebar:

| Template | What goes in it | Guide |
|---|---|---|
| `purchase_register_template.xlsx` | Purchase register with TDS as per books. **Shared with [GSTIQ](https://github.com/Shamanth-gopal/GSTIQ)**, so one export from the books works in both tools. | [purchase-register-template.md](docs/purchase-register-template.md) |
| `tds_console_template.xlsx` | Filed statements (status by quarter, deductee rows) and challans, as the TDS console shows them | [tds-templates.md](docs/tds-templates.md) |
| `vendor_master_template.xlsx` | PAN, entity type, lower deduction certificates, transporter declarations and an optional TDS nature per vendor | [tds-templates.md](docs/tds-templates.md) |

Each has an Instructions sheet, empty sheets with dropdowns, and a worked example. The three examples reconcile to **All three agree** when run together.

## Run the demo

```bash
git clone https://github.com/Shamanth-gopal/TDSIQ.git
cd TDSIQ
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

Pick one of the two synthetic organisations, or upload your own purchase register, TDS console extract and vendor master in the template layouts. To host it for free, deploy the repository on [Streamlit Community Cloud](https://streamlit.io/cloud) with `app/streamlit_app.py` as the entry point.

### Command line

```bash
python -m tdsiq run data/samples/nimbus_retail_apr_nov_2026 --out reconciliation.xlsx
python -m tdsiq run --books register.xlsx --console tds_console.xlsx --vendor-master vendors.csv --out reconciliation.xlsx
python -m tdsiq evaluate data/samples/nimbus_retail_apr_nov_2026      # score against the answer key
```

### Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## How it works

```mermaid
flowchart LR
    A[Purchase register<br/>+ TDS as per books] --> L[Layer 1<br/>TDS as per law]
    V[Vendor master<br/>PAN · certificates · declarations] --> L
    G[Ledger master<br/>optional] --> L
    L --> B[Layer 2<br/>law vs books]
    C[TDS console<br/>statements · challans] --> R[Layer 3<br/>books vs return]
    B --> R
    C --> H[Layer 4<br/>books vs challans]
    R --> O[Seven-tab workbook<br/>+ Streamlit app]
    H --> O
```

- **[Rulebook](docs/rules.md):** sections, rates, thresholds, the catch-up rule, every exception code and how interest is worked out.
- **[Architecture](docs/architecture.md):** modules, design choices and how to extend it.
- **[Agent prompt](docs/agent-prompt.md):** the system prompt for an LLM agent doing the same job, written from the same rules.

## Project structure

```
tdsiq/                 engine (no UI dependency)
  readers/             purchase register, vendor and ledger masters, TDS console
  rules/sections.py    sections, rates, thresholds, nature-of-expense mapping
  law.py               layer 1: TDS as per law
  checks.py            layer 2: law vs books, root-cause codes
  matching.py          layer 3: books vs filed statements
  challans.py          layer 4: books vs challans, interest
  pipeline.py          runs the four layers, builds the output tables
  report.py            seven-tab workbook with a formula-driven Summary
  evaluation.py        scoring against answer keys
app/streamlit_app.py   interactive demo
data/samples/          two synthetic organisations with answer keys
templates/             input templates: purchase register (shared with GSTIQ), TDS console, vendor master
tools/synthetic_data/  generator for the test sets
tests/                 56 tests, incl. random stress datasets
docs/                  rulebook, architecture, test data, agent prompt
```

## Limitations

TDSIQ is a screening tool, not a legal opinion. Rules are versioned (`2026.12-r2`) and follow the Income-tax Act, 2025 (Section 393) for Tax Year 2026-27. Payment codes follow published rate charts and must be checked against the notified codes. Interest is indicative. It covers non-salary resident TDS. Salary, non-resident payments (Form 15CA/CB), TCS, credit notes and advance payments are not handled yet; supplier credit notes in the register are skipped and listed. All data here is synthetic.

## Roadmap

- Credit notes and advances (TDS at the earlier of credit or payment)
- Non-resident payments with DTAA rates and Form 15CA/15CB checks
- TRACES justification report import, to reconcile against the department's own defaults
- PAN-Aadhaar inoperative status and specified-person (non-filer) rates
- Draft correction statement rows from the exceptions

## Author

**Shamanth Gopal**, Chartered Accountant — about 7 years in direct and indirect tax, cross-border compliance and multi-entity reporting. TDSIQ is the companion to [GSTIQ](https://github.com/Shamanth-gopal/GSTIQ): both turn reconciliation work I've done by hand into something testable and explainable.

[LinkedIn](https://www.linkedin.com/in/shamanth-gopal)

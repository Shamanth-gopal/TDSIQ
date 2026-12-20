"""Case 2 - Dummy Foods Pvt Ltd (synthetic), Apr-Nov 2026.

Different vendors, amounts and error placement from case 1, a tighter certificate limit that runs
out inside Q2, a late October deposit, and NO ledger master - so the engine has to classify the
nature of each expense from its description.
"""
import datetime as dt
import random

from gen_common import r100

SEED = 9090
CHALLAN_SEED = 31
DOC_PREFIX = "PV"
CHALLAN_START = 51200
BSR = "6390009"
LATE_MONTH, LATE_DAY = 10, 13
SHORT_DEPOSIT = (8, "1009", 10000)
FILED_QUARTERS = ("Q1", "Q2")
WRONG_RETURN_CODE = "1027"
STATEMENTS = [
    ("Q1", "Q1 (Apr-Jun 2026)", dt.date(2026, 7, 30), dt.date(2026, 7, 31), "ACK26Q1PNED04567K01"),
    ("Q2", "Q2 (Jul-Sep 2026)", dt.date(2026, 10, 27), dt.date(2026, 10, 31), "ACK26Q2PNED04567K01"),
    ("Q3", "Q3 (Oct-Dec 2026)", None, dt.date(2027, 1, 31), ""),
]
ORG = {
    "org_id": "dummyfoods",
    "name": "Dummy Foods Pvt Ltd (synthetic)",
    "tan": "PNED04567K",
    "deductor_type": "Company",
    "turnover_above_10cr": True,
    "period_start": "2026-04-01",
    "period_end": "2026-11-30",
    "settings": {"interest_cutoff": "2026-11-30"},
}
LDC_NO = "LDC/PNE/2026-27/001188"

VENDORS = [
    dict(code="V001", name="Konkan Cargo Movers Pvt Ltd", pan="AAKCK7310P", entity="Company", nature="Outward transportation of finished goods (contract carriage)", head="Transport Outward", key="194C-OTH", gst=18),
    dict(code="V002", name="Shiv Shakti Transport (Prop. Shivaji Pawar)", pan="CJYPP4402B", entity="Individual", nature="Inward freight by goods transport", head="Freight Inward", key="NIL", gst=0, transporter=True,
         notes="Transporter declaration on file: owns not more than 10 goods carriages; PAN furnished"),
    dict(code="V003", name="CleanPro Facility Services", pan="BMVPR6634K", entity="Individual", nature="Factory housekeeping contract", head="Facility Services", key="194C-IND", gst=18),
    dict(code="V004", name="Pinnacle Promotions LLP", pan="AAPFP2290Q", entity="LLP / Firm", nature="Advertising and in-store promotion campaigns", head="Advertisement", key="194C-OTH", gst=18),
    dict(code="V005", name="Utsav Caterers", pan="EFQPS8811M", entity="Individual", nature="Canteen catering contract", head="Staff Welfare", key="194C-IND", gst=5),
    dict(code="V006", name="Mehta Joshi & Co, Chartered Accountants", pan="AAEFM4417C", entity="LLP / Firm", nature="Statutory audit and tax advisory fees", head="Audit Fees", key="194J-PROF", gst=18),
    dict(code="V007", name="Desai Legal Associates", pan="AJTPD9902N", entity="Individual", nature="Legal and documentation fees", head="Legal Charges", key="194J-PROF", gst=18),
    dict(code="V008", name="ByteServe IT Solutions Pvt Ltd", pan="AACCB5521H", entity="Company", nature="ERP support and maintenance (technical services)", head="IT Services", key="194J-FTS", gst=18),
    dict(code="V009", name="QualiFirst Food Safety Consultants Pvt Ltd", pan="AABCQ6612D", entity="Company", nature="Food safety consulting retainer", head="Consultancy", key="194J-PROF", gst=18, ldc=LDC_NO, ldc_limit=1400000,
         notes=f"Lower deduction certificate {LDC_NO} (old s.197): 2% on payments up to Rs 14,00,000; valid 01-Apr-2026 to 31-Mar-2027"),
    dict(code="V010", name="Rhea Kapoor (freelance illustrator)", pan="CQZPK3348E", entity="Individual", nature="Packaging artwork and graphic design", head="Design Charges", key="194C-IND", gst=0, notes="Unregistered under GST"),
    dict(code="V011", name="Patil Warehousing (landlord)", pan="AFKPP7780R", entity="Individual", nature="Warehouse building rent - Chakan", head="Rent - Warehouse", key="194I-LB", gst=18),
    dict(code="V012", name="ColdChain Equipment Rentals Pvt Ltd", pan="AACCC6703L", entity="Company", nature="Hire of refrigeration equipment", head="Equipment Hire", key="194I-PM", gst=18),
    dict(code="V013", name="Ganesh Distributors", pan="BKLPG2265F", entity="Individual", nature="Distributor commission on sales", head="Commission", key="194H", gst=18),
    dict(code="V014", name="Sahyadri Agro Products Ltd", pan="AAECS3398M", entity="Company", nature="Purchase of raw milk and dairy inputs (goods)", head="Purchases - Raw Material", key="194Q", gst=5),
    dict(code="V015", name="FlexiPack Polymers Pvt Ltd", pan="AABCF7709J", entity="Company", nature="Purchase of laminated pouches (goods)", head="Purchases - Packing Material", key="194Q", gst=18),
    dict(code="V016", name="Om Sai Electrical Works", pan="", entity="Individual", nature="Electrical repair and installation work", head="Repairs - Electrical", key="194C-IND", gst=18, notes="PAN not furnished"),
    dict(code="V017", name="Trident Finlease Pvt Ltd", pan="AADCT2287K", entity="Company", nature="Interest on inter-corporate loan", head="Interest on Loan", key="194A", gst=0, notes="Non-bank lender"),
    dict(code="V018", name="Bharat Guarding Services Pvt Ltd", pan="AAJCB4456S", entity="Company", nature="Security guard services contract", head="Security Charges", key="194C-OTH", gst=18),
    dict(code="V019", name="Lens & Light Studio (Prop. Arjun Nair)", pan="DVNPN6612A", entity="Individual", nature="Product photography for catalogue", head="Photography", key="194C-IND", gst=0, notes="Unregistered under GST"),
]
U = random.uniform
SCHEDULE = [
    ("V001", "all", lambda m: r100(U(120000, 260000))),
    ("V002", "all", lambda m: r100(U(40000, 75000))),
    ("V003", "all", 72000, 3),
    ("V004", (4, 7, 9, 11), lambda m: r100(U(150000, 300000))),
    ("V005", (4, 5, 6, 8, 10, 11), lambda m: r100(U(16000, 26000))),
    ("V006", (5, 6, 10), lambda m: {5: 150000, 6: 210000, 10: 90000}[m]),
    ("V007", (6, 8), lambda m: {6: 65000, 8: 120000}[m]),
    ("V008", "all", lambda m: 168000 if m == 5 else 110000),
    ("V009", "all", 250000, 6),
    ("V010", (5, 8, 11), lambda m: {5: 14000, 8: 16000, 11: 19000}[m]),
    ("V011", "all", 180000, 1),
    ("V012", "all", 64000, 2),
    ("V013", "all", lambda m: r100(U(25000, 52000))),
    ("V014", "all", lambda m: r100(U(700000, 860000))),
    ("V015", (5, 7, 9, 11), lambda m: r100(U(300000, 450000))),
    ("V016", (4, 7, 10), lambda m: {4: 36000, 7: 24000, 10: 52000}[m]),
    ("V017", (6, 9), 150000, 30, "Interest on loan of Rs 50 lakh @12% - quarter ended"),
    ("V018", "all", 95000, 4),
    ("V019", (5, 7, 9), lambda m: {5: 18000, 7: 22000, 9: 26000}[m]),
]
DUPLICATE = ("V003", 7)
BOOK_ERRORS = dict(
    firm_at_individual_rate="V004", professional_as_contract=("V006", 10), rent_not_deducted=("V011", 6),
    gst_in_base=("V008", 5), catchup_missed="V005", goods_194q="V014", no_pan="V016",
    deducted_below_threshold="V010", machinery_at_building_rate=("V012", 8),
)
RETURN_ERRORS = dict(missing=("V006", 6), pan=("V018", 5), code=("V008", 7), tds=("V013", 8), quarter=("V017", 6), extra=("V001", 5))
LEDGER_MASTER = None

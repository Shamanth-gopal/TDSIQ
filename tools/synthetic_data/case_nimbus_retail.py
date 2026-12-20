"""Case 1 - Nimbus Home Retail Pvt Ltd (synthetic), Apr-Nov 2026.

This is the dataset used to test the first TDS reconciliation agent: 111 bills, 18 law-vs-books
errors, 6 books-vs-return errors, a late July deposit and a short September challan.
"""
import datetime as dt
import random

from gen_common import r100

SEED = 4242
CHALLAN_SEED = 99
DOC_PREFIX = "PJ"
CHALLAN_START = 20310
BSR = "0510308"
LATE_MONTH, LATE_DAY = 7, 12
SHORT_DEPOSIT = (9, "1027", 15000)
FILED_QUARTERS = ("Q1", "Q2")
WRONG_RETURN_CODE = "1027"
STATEMENTS = [
    ("Q1", "Q1 (Apr-Jun 2026)", dt.date(2026, 7, 28), dt.date(2026, 7, 31), "ACK26Q1BLRN09876F01"),
    ("Q2", "Q2 (Jul-Sep 2026)", dt.date(2026, 10, 29), dt.date(2026, 10, 31), "ACK26Q2BLRN09876F01"),
    ("Q3", "Q3 (Oct-Dec 2026)", None, dt.date(2027, 1, 31), ""),
]
ORG = {
    "org_id": "nimbus",
    "name": "Nimbus Home Retail Pvt Ltd (synthetic)",
    "tan": "BLRN09876F",
    "deductor_type": "Company",
    "turnover_above_10cr": True,
    "period_start": "2026-04-01",
    "period_end": "2026-11-30",
    "ledger_master": "ledger_master.csv",
    "settings": {"interest_cutoff": "2026-11-30"},
}
LDC_NO = "LDC/BLR/2026-27/004512"

VENDORS = [
    dict(code="V001", name="Swift Logistics Pvt Ltd", pan="AAKCS4521M", entity="Company", nature="Freight - outward (contract carriage)", head="Freight Outward", key="194C-OTH", gst=18),
    dict(code="V002", name="Ravi Roadlines (Prop. Ravi Kumar)", pan="BQRPK7712D", entity="Individual", nature="Freight - inward (GTA, RCM)", head="Freight Inward", key="NIL", gst=0, transporter=True,
         notes="Transporter declaration on file: owns not more than 10 goods carriages; PAN furnished"),
    dict(code="V003", name="Kumar Housekeeping Services", pan="CHJPK3349L", entity="Individual", nature="Housekeeping services", head="Housekeeping", key="194C-IND", gst=18),
    dict(code="V004", name="BrightAd Media LLP", pan="AAQFB6610K", entity="LLP / Firm", nature="Advertising campaigns", head="Advertisement", key="194C-OTH", gst=18),
    dict(code="V005", name="Celebrations Events & Decor", pan="DKVPS2290H", entity="Individual", nature="Store event set-up", head="Marketing Events", key="194C-IND", gst=18),
    dict(code="V006", name="Sharma & Associates, Chartered Accountants", pan="AAJFS8834Q", entity="LLP / Firm", nature="Tax advisory and audit fees", head="Professional Fees", key="194J-PROF", gst=18),
    dict(code="V007", name="Rao Law Chambers", pan="AGNPR5567C", entity="Individual", nature="Legal fees", head="Legal Fees", key="194J-PROF", gst=18),
    dict(code="V008", name="CloudNine Technologies Pvt Ltd", pan="AADCC9021R", entity="Company", nature="IT support and software maintenance (technical services)", head="IT Support", key="194J-FTS", gst=18),
    dict(code="V009", name="InfraConsult Advisors Pvt Ltd", pan="AAGCI4478B", entity="Company", nature="Supply-chain consulting retainer", head="Consultancy", key="194J-PROF", gst=18, ldc=LDC_NO,
         notes=f"Lower deduction certificate {LDC_NO} (old s.197): 2% on payments up to Rs 16,00,000; valid 01-Apr-2026 to 31-Mar-2027"),
    dict(code="V010", name="Anita Desai (freelance designer)", pan="BXZPD1123F", entity="Individual", nature="Graphic design", head="Design Charges", key="194C-IND", gst=0, notes="Unregistered under GST"),
    dict(code="V011", name="K. Srinivasan (landlord)", pan="AEXPS6678N", entity="Individual", nature="Office rent - Indiranagar", head="Rent - Office", key="194I-LB", gst=18),
    dict(code="V012", name="EquipRent Solutions Pvt Ltd", pan="AABCE3390G", entity="Company", nature="Forklift / warehouse equipment hire", head="Equipment Hire", key="194I-PM", gst=18),
    dict(code="V013", name="Deepak Agencies", pan="CMWPD4456J", entity="Individual", nature="Sales commission - dealer network", head="Commission", key="194H", gst=18),
    dict(code="V014", name="Vardhman Fabrics Ltd", pan="AAACV2219P", entity="Company", nature="Fabric purchase (goods)", head="Purchases - Raw Material", key="194Q", gst=5),
    dict(code="V015", name="PackRight Industries Pvt Ltd", pan="AAHCP7781E", entity="Company", nature="Packaging material (goods)", head="Purchases - Packing Material", key="194Q", gst=18),
    dict(code="V016", name="Lakshmi Electricals", pan="", entity="Individual", nature="Electrical repair and installation work", head="Repairs - Electrical", key="194C-IND", gst=18, notes="PAN not furnished"),
    dict(code="V017", name="Finvest Capital Pvt Ltd", pan="AAFCF5543H", entity="Company", nature="Interest on inter-corporate deposit", head="Interest on ICD", key="194A", gst=0, notes="Non-bank lender"),
    dict(code="V018", name="Shield Security Services Pvt Ltd", pan="AAMCS6612T", entity="Company", nature="Security guard services", head="Security Charges", key="194C-OTH", gst=18),
    dict(code="V019", name="Pixel Studio (Prop. Manoj Rao)", pan="DTRPM8890K", entity="Individual", nature="Product photography", head="Photography", key="194C-IND", gst=0, notes="Unregistered under GST"),
]
U = random.uniform
SCHEDULE = [
    ("V001", "all", lambda m: r100(U(140000, 220000))),
    ("V002", "all", lambda m: r100(U(55000, 90000))),
    ("V003", "all", 68000, 2),
    ("V004", (5, 8, 10, 11), lambda m: r100(U(180000, 350000))),
    ("V005", (4, 5, 6, 7, 9, 11), lambda m: r100(U(18000, 28000))),
    ("V006", (6, 7, 10), lambda m: {6: 175000, 7: 120000, 10: 225000}[m]),
    ("V007", (5, 9), lambda m: {5: 85000, 9: 140000}[m]),
    ("V008", "all", lambda m: 145000 if m == 8 else 96000),
    ("V009", "all", 250000, 5),
    ("V010", (4, 7, 10), lambda m: {4: 12000, 7: 15000, 10: 18000}[m]),
    ("V011", "all", 240000, 1),
    ("V012", "all", 85000, 1),
    ("V013", "all", lambda m: r100(U(32000, 61000))),
    ("V014", "all", lambda m: r100(U(780000, 920000))),
    ("V015", (4, 6, 8, 10), lambda m: r100(U(260000, 420000))),
    ("V016", (5, 8, 11), lambda m: {5: 42000, 8: 26000, 11: 58000}[m]),
    ("V017", (6, 9), 187500, 30, "Interest on ICD of Rs 75 lakh @10% - quarter ended"),
    ("V018", "all", 120000, 3),
    ("V019", (4, 6, 8), lambda m: {4: 15000, 6: 20000, 8: 25000}[m]),
]
DUPLICATE = ("V018", 10)
BOOK_ERRORS = dict(
    firm_at_individual_rate="V004", professional_as_contract=("V006", 7), rent_not_deducted=("V011", 9),
    gst_in_base=("V008", 8), catchup_missed="V005", goods_194q="V014", no_pan="V016",
    deducted_below_threshold="V010", machinery_at_building_rate=("V012", 6),
)
RETURN_ERRORS = dict(missing=("V007", 5), pan=("V013", 8), code=("V008", 5), tds=("V001", 6), quarter=("V017", 6), extra=("V003", 8))
LEDGER_MASTER = {
    "Freight Outward": "contract", "Freight Inward": "transport", "Housekeeping": "contract", "Advertisement": "contract",
    "Marketing Events": "contract", "Professional Fees": "professional", "Legal Fees": "professional",
    "IT Support": "technical", "Consultancy": "professional", "Design Charges": "contract", "Rent - Office": "rent_building",
    "Equipment Hire": "rent_machinery", "Commission": "commission", "Purchases - Raw Material": "goods",
    "Purchases - Packing Material": "goods", "Repairs - Electrical": "contract", "Interest on ICD": "interest",
    "Security Charges": "contract", "Photography": "contract",
}

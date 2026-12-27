"""Shared paths, column names and assumptions."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "credit_card_clients.csv"
DB = ROOT / "data" / "portfolio.db"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
RESULTS = REPORTS / "results.json"

TARGET = "missed_next_month"
MONTHS = ["Apr", "May", "Jun", "Jul", "Aug", "Sep"]  # 2005, oldest first

# --- Assumptions that are NOT in the data ---------------------------------
LGD = 0.75   # share of the balance lost once an account is 4+ months late
CCF = 0.10   # share of the unused limit drawn before default

# Vietnamese provisioning rules (Circular 31/2024, Decree 86/2024)
SPECIFIC_RATE = {1: 0.0, 2: 0.05, 3: 0.20, 4: 0.50, 5: 1.0}
GENERAL_RATE = 0.0075  # on groups 1 to 4


def save_results(section, values):
    """Store every result in one JSON file; the charts and the README test read it."""
    REPORTS.mkdir(exist_ok=True)
    data = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    data[section] = values
    RESULTS.write_text(json.dumps(data, indent=2, default=float) + "\n")

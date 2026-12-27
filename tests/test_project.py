"""Checks with small hand-worked examples. Run: pytest"""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from step1_prepare import debt_group  # noqa: E402
from step2_portfolio import BUCKETS, prob_reach_worst  # noqa: E402
from step3_scorecard import gini, ks, psi  # noqa: E402
from step4_provision import expected_loss, rule_provision, stressed_pd  # noqa: E402


@pytest.fixture
def results():
    return json.loads((ROOT / "reports" / "results.json").read_text())


@pytest.mark.parametrize("months,group", [(0, 1), (1, 2), (3, 2), (4, 3), (6, 3), (7, 4), (12, 4), (13, 5)])
def test_debt_group(months, group):
    assert debt_group(months) == group


def test_rule_provision():
    d = pd.DataFrame({"balance": [1000, 1000, 1000, 1000, 1000], "debt_group": [1, 2, 3, 4, 5]})
    # specific 0/5/20/50/100% plus general 0.75% on groups 1-4
    assert rule_provision(d).tolist() == pytest.approx([7.5, 57.5, 207.5, 507.5, 1000])


def test_expected_loss():
    d = pd.DataFrame({"balance": [1000, 1000], "credit_limit": [3000, 3000], "bucket": [BUCKETS[0], BUCKETS[3]]})
    pds = pd.Series([0.10, 0, 0, 1.0], index=BUCKETS)
    # on time: 10% x 50% x (1000 + 10% of 2000 unused) = 60; already 4+ late: 50% x 1000
    assert expected_loss(d, pds, lgd=0.5, ccf=0.1).tolist() == pytest.approx([60, 500])


def test_reach_worst_counts_accounts_that_later_recover():
    m = pd.DataFrame([[1, 0, 0, 0], [0, 0.5, 0.5, 0], [0, 0.5, 0, 0.5], [1, 0, 0, 0]], BUCKETS, BUCKETS, dtype=float)
    p = prob_reach_worst(m, 2)
    assert p["On time"] == 0 and p["1-2 months"] == pytest.approx(0.25) and p["3 months"] == pytest.approx(0.5)
    assert stressed_pd(m, 1.0)["3 months"] == pytest.approx(prob_reach_worst(m, 12)["3 months"])


def test_npl_sql():
    con = sqlite3.connect(":memory:")
    pd.DataFrame({"client_id": [1, 2, 3, 4], "month_no": 1, "month": "Apr", "balance": [600, 300, 100, -50],
                  "months_late": [0, 2, 5, 0], "debt_group": [1, 2, 3, 1]}).to_sql("monthly", con, index=False)
    r = pd.read_sql((ROOT / "sql" / "1_debt_groups_by_month.sql").read_text(), con).iloc[0]
    assert r["balance"] == 1000 and r["npl_ratio"] == 0.1 and r["group2plus_ratio"] == 0.4
    assert r["late_account_ratio"] == 0.5


def test_metrics():
    y, p = [0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]
    assert gini(y, p) == 1 and ks(y, p) == 1
    assert psi(list(range(100)), list(range(100))) == pytest.approx(0)


def test_totals_reconcile(results):
    p = results["provision"]
    assert sum(b["balance"] for b in p["by_bucket"].values()) == pytest.approx(p["balance"])
    assert sum(g["rule"] for g in p["by_group"].values()) == pytest.approx(p["rule_total"])
    assert p["npl_ratio"] == pytest.approx(results["portfolio"]["trend"][-1]["npl_ratio"])


def test_readme_numbers_match_results(results):
    text = (ROOT / "README.md").read_text()
    s, p, f = results["scorecard"], results["provision"], results["portfolio"]
    pct = lambda v: f"{100 * v:.1f}%"  # noqa: E731
    expected = [f"{s['gini_test']:.2f}", f"{s['ks_test']:.2f}", f"{s['auc_test']:.2f}", pct(p["rule_ratio"]), pct(p["el_ratio"]),
                f"{100 * p['npl_ratio']:.2f}%", pct(p["el_ratio_low_case"]), pct(p["el_ratio_corrected_on_time_pd"]),
                pct(p["el_ratio_without_september_move"]), pct(p["el_ratio_by_roll_stress"]["1.5"]),
                pct(f["trend"][-1]["group2plus_ratio"]), f"{100 * s['bands'][1]['share_of_missed']:.0f}%",
                f"{s['gini_boosting']:.2f}", f"{s['gini_on_time_only']:.2f}"]
    assert [e for e in expected if e not in text] == []

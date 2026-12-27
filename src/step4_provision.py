"""Step 4: provision under Vietnamese rules versus 12-month expected loss.

Expected loss = PD x LGD x EAD, where PD is the chance of reaching 4+ months
late within 12 months, taken from the roll rates in step 2. It does NOT use the
scorecard PD: that predicts one missed payment, which most clients recover from.
"""
import sqlite3

import pandas as pd

from common import CCF, DB, GENERAL_RATE, LGD, SPECIFIC_RATE, save_results
from step2_portfolio import BUCKETS, consistency_check, prob_reach_worst, roll_matrix, run_sql


def load_september():
    con = sqlite3.connect(DB)
    d = pd.read_sql("""SELECT m.balance, m.months_late, m.debt_group, c.credit_limit
                       FROM monthly m JOIN clients c USING (client_id) WHERE m.month_no = 6""", con)
    con.close()
    d["balance"] = d["balance"].clip(lower=0)
    d["bucket"] = pd.cut(d["months_late"], [-1, 0, 2, 3, 99], labels=BUCKETS).astype(str)
    return d


def rule_provision(d):
    """Unsecured cards, so there is no collateral to deduct."""
    specific = d["balance"] * d["debt_group"].map(SPECIFIC_RATE)
    general = d["balance"].where(d["debt_group"] <= 4, 0) * GENERAL_RATE
    return specific + general


def expected_loss(d, pd_by_bucket, lgd=LGD, ccf=CCF):
    unused = (d["credit_limit"] - d["balance"]).clip(lower=0)
    ead = d["balance"] + ccf * unused.where(d["bucket"] != BUCKETS[-1], 0)
    return d["bucket"].map(pd_by_bucket).astype(float) * lgd * ead


def stressed_pd(matrix, factor):
    """Raise the chance of rolling to a worse bucket by `factor`; staying or curing shrinks to fit."""
    t = matrix.to_numpy().copy()
    for i in range(len(t) - 1):
        worse = t[i, i + 1:].sum()
        if worse == 0:
            continue
        new = min(worse * factor, 1.0)
        t[i, i + 1:] *= new / worse
        t[i, :i + 1] *= (1 - new) / (1 - worse)
    return prob_reach_worst(pd.DataFrame(t, BUCKETS, BUCKETS), 12)


def main():
    d = load_september()
    moves = run_sql("2_roll_rates.sql")
    matrix = roll_matrix(moves)
    # September codes lateness differently (see README), so also test without it.
    before_sep = prob_reach_worst(roll_matrix(moves[moves["month_no"] < 5]), 12)
    base = prob_reach_worst(matrix, 12)
    # Chained roll rates overstated on-time accounts in step 2, so scale that PD down as a test.
    check = consistency_check(moves)[BUCKETS[0]]
    ratio = check["actual"] / check["forecast"]
    corrected, low = base.copy(), before_sep.copy()
    corrected[BUCKETS[0]] *= ratio
    low[BUCKETS[0]] *= ratio
    d["rule"] = rule_provision(d)
    d["el"] = expected_loss(d, base)
    by_bucket = d.groupby("bucket")[["balance", "rule", "el"]].sum().reindex(BUCKETS)
    by_group = d.groupby("debt_group")[["balance", "rule"]].sum()
    total = d["balance"].sum()

    lgd_grid = {str(v): expected_loss(d, base, lgd=v).sum() / total for v in (0.55, 0.75, 0.95)}
    stress = {str(f): expected_loss(d, stressed_pd(matrix, f)).sum() / total for f in (1.0, 1.25, 1.5)}
    out = {
        "balance": total, "rule_total": d["rule"].sum(), "el_total": d["el"].sum(),
        "rule_ratio": d["rule"].sum() / total, "el_ratio": d["el"].sum() / total,
        "npl_ratio": d.loc[d["debt_group"] >= 3, "balance"].sum() / total,
        "by_bucket": by_bucket.to_dict("index"),
        "by_group": {str(k): v for k, v in by_group.to_dict("index").items()},
        "el_ratio_by_lgd": lgd_grid, "el_ratio_by_roll_stress": stress,
        "el_ratio_without_september_move": expected_loss(d, before_sep).sum() / total,
        "pd_12m": base.to_dict(),
        "el_ratio_corrected_on_time_pd": expected_loss(d, corrected).sum() / total,
        "el_ratio_low_case": expected_loss(d, low, lgd=0.55, ccf=0).sum() / total,
        "el_ratio_no_ccf": expected_loss(d, base, ccf=0).sum() / total,
    }
    save_results("provision", out)
    print("step 4:", out)


if __name__ == "__main__":
    main()

"""Step 2: portfolio quality with SQL - debt groups, NPL, roll rates, segments."""
import sqlite3

import numpy as np
import pandas as pd

from common import DB, ROOT, save_results

BUCKETS = ["On time", "1-2 months", "3 months", "4+ months"]


def run_sql(name):
    con = sqlite3.connect(DB)
    try:
        return pd.read_sql((ROOT / "sql" / name).read_text(), con)
    finally:
        con.close()


def roll_matrix(moves):
    m = moves.pivot_table(index="from_bucket", columns="to_bucket", values="accounts",
                          aggfunc="sum", fill_value=0).reindex(index=BUCKETS, columns=BUCKETS, fill_value=0)
    return m.div(m.sum(axis=1), axis=0)


def prob_reach_worst(matrix, months):
    """Chance that an account reaches '4+ months' at least once within `months`.

    '4+ months' is made absorbing: once reached, the account stays counted.
    """
    t = matrix.to_numpy().copy()
    t[-1] = [0, 0, 0, 1]
    return pd.Series(np.linalg.matrix_power(t, months)[:, -1], index=BUCKETS)


def consistency_check(moves):
    """Does chaining one-month roll rates reproduce what happened from April to September?

    Same data on both sides, so this tests the method, not future accuracy.
    """
    con = sqlite3.connect(DB)
    m = pd.read_sql("SELECT client_id, month_no, months_late FROM monthly", con)
    con.close()
    w = m.pivot(index="client_id", columns="month_no", values="months_late")
    start = pd.cut(w[1], [-1, 0, 2, 3, 99], labels=BUCKETS)
    actual = (w[[2, 3, 4, 5, 6]] >= 4).any(axis=1).groupby(start, observed=False).mean()
    forecast = prob_reach_worst(roll_matrix(moves), 5)
    n = start.value_counts()
    return {b: {"accounts": int(n[b]), "forecast": forecast[b], "actual": actual[b]} for b in BUCKETS[:-1]}


def one_month_counts():
    """The status "1 month late" is almost unused before September: a coding change."""
    con = sqlite3.connect(DB)
    rows = con.execute("SELECT month, SUM(months_late = 1) FROM monthly GROUP BY month_no, month ORDER BY month_no").fetchall()
    con.close()
    return dict(rows)


def main():
    trend = run_sql("1_debt_groups_by_month.sql")
    moves = run_sql("2_roll_rates.sql")
    seg = run_sql("3_missed_rate_by_segment.sql")
    matrix = roll_matrix(moves)
    save_results("portfolio", {
        "trend": trend.to_dict("records"),
        "roll_matrix": matrix.to_dict("index"),
        "reach_4plus_12m": prob_reach_worst(matrix, 12).to_dict(),
        "consistency_5m": consistency_check(moves),
        "one_month_late_accounts": one_month_counts(),
        "segments": seg.to_dict("records"),
    })
    print("step 2:\n", trend.round(4).to_string(), "\n", matrix.round(3), "\n",
          prob_reach_worst(matrix, 12).round(4).to_dict(), "\n", consistency_check(moves), "\n", seg.round(3).to_string())


if __name__ == "__main__":
    main()

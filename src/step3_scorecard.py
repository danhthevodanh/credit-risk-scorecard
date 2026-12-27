"""Step 3: points-based scorecard for a missed payment next month.

Method: bin each variable, replace bins by weight of evidence (WOE), fit a
logistic regression, then scale to points. Higher score = lower risk.
"""
import sqlite3

import numpy as np
import pandas as pd
from optbinning import BinningProcess, Scorecard
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline

from common import DB, REPORTS, TARGET, save_results

SEED = 42
FEATURES = ["months_late_now", "times_late_prev5", "credit_limit", "paid_to_limit", "zero_payments"]
DEMOGRAPHIC = ["sex", "education", "marriage", "age"]  # left out on purpose, see README
BASE_SCORE, BASE_ODDS, PDO = 600, 4, 50  # 600 = 4 good clients per bad; +50 doubles the odds


def build_features():
    con = sqlite3.connect(DB)
    c = pd.read_sql("SELECT * FROM clients", con).set_index("client_id")
    m = pd.read_sql("SELECT * FROM monthly", con)
    con.close()
    late = m.pivot(index="client_id", columns="month_no", values="months_late")
    pay = m.pivot(index="client_id", columns="month_no", values="payment")
    x = pd.DataFrame({
        "months_late_now": late[6],
        "times_late_prev5": (late[[1, 2, 3, 4, 5]] > 0).sum(axis=1),
        "credit_limit": c["credit_limit"],
        "paid_to_limit": pay.sum(axis=1) / c["credit_limit"],
        "zero_payments": (pay == 0).sum(axis=1),
    })
    return x.join(c[DEMOGRAPHIC]), c[TARGET]


def make_binning(cols):
    fit = {v: {"monotonic_trend": "auto_asc_desc"} for v in cols}
    return BinningProcess(cols, max_n_bins=5, min_bin_size=0.03, binning_fit_params=fit)


def make_logit():
    return LogisticRegression(alpha=1e-6, max_iter=1000)  # effectively no penalty


def gini(y, p):
    return 2 * roc_auc_score(y, p) - 1


def ks(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    return float((tpr - fpr).max())


def psi(expected, actual, bins=10):
    # np.unique drops repeated edges: many clients share the same score
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    return float(((a - e) * np.log(a / e)).sum())


def bootstrap_gini(y, p, rounds=500):
    rng = np.random.default_rng(SEED)
    y, p = np.asarray(y), np.asarray(p)
    vals = []
    for _ in range(rounds):
        i = rng.integers(0, len(y), len(y))
        vals.append(gini(y[i], p[i]))
    return [float(v) for v in np.quantile(vals, [0.025, 0.975])]


def band_table(score, y, p):
    """Ten equal groups from riskiest to safest, with actual and predicted rates."""
    band = pd.qcut(score.rank(method="first"), 10, labels=range(1, 11)).astype(int)
    t = pd.DataFrame({"band": band, "score": score, "y": y, "p": p}).groupby("band").agg(
        clients=("y", "size"), min_score=("score", "min"), max_score=("score", "max"),
        missed=("y", "sum"), actual=("y", "mean"), predicted=("p", "mean")).reset_index()
    t["share_of_missed"] = t["missed"].cumsum() / t["missed"].sum()
    return t


def main():
    x, y = build_features()
    x_tr, x_te, y_tr, y_te = train_test_split(x, y, test_size=0.3, stratify=y, random_state=SEED)

    card = Scorecard(binning_process=make_binning(FEATURES), estimator=make_logit(),
                     scaling_method="pdo_odds", reverse_scorecard=False,
                     scaling_method_params={"pdo": PDO, "odds": BASE_ODDS, "scorecard_points": BASE_SCORE},
                     rounding=False)
    card.fit(x_tr[FEATURES], y_tr)
    p_tr = card.predict_proba(x_tr[FEATURES])[:, 1]
    p_te = card.predict_proba(x_te[FEATURES])[:, 1]
    s_tr = pd.Series(card.score(x_tr[FEATURES]), x_tr.index)
    s_te = pd.Series(card.score(x_te[FEATURES]), x_te.index)

    # Same split, two comparisons: adding demographics, and a more complex model.
    with_demo = make_pipeline(make_binning(FEATURES + DEMOGRAPHIC), make_logit()).fit(
        x_tr[FEATURES + DEMOGRAPHIC], y_tr)
    boost = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, max_iter=150, random_state=SEED)
    boost.fit(x_tr[FEATURES], y_tr)
    cv = cross_val_score(make_pipeline(make_binning(FEATURES), make_logit()), x_tr[FEATURES], y_tr,
                         scoring="roc_auc", cv=StratifiedKFold(5, shuffle=True, random_state=SEED))

    points = card.table(style="detailed")
    points = points[points["Count"] > 0][["Variable", "Bin", "Count", "Event rate", "WoE", "IV", "Points"]]
    points.to_csv(REPORTS / "scorecard_points.csv", index=False, float_format="%.4f")
    bands = band_table(s_te, y_te, p_te)
    bands.to_csv(REPORTS / "score_bands_test.csv", index=False, float_format="%.4f")

    on_time = (x_te["months_late_now"] == 0).to_numpy()
    out = {
        "train_clients": len(x_tr), "test_clients": len(x_te),
        "gini_train": gini(y_tr, p_tr), "gini_test": gini(y_te, p_te), "auc_test": roc_auc_score(y_te, p_te),
        "gini_test_ci95": bootstrap_gini(y_te, p_te), "gini_cv_folds": [2 * v - 1 for v in cv],
        "ks_test": ks(y_te, p_te), "psi_train_test": psi(s_tr, s_te),
        "predicted_rate_test": p_te.mean(), "actual_rate_test": y_te.mean(),
        "gini_with_demographics": gini(y_te, with_demo.predict_proba(x_te[FEATURES + DEMOGRAPHIC])[:, 1]),
        "gini_boosting": gini(y_te, boost.predict_proba(x_te[FEATURES])[:, 1]),
        "gini_on_time_only": gini(y_te[on_time], p_te[on_time]), "share_on_time": on_time.mean(),
        "gini_months_late_alone": gini(y_te, x_te["months_late_now"]),
        "coefficients": dict(zip(FEATURES, card.estimator_.coef_[0])),
        "iv": card.binning_process_.summary().set_index("name")["iv"].astype(float).to_dict(),
        "score_min": s_te.min(), "score_max": s_te.max(),
        "bands": bands.to_dict("records"),
    }
    save_results("scorecard", out)
    print("step 3:", {k: v for k, v in out.items() if k != "bands"})
    print(points.round(3).to_string(), "\n", bands.round(3).to_string())
    return card


if __name__ == "__main__":
    main()

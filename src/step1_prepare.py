"""Step 1: check the raw file, clean it and load two tables into SQLite.

clients : one row per client
monthly : one row per client per month (balance, payment, months late, debt group)
"""
import sqlite3

import pandas as pd

from common import DB, MONTHS, RAW, TARGET, save_results


def debt_group(months_late):
    """Map months late to a Vietnamese debt group, using 30 days per month.

    The data has whole months only, so days past due is an approximation:
    1-3 months = 30-90 days (group 2), 4-6 = 120-180 (group 3),
    7-12 = 210-360 (group 4), above that = group 5.
    """
    if months_late <= 0:
        return 1
    if months_late <= 3:
        return 2
    if months_late <= 6:
        return 3
    if months_late <= 12:
        return 4
    return 5


def load_clean():
    raw = pd.read_csv(RAW)
    assert raw.shape == (30000, 25) and raw.isna().sum().sum() == 0
    features = [c for c in raw.columns if c != "ID"]
    df = raw.drop_duplicates(subset=features).copy()
    # Codes 0, 5, 6 (education) and 0 (marriage) are undocumented: group as "other".
    checks = {
        "rows_raw": len(raw),
        "duplicates_removed": len(raw) - len(df),
        "undocumented_education": int(raw["EDUCATION"].isin([0, 5, 6]).sum()),
        "undocumented_marriage": int((raw["MARRIAGE"] == 0).sum()),
        "negative_balance_latest": int((raw["BILL_AMT1"] < 0).sum()),
        "clients": len(df),
        "missed_rate": df["default.payment.next.month"].mean(),
    }
    df["EDUCATION"] = df["EDUCATION"].replace({0: 4, 5: 4, 6: 4})
    df["MARRIAGE"] = df["MARRIAGE"].replace({0: 3})
    return df, checks


def to_tables(df):
    clients = df[["ID", "LIMIT_BAL", "SEX", "EDUCATION", "MARRIAGE", "AGE",
                  "default.payment.next.month"]].copy()
    clients.columns = ["client_id", "credit_limit", "sex", "education", "marriage", "age", TARGET]
    # In the source, suffix 1 (or PAY_0) is September and suffix 6 is April.
    parts = []
    for i, month in enumerate(MONTHS):
        n = 6 - i
        status = df["PAY_0" if n == 1 else f"PAY_{n}"]
        parts.append(pd.DataFrame({
            "client_id": df["ID"], "month_no": i + 1, "month": month,
            "balance": df[f"BILL_AMT{n}"], "payment": df[f"PAY_AMT{n}"],
            "months_late": status.clip(lower=0),  # -2, -1 and 0 all mean "not late"
        }))
    monthly = pd.concat(parts, ignore_index=True)
    monthly["debt_group"] = monthly["months_late"].map(debt_group)
    return clients, monthly


def main():
    df, checks = load_clean()
    clients, monthly = to_tables(df)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    clients.to_sql("clients", con, index=False)
    monthly.to_sql("monthly", con, index=False)
    con.execute("CREATE UNIQUE INDEX ix ON monthly(client_id, month_no)")
    con.commit()
    con.close()
    save_results("data", checks)
    print("step 1:", checks)


if __name__ == "__main__":
    main()

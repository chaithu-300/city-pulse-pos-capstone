"""Silver layer: enrich the cleaned receipts with sales, calendar and bucket features.

Reads  data/bronze_data.csv
Writes data/silver_data.csv
"""

from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_DIR / "data" / "bronze_data.csv"
OUTPUT_PATH = PROJECT_DIR / "data" / "silver_data.csv"

PROMO_TIERS = ["0% (Full Price)", "1%–10% (Low)", "11%–20% (Medium)", ">20% (Deep)"]
SPEED_BUCKETS = ["<=30s", "31-60s", "61-120s", ">120s"]
MONEY_COLUMNS = ["Unit_Price", "Gross_Sales", "Net_Sales", "Promo_Amount", "Sales_Lost"]


def enrich(df):
    # 1. Sales features. Rounded as they are made, so Gross - Promo = Net on every receipt.
    df["Gross_Sales"] = (df["Units_Sold"] * df["Unit_Price"]).round(2)
    df["Net_Sales"] = (df["Gross_Sales"] * (1 - df["Promo_Discount"])).round(2)
    df["Promo_Amount"] = df["Gross_Sales"] - df["Net_Sales"]

    # 2. Calendar features.
    df["Txn_Month"] = df["Txn_Date"].dt.strftime("%Y-%m")
    df["Txn_DayOfWeek"] = df["Txn_Date"].dt.day_name()
    df["Is_Weekend"] = df["Txn_DayOfWeek"].isin(["Saturday", "Sunday"])

    # 3. Promo tier. Each bin includes its upper edge, so exactly 10% is Low.
    df["Promo_Tier"] = pd.cut(
        df["Promo_Discount"], bins=[-np.inf, 0, 0.10, 0.20, np.inf], labels=PROMO_TIERS
    )

    # 4. Checkout speed bucket.
    df["Checkout_Speed_Bucket"] = pd.cut(
        df["Checkout_Seconds"], bins=[-np.inf, 30, 60, 120, np.inf], labels=SPEED_BUCKETS
    )

    # 5. Terminal flag.
    df["Is_Mobile_POS"] = df["Register_ID"] == "MOBILE-POS"

    # 6. Sales lost to refunds and voids.
    is_lost = df["Receipt_Status"].isin(["Refunded", "Voided"])
    df["Sales_Lost"] = df["Gross_Sales"].where(is_lost, 0.0)

    # 7. Round all monetary columns.
    df[MONEY_COLUMNS] = df[MONEY_COLUMNS].round(2)
    return df


def main():
    df = enrich(pd.read_csv(INPUT_PATH, parse_dates=["Txn_Date"]))

    nulls = df.isna().sum()
    assert nulls.sum() == 0, f"Null values remain:\n{nulls[nulls > 0]}"

    df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    print("SILVER LAYER: ENRICHMENT")
    print(f"Shape: {df.shape[0]:,} rows x {df.shape[1]} columns, 0 null values")
    print("Columns:")
    for number, column in enumerate(df.columns, start=1):
        print(f"  {number:>2}. {column}")
    print(f"Saved {OUTPUT_PATH.relative_to(PROJECT_DIR).as_posix()}")


if __name__ == "__main__":
    main()

"""Enrich Bronze City Pulse POS receipts into the Silver layer."""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_DIR / "data" / "bronze_data.csv"
OUTPUT_PATH = PROJECT_DIR / "data" / "silver_data.csv"
MONEY_COLUMNS = ("Unit_Price", "Gross_Sales", "Net_Sales", "Promo_Amount", "Sales_Lost")


def enrich_data(input_path: Path = INPUT_PATH) -> pd.DataFrame:
    """Add sales, calendar, promotion, terminal, and loss features."""
    df = pd.read_csv(input_path, parse_dates=["Txn_Date"])

    df["Gross_Sales"] = df["Units_Sold"] * df["Unit_Price"]
    df["Net_Sales"] = df["Gross_Sales"] * (1 - df["Promo_Discount"])
    df["Promo_Amount"] = df["Gross_Sales"] - df["Net_Sales"]

    df["Txn_Month"] = df["Txn_Date"].dt.strftime("%Y-%m")
    df["Txn_DayOfWeek"] = df["Txn_Date"].dt.day_name()
    df["Is_Weekend"] = df["Txn_Date"].dt.day_of_week.ge(5)

    discount = df["Promo_Discount"]
    df["Promo_Tier"] = np.select(
        [discount.eq(0), discount.le(0.10), discount.le(0.20)],
        ["0% (Full Price)", "1%–10% (Low)", "11%–20% (Medium)"],
        default=">20% (Deep)",
    )
    seconds = df["Checkout_Seconds"]
    df["Checkout_Speed_Bucket"] = np.select(
        [seconds.le(30), seconds.le(60), seconds.le(120)],
        ["<=30s", "31-60s", "61-120s"],
        default=">120s",
    )
    df["Is_Mobile_POS"] = df["Register_ID"].eq("MOBILE-POS")
    df["Sales_Lost"] = np.where(
        df["Receipt_Status"].isin(("Refunded", "Voided")), df["Gross_Sales"], 0.0
    )

    for column in MONEY_COLUMNS:
        df[column] = df[column].round(2)
    nulls = df.isna().sum()
    assert not nulls.any(), f"Null values remain after enrichment:\n{nulls[nulls > 0]}"
    return df


def main() -> None:
    silver = enrich_data()
    silver.to_csv(OUTPUT_PATH, index=False)
    print("Silver data columns:")
    print(", ".join(silver.columns))
    print(f"Shape: {silver.shape}")
    print(f"Output: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

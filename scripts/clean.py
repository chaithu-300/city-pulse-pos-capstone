"""Clean City Pulse POS receipt data and export the cleaned dataset."""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_DIR / "data" / "raw_data.csv"
OUTPUT_PATH = PROJECT_DIR / "data" / "cleaned_pos_data.csv"


def clean_data(input_path: Path = INPUT_PATH) -> tuple[pd.DataFrame, dict[str, int]]:
    """Load, clean, validate, and return receipts with a row-count audit."""
    df = pd.read_csv(input_path)
    raw_rows = len(df)

    # 1. Remove identical rows, retaining the earliest occurrence.
    df = df.drop_duplicates().copy()
    after_exact_dedup = len(df)

    # 2. Trim text and normalize categorical values.
    string_columns = df.select_dtypes(include=["object", "string"]).columns
    for column in string_columns:
        df[column] = df[column].str.strip()

    for column in ("Shift_Name", "Department", "Receipt_Status"):
        df[column] = df[column].str.title()

    tender_map = {
        "cc": "Credit Card",
        "credit card": "Credit Card",
        "dc": "Debit Card",
        "debit card": "Debit Card",
        "wallet": "Store Wallet",
        "store wallet": "Store Wallet",
        "upi": "UPI",
        "cash": "Cash",
    }
    df["Tender_Type"] = (
        df["Tender_Type"].str.casefold().map(tender_map).fillna("Unknown")
    )

    # 3. Normalize known city spellings, case, and whitespace variants.
    city_map = {
        "mumbai": "Mumbai",
        "mumabi": "Mumbai",
        "pune": "Pune",
        "bengaluru": "Bengaluru",
        "bangalore": "Bengaluru",
        "delhi": "Delhi",
        "new delhi": "Delhi",
        "hyderabad": "Hyderabad",
        "hyd": "Hyderabad",
    }
    df["Store_City"] = df["Store_City"].str.casefold().map(city_map)

    # 4. Parse the specified mixed date formats and discard invalid/missing dates.
    df["Txn_Date"] = pd.to_datetime(
        df["Txn_Date"], format="mixed", dayfirst=True, errors="coerce"
    )
    invalid_date_rows = int(df["Txn_Date"].isna().sum())
    df = df.loc[df["Txn_Date"].notna()].copy()

    # 5. Sanitize quantities, prices, and checkout durations.
    df["Units_Sold"] = (
        df["Units_Sold"].str.casefold().replace({"two": "2", "three": "3"})
    )
    df["Units_Sold"] = pd.to_numeric(df["Units_Sold"], errors="coerce")
    df["Unit_Price"] = pd.to_numeric(
        df["Unit_Price"].str.replace(r"[$,]", "", regex=True), errors="coerce"
    )
    df["Checkout_Seconds"] = pd.to_numeric(
        df["Checkout_Seconds"].str.replace(r"\s*sec\s*$", "", case=False, regex=True),
        errors="coerce",
    )

    # 6. Normalize discounts to decimals and reset invalid bounds to zero.
    discount_text = df["Promo_Discount"].astype("string").str.strip()
    percent_mask = discount_text.str.endswith("%", na=False)
    discount_values = pd.to_numeric(
        discount_text.str.replace("%", "", regex=False), errors="coerce"
    )
    discount_values.loc[percent_mask] = discount_values.loc[percent_mask] / 100
    whole_number_mask = (~percent_mask) & (discount_values >= 1)
    discount_values.loc[whole_number_mask] = discount_values.loc[whole_number_mask] / 100
    df["Promo_Discount"] = discount_values.fillna(0.0)
    invalid_discount_mask = (df["Promo_Discount"] < 0) | (df["Promo_Discount"] > 0.80)
    df.loc[invalid_discount_mask, "Promo_Discount"] = 0.0

    # 7. Apply domain-based fills and SKU-median unit-price imputation.
    region_by_city = {
        "Mumbai": "West",
        "Pune": "West",
        "Bengaluru": "South",
        "Hyderabad": "South",
        "Delhi": "North",
    }
    df["Store_Region"] = df["Store_Region"].fillna(df["Store_City"].map(region_by_city))
    df["Register_ID"] = df["Register_ID"].fillna("MOBILE-POS")
    df["Shift_Name"] = df["Shift_Name"].fillna("Afternoon")
    df.loc[df["Unit_Price"] <= 0, "Unit_Price"] = np.nan
    sku_medians = df.groupby("Item_SKU")["Unit_Price"].transform("median")
    df["Unit_Price"] = df["Unit_Price"].fillna(sku_medians)

    # 8. Remove invalid quantities, then impute negative/missing checkout times.
    invalid_units_mask = (df["Units_Sold"] <= 0) | (df["Units_Sold"] > 100) | df["Units_Sold"].isna()
    invalid_unit_rows = int(invalid_units_mask.sum())
    df = df.loc[~invalid_units_mask].copy()
    df["Units_Sold"] = df["Units_Sold"].astype(int)
    df.loc[df["Checkout_Seconds"] < 0, "Checkout_Seconds"] = np.nan
    checkout_median = df["Checkout_Seconds"].median()
    df["Checkout_Seconds"] = df["Checkout_Seconds"].fillna(checkout_median).astype(int)

    # 9. Validate ratings and fill from the department median.
    df["Cashier_Rating"] = pd.to_numeric(df["Cashier_Rating"], errors="coerce")
    invalid_rating_mask = (df["Cashier_Rating"] < 1.0) | (df["Cashier_Rating"] > 5.0)
    df.loc[invalid_rating_mask, "Cashier_Rating"] = np.nan
    department_medians = df.groupby("Department")["Cashier_Rating"].transform("median")
    df["Cashier_Rating"] = df["Cashier_Rating"].fillna(department_medians).round(1)

    # Keep the earliest surviving occurrence of each receipt ID. Date and unit
    # rejection has already occurred, so an invalid earlier duplicate cannot
    # displace a later usable receipt. Stable order is preserved throughout.
    rows_before_receipt_dedup = len(df)
    df = df.drop_duplicates(subset="Receipt_ID", keep="first").copy()
    duplicate_receipt_rows = rows_before_receipt_dedup - len(df)

    # 10. Derive sales and calendar features, assert completeness, and audit.
    df["Gross_Sales"] = df["Units_Sold"] * df["Unit_Price"]
    df["Net_Sales"] = df["Gross_Sales"] * (1 - df["Promo_Discount"])
    df["Txn_Month"] = df["Txn_Date"].dt.strftime("%Y-%m")
    df["Txn_DayOfWeek"] = df["Txn_Date"].dt.day_name()

    null_counts = df.isna().sum()
    assert not null_counts.any(), f"Null values remain after cleaning:\n{null_counts[null_counts > 0]}"

    audit = {
        "raw_rows": raw_rows,
        "exact_duplicate_rows_removed": raw_rows - after_exact_dedup,
        "invalid_or_missing_dates_removed": invalid_date_rows,
        "invalid_units_removed": invalid_unit_rows,
        "duplicate_receipt_rows_removed": duplicate_receipt_rows,
        "cleaned_rows": len(df),
    }
    return df.reset_index(drop=True), audit


def main() -> None:
    cleaned, audit = clean_data()
    cleaned.to_csv(OUTPUT_PATH, index=False)

    print("City Pulse POS cleaning row audit")
    for label, count in audit.items():
        print(f"{label.replace('_', ' ').title()}: {count:,}")
    print(f"Output: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

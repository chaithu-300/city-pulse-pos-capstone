"""Clean raw City Pulse POS receipts into the Bronze layer."""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_DIR / "data" / "raw_data.csv"
OUTPUT_PATH = PROJECT_DIR / "data" / "bronze_data.csv"


def clean_data(input_path: Path = INPUT_PATH) -> tuple[pd.DataFrame, dict[str, int]]:
    """Load and clean receipts, returning the data and a row-count audit."""
    df = pd.read_csv(input_path)
    audit = {"raw_rows": len(df)}

    df = df.drop_duplicates().copy()
    audit["after_exact_duplicate_removal"] = len(df)

    # Normalize whitespace and categorical spelling before applying rules.
    string_columns = df.select_dtypes(include=["object", "string"]).columns
    for column in string_columns:
        df[column] = df[column].astype("string").str.strip()
    for column in ("Shift_Name", "Department", "Receipt_Status"):
        df[column] = df[column].str.title()

    tender_map = {
        "cc": "Credit Card", "credit card": "Credit Card",
        "dc": "Debit Card", "debit card": "Debit Card",
        "wallet": "Store Wallet", "store wallet": "Store Wallet",
        "upi": "UPI", "cash": "Cash",
    }
    df["Tender_Type"] = (
        df["Tender_Type"].str.casefold().map(tender_map).fillna("Unknown")
    )
    city_map = {
        "mumbai": "Mumbai", "mumabi": "Mumbai", "pune": "Pune",
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
        "delhi": "Delhi", "new delhi": "Delhi",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    df["Store_City"] = df["Store_City"].str.casefold().map(city_map)
    audit["after_text_standardization"] = len(df)

    df["Txn_Date"] = pd.to_datetime(
        df["Txn_Date"], format="mixed", dayfirst=True, errors="coerce"
    )
    invalid_dates = int(df["Txn_Date"].isna().sum())
    df = df.loc[df["Txn_Date"].notna()].copy()
    audit["invalid_dates_removed"] = invalid_dates
    audit["after_invalid_date_removal"] = len(df)

    df["Units_Sold"] = df["Units_Sold"].astype("string").str.casefold().replace(
        {"two": "2", "three": "3"}
    )
    df["Units_Sold"] = pd.to_numeric(df["Units_Sold"], errors="coerce")
    df["Unit_Price"] = pd.to_numeric(
        df["Unit_Price"].astype("string").str.replace(r"[$,]", "", regex=True),
        errors="coerce",
    )
    df["Checkout_Seconds"] = pd.to_numeric(
        df["Checkout_Seconds"].astype("string").str.replace(
            r"\s*sec\s*$", "", case=False, regex=True
        ), errors="coerce",
    )
    discount_text = df["Promo_Discount"].astype("string").str.strip()
    percent_mask = discount_text.str.endswith("%", na=False)
    discounts = pd.to_numeric(discount_text.str.replace("%", "", regex=False), errors="coerce")
    discounts.loc[percent_mask] = discounts.loc[percent_mask] / 100
    whole_mask = (~percent_mask) & discounts.ge(1)
    discounts.loc[whole_mask] = discounts.loc[whole_mask] / 100
    df["Promo_Discount"] = discounts.fillna(0.0)
    invalid_discounts = ~df["Promo_Discount"].between(0, 0.80)
    df.loc[invalid_discounts, "Promo_Discount"] = 0.0
    audit["after_numeric_and_discount_cleanup"] = len(df)

    region_by_city = {
        "Mumbai": "West", "Pune": "West", "Bengaluru": "South",
        "Hyderabad": "South", "Delhi": "North",
    }
    df["Store_Region"] = df["Store_Region"].fillna(df["Store_City"].map(region_by_city))
    df["Register_ID"] = df["Register_ID"].fillna("MOBILE-POS")
    df["Shift_Name"] = df["Shift_Name"].fillna("Afternoon")
    df.loc[df["Unit_Price"] <= 0, "Unit_Price"] = np.nan
    sku_medians = df.groupby("Item_SKU")["Unit_Price"].transform("median")
    df["Unit_Price"] = df["Unit_Price"].fillna(sku_medians)
    audit["after_domain_driven_imputation"] = len(df)

    invalid_units = df["Units_Sold"].isna() | df["Units_Sold"].le(0) | df["Units_Sold"].gt(100)
    audit["invalid_units_removed"] = int(invalid_units.sum())
    df = df.loc[~invalid_units].copy()
    df["Units_Sold"] = df["Units_Sold"].astype(int)
    df.loc[df["Checkout_Seconds"] < 0, "Checkout_Seconds"] = np.nan
    df["Checkout_Seconds"] = df["Checkout_Seconds"].fillna(df["Checkout_Seconds"].median()).astype(int)
    audit["after_units_and_checkout_cleanup"] = len(df)

    df["Cashier_Rating"] = pd.to_numeric(df["Cashier_Rating"], errors="coerce")
    df.loc[~df["Cashier_Rating"].between(1.0, 5.0), "Cashier_Rating"] = np.nan
    dept_medians = df.groupby("Department")["Cashier_Rating"].transform("median")
    df["Cashier_Rating"] = df["Cashier_Rating"].fillna(dept_medians)
    df["Cashier_Rating"] = df["Cashier_Rating"].round(1)
    audit["after_rating_validation_and_imputation"] = len(df)

    before_receipt_dedup = len(df)
    df = df.drop_duplicates(subset="Receipt_ID", keep="first").copy()
    audit["duplicate_receipt_ids_removed"] = before_receipt_dedup - len(df)
    audit["after_receipt_deduplication"] = len(df)

    nulls = df.isna().sum()
    assert not nulls.any(), f"Null values remain after cleaning:\n{nulls[nulls > 0]}"
    audit["cleaned_rows"] = len(df)
    return df.reset_index(drop=True), audit


def main() -> None:
    bronze, audit = clean_data()
    bronze.to_csv(OUTPUT_PATH, index=False)
    print("City Pulse POS Bronze row audit")
    for step, count in audit.items():
        print(f"{step.replace('_', ' ').title()}: {count:,}")
    print(f"Output: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

from pathlib import Path
import numpy as np
import pandas as pd


RAW_PATH = Path("data/raw_data.csv")
CLEAN_PATH = Path("data/cleaned_pos_data.csv")


def parse_promo_discount(value) -> float:
    """Normalize promo discounts to decimals in [0.0, 0.80]."""
    if pd.isna(value):
        return 0.0

    text = str(value).strip()
    if not text:
        return 0.0

    is_percent = text.endswith("%")
    if is_percent:
        text = text.rstrip("%").strip()

    try:
        num = float(text)
    except ValueError:
        return 0.0

    if is_percent or num > 1.0:
        num = num / 100.0

    if num < 0.0 or num > 0.80:
        return 0.0

    return round(num, 4)


def clean_pos_data(raw_path: Path = RAW_PATH, clean_path: Path = CLEAN_PATH) -> pd.DataFrame:
    df = pd.read_csv(raw_path)
    initial_rows = len(df)

    # 1. Strip whitespace across all string/object columns first so deduplication catches padded values
    str_cols = df.select_dtypes(include=["object", "string"]).columns
    for col in str_cols:
        df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)
        df[col] = df[col].replace({"": np.nan, "nan": np.nan, "None": np.nan})

    # 1. Receipt Deduplication
    df = df.drop_duplicates()
    after_exact_dedup = len(df)

    df = df.dropna(subset=["Receipt_ID"])
    df = df.drop_duplicates(subset=["Receipt_ID"], keep="first")
    after_id_dedup = len(df)

    # 2. Whitespace & Text Standardization
    for col in ["Shift_Name", "Department", "Receipt_Status"]:
        df[col] = df[col].apply(lambda x: x.title() if isinstance(x, str) else x)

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
        df["Tender_Type"]
        .str.lower()
        .map(tender_map)
        .fillna("Unknown")
    )

    # 3. Store City Normalization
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
    df["Store_City"] = df["Store_City"].str.lower().map(city_map)
    df = df.dropna(subset=["Store_City"])

    # 4. Multi-Format Date Parsing
    df["Txn_Date"] = pd.to_datetime(
        df["Txn_Date"], format="mixed", dayfirst=True, errors="coerce"
    )
    df = df.dropna(subset=["Txn_Date"])
    after_date_filter = len(df)

    # 5. Numeric String Sanitization
    text_num_map = {"two": "2", "three": "3"}
    df["Units_Sold"] = (
        df["Units_Sold"]
        .astype(str)
        .str.strip()
        .str.lower()
        .replace(text_num_map)
    )
    df["Units_Sold"] = pd.to_numeric(df["Units_Sold"], errors="coerce")

    df["Unit_Price"] = (
        df["Unit_Price"]
        .astype(str)
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    df["Unit_Price"] = pd.to_numeric(df["Unit_Price"], errors="coerce")

    df["Checkout_Seconds"] = (
        df["Checkout_Seconds"]
        .astype(str)
        .str.replace("sec", "", case=False, regex=False)
        .str.strip()
    )
    df["Checkout_Seconds"] = pd.to_numeric(df["Checkout_Seconds"], errors="coerce")

    # 6. Promo Discount Normalization
    df["Promo_Discount"] = df["Promo_Discount"].apply(parse_promo_discount)

    # 7. Domain-Driven Imputation
    region_map = {
        "Mumbai": "West",
        "Pune": "West",
        "Bengaluru": "South",
        "Hyderabad": "South",
        "Delhi": "North",
    }
    df["Store_Region"] = df["Store_Region"].fillna(df["Store_City"].map(region_map))
    df["Register_ID"] = df["Register_ID"].fillna("MOBILE-POS")
    df["Shift_Name"] = df["Shift_Name"].fillna("Afternoon")

    df.loc[df["Unit_Price"] <= 0, "Unit_Price"] = np.nan
    sku_median_price = df.groupby("Item_SKU")["Unit_Price"].transform("median")
    df["Unit_Price"] = df["Unit_Price"].fillna(sku_median_price)
    df["Unit_Price"] = df["Unit_Price"].fillna(df["Unit_Price"].median()).round(2)

    # 8. Units & Checkout Duration Outlier Filtering
    df = df[(df["Units_Sold"] > 0) & (df["Units_Sold"] <= 100)].copy()
    df["Units_Sold"] = df["Units_Sold"].astype(int)
    after_units_filter = len(df)

    df.loc[df["Checkout_Seconds"] < 0, "Checkout_Seconds"] = np.nan
    median_checkout = df["Checkout_Seconds"].median()
    df["Checkout_Seconds"] = df["Checkout_Seconds"].fillna(median_checkout).round().astype(int)

    # 9. Cashier Rating Validation & Imputation
    df["Cashier_Rating"] = pd.to_numeric(df["Cashier_Rating"], errors="coerce")
    df.loc[(df["Cashier_Rating"] < 1.0) | (df["Cashier_Rating"] > 5.0), "Cashier_Rating"] = np.nan
    dept_median_rating = df.groupby("Department")["Cashier_Rating"].transform("median")
    df["Cashier_Rating"] = df["Cashier_Rating"].fillna(dept_median_rating)
    df["Cashier_Rating"] = df["Cashier_Rating"].fillna(df["Cashier_Rating"].median()).round(1)

    # 10. Feature Engineering & Export
    df["Gross_Sales"] = (df["Units_Sold"] * df["Unit_Price"]).round(2)
    df["Net_Sales"] = (df["Gross_Sales"] * (1.0 - df["Promo_Discount"])).round(2)
    df["Txn_Month"] = df["Txn_Date"].dt.strftime("%Y-%m")
    df["Txn_DayOfWeek"] = df["Txn_Date"].dt.day_name()

    # Final validation
    remaining_nulls = int(df.isna().sum().sum())
    assert remaining_nulls == 0, f"Cleaning failed: {remaining_nulls} nulls remain:\n{df.isna().sum()}"

    clean_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(clean_path, index=False)

    # Row-audit summary
    print("=== City Pulse POS — Data Cleaning Audit ===")
    print(f"Raw rows loaded:              {initial_rows}")
    print(f"After exact deduplication:    {after_exact_dedup} (dropped {initial_rows - after_exact_dedup})")
    print(f"After Receipt_ID dedup:       {after_id_dedup} (dropped {after_exact_dedup - after_id_dedup})")
    print(f"After invalid date removal:   {after_date_filter} (dropped {after_id_dedup - after_date_filter})")
    print(f"After Units_Sold filtering:   {after_units_filter} (dropped {after_date_filter - after_units_filter})")
    print(f"Remaining nulls:              {remaining_nulls}")
    print(f"Cleaned dataset exported to:  {clean_path}")

    return df


if __name__ == "__main__":
    clean_pos_data()
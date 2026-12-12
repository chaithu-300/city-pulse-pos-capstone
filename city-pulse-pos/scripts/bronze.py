"""Bronze layer: clean the raw POS receipts."""

from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_DIR / "data" / "raw_data.csv"
OUTPUT_PATH = PROJECT_DIR / "data" / "bronze_data.csv"

TENDER_MAP = {
    "cc": "Credit Card", "credit card": "Credit Card",
    "dc": "Debit Card", "debit card": "Debit Card",
    "wallet": "Store Wallet", "store wallet": "Store Wallet",
    "upi": "UPI", "cash": "Cash",
}
CITY_MAP = {
    "mumbai": "Mumbai", "mumabi": "Mumbai",
    "pune": "Pune",
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "delhi": "Delhi", "new delhi": "Delhi",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
REGION_MAP = {
    "Mumbai": "West", "Pune": "West",
    "Bengaluru": "South", "Hyderabad": "South",
    "Delhi": "North",
}
NUMBER_WORDS = {"two": "2", "three": "3"}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%b %d, %Y", "%Y/%m/%d")


def map_values(series, mapping):
    """Map spellings to standard names and stop if one is unknown."""
    mapped = series.str.lower().map(mapping)
    unknown = series[mapped.isna() & series.notna()].unique()
    if len(unknown):
        raise ValueError(f"{series.name}: unknown values {list(unknown)}")
    return mapped


def drop_exact_duplicates(df):
    """1a. Remove rows that are exact copies."""
    return df.drop_duplicates().copy()


def drop_duplicate_receipts(df):
    """1b. Keep the first valid row for each receipt ID."""
    return df.drop_duplicates(subset="Receipt_ID", keep="first").copy()


def standardize_text(df):
    """2. Trim spaces, fix casing and standardize tender names."""
    for column in df.columns:
        df[column] = df[column].str.strip()
    for column in ("Shift_Name", "Department", "Receipt_Status"):
        df[column] = df[column].str.title()
    df["Tender_Type"] = map_values(df["Tender_Type"], TENDER_MAP).fillna("Unknown")
    return df


def normalize_cities(df):
    """3. Map all city spellings to 5 city names."""
    df["Store_City"] = map_values(df["Store_City"], CITY_MAP)
    return df


def parse_dates(df):
    """4. Read each date format separately and drop invalid dates."""
    text = df["Txn_Date"]
    parsed = pd.to_datetime(text, format=DATE_FORMATS[0], errors="coerce")
    for date_format in DATE_FORMATS[1:]:
        parsed = parsed.fillna(pd.to_datetime(text, format=date_format, errors="coerce"))
    df["Txn_Date"] = parsed
    return df.dropna(subset=["Txn_Date"]).copy()


def sanitize_numbers(df):
    """5. Turn text like 'two', '$35.72' and '20 sec' into numbers."""
    units = df["Units_Sold"].str.lower().replace(NUMBER_WORDS)
    price = df["Unit_Price"].str.replace(r"[$,]", "", regex=True)
    seconds = df["Checkout_Seconds"].str.replace(r"\s*sec$", "", regex=True)
    df["Units_Sold"] = pd.to_numeric(units, errors="coerce")
    df["Unit_Price"] = pd.to_numeric(price, errors="coerce")
    df["Checkout_Seconds"] = pd.to_numeric(seconds, errors="coerce")
    return df


def normalize_discounts(df):
    """6. Turn discounts into decimals and set invalid ones to 0."""
    text = df["Promo_Discount"]
    value = pd.to_numeric(text.str.replace("%", "", regex=False), errors="coerce")
    is_percentage = text.str.endswith("%", na=False) | (value >= 1)
    value = value.mask(is_percentage, value / 100)
    df["Promo_Discount"] = value.where(value.between(0, 0.80), 0.0).round(4)
    return df


def impute_missing(df):
    """7. Fill missing region, register, shift and price."""
    df["Store_Region"] = df["Store_Region"].fillna(df["Store_City"].map(REGION_MAP))
    df["Register_ID"] = df["Register_ID"].fillna("MOBILE-POS")
    df["Shift_Name"] = df["Shift_Name"].fillna("Afternoon")
    price = df["Unit_Price"].where(df["Unit_Price"] > 0)
    sku_median = price.groupby(df["Item_SKU"]).transform("median")
    df["Unit_Price"] = price.fillna(sku_median).round(2)
    return df


def filter_units(df):
    """8a. Keep only rows with 1 to 100 units."""
    df = df[df["Units_Sold"].between(1, 100)].copy()
    df["Units_Sold"] = df["Units_Sold"].astype(int)
    return df


def fix_checkout_seconds(df):
    """8b. Replace negative or missing checkout times with the median."""
    seconds = df["Checkout_Seconds"].where(df["Checkout_Seconds"] >= 0)
    df["Checkout_Seconds"] = seconds.fillna(seconds.median()).round().astype(int)
    return df


def clean_ratings(df):
    """9. Replace invalid or missing ratings with the department median."""
    rating = pd.to_numeric(df["Cashier_Rating"], errors="coerce")
    rating = rating.where(rating.between(1.0, 5.0))
    department_median = rating.groupby(df["Department"]).transform("median")
    df["Cashier_Rating"] = rating.fillna(department_median).round(1)
    return df


def verify(df):
    """10. Stop if any null or duplicate receipt remains."""
    nulls = df.isna().sum()
    assert nulls.sum() == 0, f"Null values remain:\n{nulls[nulls > 0]}"
    assert df["Receipt_ID"].is_unique, "Duplicate Receipt_ID values remain"


STEPS = (
    ("1a. Drop exact duplicate rows", drop_exact_duplicates),
    ("2.  Standardize text and tender types", standardize_text),
    ("3.  Normalize store cities", normalize_cities),
    ("4.  Parse dates, drop invalid", parse_dates),
    ("5.  Convert numeric strings", sanitize_numbers),
    ("6.  Normalize promo discounts", normalize_discounts),
    ("7.  Impute missing values", impute_missing),
    ("8a. Drop invalid units", filter_units),
    ("1b. Keep first valid row per Receipt_ID", drop_duplicate_receipts),
    ("8b. Fix checkout seconds", fix_checkout_seconds),
    ("9.  Validate and impute ratings", clean_ratings),
)


def main():
    """Run every step, print the row audit and save the file."""
    df = pd.read_csv(INPUT_PATH, dtype=str)

    print("BRONZE LAYER: ROW AUDIT")
    print(f"{'Step':<42}{'Before':>8}{'After':>8}{'Dropped':>9}")
    for label, step in STEPS:
        before = len(df)
        df = step(df)
        print(f"{label:<42}{before:>8,}{len(df):>8,}{before - len(df):>9,}")

    verify(df)
    df.to_csv(OUTPUT_PATH, index=False)
    print(f"\n10. Verified: 0 null values, {len(df):,} unique receipts")
    print(f"Saved {OUTPUT_PATH.relative_to(PROJECT_DIR).as_posix()}")


if __name__ == "__main__":
    main()

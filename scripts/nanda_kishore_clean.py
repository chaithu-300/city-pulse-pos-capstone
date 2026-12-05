"""Part 1 of 4 - K. Nanda Kishore Raju - cleaning steps 1 to 3.

1. Remove duplicates   drop exact copies, then repeated Transaction IDs (1,235 -> 1,200 rows)
2. Standardize text    trim spaces, fix casing, map payment names and segments
3. Normalize cities    19 spellings become 5 city names

Input : the raw table, every column read as text:  pd.read_csv("data/raw_data.csv", dtype=str)
Output: 1,200 rows with clean text and 5 city names. Part 2 (Chaitanya) continues from here.
Written for the Retail dataset's column names; the complete cleaner for this repo's POS data is scripts/clean.py.
"""
import pandas as pd

CITY_MAP = {
    "mumbai": "Mumbai", "mumabi": "Mumbai",
    "pune": "Pune",
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru",
    "delhi": "Delhi", "new delhi": "Delhi",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
PAYMENT_MAP = {
    "cc": "Credit Card", "credit card": "Credit Card",
    "dc": "Debit Card", "debit card": "Debit Card",
    "wallet": "Digital Wallet", "digital wallet": "Digital Wallet",
    "upi": "UPI", "cash": "Cash",
}
SEGMENT_MAP = {"vip": "VIP", "loyalty": "Loyalty", "regular": "Regular", "new": "New"}


def map_values(series, mapping, name):
    """Lower-case, map to canonical names, and refuse to silently lose an unknown value."""
    mapped = series.str.lower().map(mapping)
    unknown = mapped.isna() & series.notna()
    if unknown.any():
        raise ValueError(f"{name}: unmapped values {series[unknown].unique()[:5]}")
    return mapped


# 1. Deduplication
def remove_duplicates(df):
    """Drop exact duplicate rows, then keep the first row for every repeated Transaction_ID."""
    df = df.drop_duplicates()
    return df.drop_duplicates(subset="Transaction_ID", keep="first")


# 2. Whitespace and text standardization
def standardize_text(df):
    """Trim spaces everywhere, fix casing, and map payment abbreviations."""
    for col in df.columns:
        df[col] = df[col].str.strip()
    df["Customer_Segment"] = map_values(df["Customer_Segment"], SEGMENT_MAP, "Customer_Segment")
    df["Product_Category"] = df["Product_Category"].str.title()
    df["Order_Status"] = df["Order_Status"].str.title()
    df["Payment_Method"] = map_values(df["Payment_Method"], PAYMENT_MAP, "Payment_Method").fillna("Unknown")
    return df


# 3. Store city normalization
def normalize_cities(df):
    """19 spellings become the 5 canonical city names."""
    df["Store_City"] = map_values(df["Store_City"], CITY_MAP, "Store_City")
    return df

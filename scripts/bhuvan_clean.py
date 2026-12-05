"""Part 3 of 4 - Bhuvan - cleaning steps 6 and 7.

6. Fix discounts         "15%" and 10 become 0.15 and 0.10; invalid values become 0
7. Fill missing values   zone from city, GUEST and Regular defaults, median price per SKU

Input : the table from Part 2 (1,153 rows).
Output: the same 1,153 rows, with no gaps left in zone, customer, segment, price or discount. Part 4 (Sanghavi) continues from here.
Written for the Retail dataset's column names; the complete cleaner for this repo's POS data is scripts/clean.py.
"""
import pandas as pd

ZONE_MAP = {"Mumbai": "West", "Pune": "West", "Bengaluru": "South", "Hyderabad": "South", "Delhi": "North"}


# 6. Discount normalization
def normalize_discount(df):
    """'15%' -> 0.15, 10 -> 0.10, nulls and anything outside 0..0.80 -> 0.0."""
    text = df["Discount_Pct"]
    is_percent = text.str.endswith("%").fillna(False).astype(bool)
    value = pd.to_numeric(text.str.replace("%", "", regex=False), errors="coerce")
    value = value.where(~is_percent, value / 100)               # '15%'  -> 0.15
    value = value.where(~(~is_percent & (value > 1)), value / 100)  # 10    -> 0.10, 150 -> 1.5 (invalid below)
    value = value.where(value.between(0, 0.80))                 # invalid -> NaN
    df["Discount_Pct"] = value.fillna(0.0)
    return df


# 7. Domain-driven imputation
def impute_missing(df):
    """Zone from city, guest/regular defaults, and the median price of the same SKU for bad prices."""
    df["Store_Zone"] = df["Store_Zone"].fillna(df["Store_City"].map(ZONE_MAP))
    df["Customer_ID"] = df["Customer_ID"].fillna("GUEST")
    df["Customer_Segment"] = df["Customer_Segment"].fillna("Regular")
    price = df["Unit_Price"].where(df["Unit_Price"] > 0)
    df["Unit_Price"] = price.fillna(price.groupby(df["Product_SKU"]).transform("median")).round(2)
    return df

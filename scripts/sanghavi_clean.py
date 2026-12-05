"""Part 4 of 4 - Sanghavi - cleaning steps 8 to 10, plus the final checks.

8. Handle outliers    drop impossible quantities (1,153 -> 1,116 rows), fix negative delivery days
9. Validate ratings   ratings outside 1 to 5 take the median of their product category
10. Add features      Gross_Revenue, Net_Revenue, Order_Month, Order_DayOfWeek
Final checks: check_clean() stops the run if any rule is broken (zero nulls, value ranges, 5 cities...).

Input : the table from Part 3 (1,153 rows).
Output: the final 1,116-row table, ready to save as data/cleaned_data.csv.
Written for the Retail dataset's column names; the complete cleaner for this repo's POS data is scripts/clean.py.
"""
import pandas as pd

ZONE_MAP = {"Mumbai": "West", "Pune": "West", "Bengaluru": "South", "Hyderabad": "South", "Delhi": "North"}
PAYMENT_MAP = {
    "cc": "Credit Card", "credit card": "Credit Card",
    "dc": "Debit Card", "debit card": "Debit Card",
    "wallet": "Digital Wallet", "digital wallet": "Digital Wallet",
    "upi": "UPI", "cash": "Cash",
}
SEGMENT_MAP = {"vip": "VIP", "loyalty": "Loyalty", "regular": "Regular", "new": "New"}


# 8. Quantity and delivery outliers
def handle_outliers(df):
    """Drop impossible quantities; replace negative delivery days with the median."""
    df = df[(df["Quantity"] > 0) & (df["Quantity"] <= 100)].copy()
    df["Quantity"] = df["Quantity"].astype(int)
    days = df["Delivery_Days"].where(df["Delivery_Days"] >= 0)
    df["Delivery_Days"] = days.fillna(round(days.median())).astype(int)
    return df


# 9. Rating validation and imputation
def clean_ratings(df):
    """Ratings outside 1..5 become missing, then take the median rating of their product category."""
    rating = pd.to_numeric(df["Customer_Rating"], errors="coerce")
    rating = rating.where(rating.between(1.0, 5.0))
    by_category = rating.groupby(df["Product_Category"]).transform("median")
    df["Customer_Rating"] = rating.fillna(by_category).round(1)
    return df


# 10. Feature engineering
def add_features(df):
    """Revenue columns plus month and weekday for the analysis script."""
    df["Gross_Revenue"] = (df["Quantity"] * df["Unit_Price"]).round(2)
    df["Net_Revenue"] = (df["Gross_Revenue"] * (1 - df["Discount_Pct"])).round(2)
    df["Order_Month"] = df["Order_Date"].dt.strftime("%Y-%m")
    df["Order_DayOfWeek"] = df["Order_Date"].dt.day_name()
    return df


def check_clean(df):
    """Fail loudly if any rule is broken, so a bad run can never be exported."""
    assert df.isna().sum().sum() == 0, "null values remain"
    assert df["Transaction_ID"].is_unique, "duplicate Transaction_ID"
    assert set(df["Store_City"]) == set(ZONE_MAP), "unexpected city"
    assert set(df["Store_Zone"]) == {"West", "South", "North"}, "unexpected zone"
    assert set(df["Customer_Segment"]) <= set(SEGMENT_MAP.values()), "unexpected segment"
    assert set(df["Payment_Method"]) <= set(PAYMENT_MAP.values()) | {"Unknown"}, "unexpected payment method"
    assert set(df["Order_Status"]) <= {"Completed", "Returned", "Cancelled", "Pending"}, "unexpected status"
    assert df["Quantity"].between(1, 100).all(), "quantity out of range"
    assert (df["Unit_Price"] > 0).all(), "non-positive price"
    assert df["Discount_Pct"].between(0, 0.80).all(), "discount out of range"
    assert df["Customer_Rating"].between(1.0, 5.0).all(), "rating out of range"
    assert (df["Delivery_Days"] >= 0).all(), "negative delivery days"
    assert df["Order_Date"].dt.year.eq(2025).all(), "date outside 2025"

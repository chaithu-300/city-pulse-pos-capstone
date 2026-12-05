"""Part 2 of 4 - B. Chaitanya - cleaning steps 4 and 5.

4. Parse dates       read the 4 date formats, drop unreadable dates (1,200 -> 1,153 rows)
5. Convert numbers   words, $, commas and " days" become plain numbers

Input : the table from Part 1 (1,200 rows).
Output: 1,153 rows with real dates and numeric Quantity, Unit_Price and Delivery_Days. Part 3 (Bhuvan) continues from here.
Why one date format at a time: pandas' single dayfirst=True call turns 2025-03-04 into 3 April.
Written for the Retail dataset's column names; the complete cleaner for this repo's POS data is scripts/clean.py.
"""
import pandas as pd

# One explicit format per style. The spec's single call (format="mixed", dayfirst=True) swaps day and month
# for ISO dates on current pandas, so we parse each style on its own instead.
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%b %d, %Y", "%Y/%m/%d"]
NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}


def to_number(series, strip_pattern):
    """Remove junk characters, convert to numbers, and refuse to silently lose a value."""
    numbers = pd.to_numeric(series.str.replace(strip_pattern, "", regex=True), errors="coerce")
    lost = numbers.isna() & series.notna()
    if lost.any():
        raise ValueError(f"{series.name}: cannot convert {series[lost].unique()[:5]}")
    return numbers


# 4. Multi-format date parsing
def parse_dates(df):
    """Parse each date style with its own format. Unreadable or impossible dates become NaT and are dropped."""
    text = df["Order_Date"]
    parsed = pd.to_datetime(text, format=DATE_FORMATS[0], errors="coerce")
    for fmt in DATE_FORMATS[1:]:
        parsed = parsed.fillna(pd.to_datetime(text, format=fmt, errors="coerce"))
    literal = pd.to_datetime(text, format="mixed", dayfirst=True, errors="coerce")
    swapped = ((literal != parsed) & literal.notna() & parsed.notna()).sum()
    print(f"  dates the spec's dayfirst=True call would have swapped: {swapped}")
    df["Order_Date"] = parsed
    return df.dropna(subset=["Order_Date"]).copy()


# 5. Numeric string sanitization
def convert_numbers(df):
    """Words, '$', ',' and ' days' become plain numbers."""
    df["Quantity"] = to_number(df["Quantity"].str.lower().replace(NUMBER_WORDS), r"\s")
    df["Unit_Price"] = to_number(df["Unit_Price"], r"[$,\s]")
    df["Delivery_Days"] = to_number(df["Delivery_Days"], r"(?i)\s*days?")
    return df
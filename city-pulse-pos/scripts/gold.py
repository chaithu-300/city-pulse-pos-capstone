"""Gold layer: calculate store KPIs and save them as CSV files."""

import argparse
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_DIR / "data" / "silver_data.csv"
REPORTS_DIR = PROJECT_DIR / "reports"

CITIES = ["Mumbai", "Pune", "Bengaluru", "Delhi", "Hyderabad"]
MONTHS = [f"2025-{month:02d}" for month in range(1, 13)]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SHIFTS = ["Morning", "Afternoon", "Evening", "Weekend-Peak"]
REGISTERS = [f"POS-{number:02d}" for number in range(1, 9)] + ["MOBILE-POS"]
STATUSES = ["Settled", "Refunded", "Voided", "Hold"]
SPEED_BUCKETS = ["<=30s", "31-60s", "61-120s", ">120s"]
PROMO_TIERS = ["0% (Full Price)", "1%–10% (Low)", "11%–20% (Medium)", ">20% (Deep)"]


def sales_summary(settled, keys):
    """Net sales, receipt count and average basket value (ABV) per group."""
    table = settled.groupby(keys).agg(
        Net_Sales=("Net_Sales", "sum"), Receipt_Count=("Receipt_ID", "nunique")
    )
    table["ABV"] = table["Net_Sales"] / table["Receipt_Count"]
    return table


def topline_kpis(settled):
    """1. Overall totals for settled receipts."""
    receipts = settled["Receipt_ID"].nunique()
    net_sales = settled["Net_Sales"].sum()
    rows = [
        ("Total Settled Receipts", receipts),
        ("Total Units Sold", settled["Units_Sold"].sum()),
        ("Gross Sales", settled["Gross_Sales"].sum()),
        ("Total Promo Discount", settled["Promo_Amount"].sum()),
        ("Net Sales", net_sales),
        ("Average Basket Value (ABV)", net_sales / receipts),
    ]
    return pd.DataFrame(rows, columns=["Metric", "Value"])


def city_leaderboard(settled, chain_net_sales):
    """2. Rank cities by net sales and share of the chain."""
    table = sales_summary(settled, ["Store_Region", "Store_City"])
    table["Chain_Share_Pct"] = table["Net_Sales"] / chain_net_sales * 100
    table = table.sort_values("Net_Sales", ascending=False).reset_index()
    table.insert(0, "Rank", range(1, len(table) + 1))
    return table


def department_performance(settled):
    """3a. Sales, units and average discount by department."""
    table = settled.groupby("Department").agg(
        Net_Sales=("Net_Sales", "sum"),
        Units_Sold=("Units_Sold", "sum"),
        Avg_Promo_Discount_Pct=("Promo_Discount", "mean"),
    )
    table["Avg_Promo_Discount_Pct"] *= 100
    return table.sort_values("Net_Sales", ascending=False).reset_index()


def top_skus(settled):
    """3b. The 5 products with the highest net sales."""
    table = settled.groupby(["Item_SKU", "Department"]).agg(
        Net_Sales=("Net_Sales", "sum"), Units_Sold=("Units_Sold", "sum")
    )
    return table.sort_values("Net_Sales", ascending=False).head(5).reset_index()


def monthly_trend(settled):
    """4. Monthly sales and growth over the previous month."""
    table = settled.groupby("Txn_Month").agg(
        Net_Sales=("Net_Sales", "sum"), Receipt_Count=("Receipt_ID", "nunique")
    )
    table = table.reindex(MONTHS, fill_value=0)
    table["MoM_Growth_Pct"] = table["Net_Sales"].pct_change() * 100
    return table.rename_axis("Txn_Month").reset_index()


def weekday_performance(settled):
    """5a. Sales by day of the week."""
    return sales_summary(settled, "Txn_DayOfWeek").reindex(WEEKDAYS).reset_index()


def shift_performance(settled):
    """5b. Sales by store shift."""
    return sales_summary(settled, "Shift_Name").reindex(SHIFTS).reset_index()


def register_utilization(settled):
    """6. Receipts, sales and median checkout time by register."""
    table = settled.groupby("Register_ID").agg(
        Settled_Receipts=("Receipt_ID", "nunique"),
        Net_Sales=("Net_Sales", "sum"),
        Median_Checkout_Seconds=("Checkout_Seconds", "median"),
    )
    return table.reindex(REGISTERS).reset_index()


def receipt_status(data):
    """7a. Share of each receipt status and the sales lost."""
    table = data.groupby("Receipt_Status").agg(
        Receipt_Count=("Receipt_ID", "nunique"), Gross_Sales_Lost=("Sales_Lost", "sum")
    )
    table = table.reindex(STATUSES, fill_value=0)
    table.insert(1, "Share_Pct", table["Receipt_Count"] / table["Receipt_Count"].sum() * 100)
    return table.reset_index()


def status_by_department(data):
    """7b. Receipt status share and sales lost by department."""
    table = pd.crosstab(data["Department"], data["Receipt_Status"], normalize="index") * 100
    table = table.reindex(columns=STATUSES, fill_value=0).add_suffix("_Pct")
    table["Gross_Sales_Lost"] = data.groupby("Department")["Sales_Lost"].sum()
    table = table.sort_values("Gross_Sales_Lost", ascending=False)
    return table.rename_axis(columns=None).reset_index()


def speed_rating_correlation(data):
    """8a. Correlation between checkout time and cashier rating."""
    value = data["Checkout_Seconds"].corr(data["Cashier_Rating"])
    return pd.DataFrame({"Metric": ["Pearson Correlation"], "Value": [round(value, 4)]})


def speed_buckets(data):
    """8b. Average rating for each checkout speed group."""
    table = data.groupby("Checkout_Speed_Bucket").agg(
        Mean_Cashier_Rating=("Cashier_Rating", "mean"), Receipt_Count=("Receipt_ID", "nunique")
    )
    return table.reindex(SPEED_BUCKETS).reset_index()


def promo_tiers(settled):
    """9. Average basket size and value by discount level."""
    table = settled.groupby("Promo_Tier").agg(
        Receipt_Count=("Receipt_ID", "nunique"),
        Avg_Units_Per_Basket=("Units_Sold", "mean"),
        Avg_Net_Sales_Per_Basket=("Net_Sales", "mean"),
    )
    return table.reindex(PROMO_TIERS).reset_index()


def tender_adoption(settled):
    """10a. Receipts, sales share and ABV by payment type."""
    table = sales_summary(settled, "Tender_Type")
    table["Sales_Share_Pct"] = table["Net_Sales"] / table["Net_Sales"].sum() * 100
    return table.sort_values("Receipt_Count", ascending=False).reset_index()


def tender_by_city(settled):
    """10b. Payment type share (%) within each city."""
    table = pd.crosstab(settled["Store_City"], settled["Tender_Type"], normalize="index") * 100
    return table.rename_axis(columns=None).reset_index()


def parse_city():
    """Read the --city option from the command line."""
    parser = argparse.ArgumentParser(description="City Pulse POS store KPIs (gold layer).")
    parser.add_argument(
        "--city", default="ALL", type=lambda text: text.strip().title(),
        choices=["All"] + CITIES, help="city to report on (default: ALL)",
    )
    return parser.parse_args().city


def main():
    """Build every KPI table, print it and save it."""
    city = parse_city()
    data = pd.read_csv(INPUT_PATH, encoding="utf-8")
    chain_net_sales = data.loc[data["Receipt_Status"] == "Settled", "Net_Sales"].sum()

    suffix = ""
    if city != "All":
        data = data[data["Store_City"] == city]
        suffix = f"_{city.lower()}"
    settled = data[data["Receipt_Status"] == "Settled"]
    if settled.empty:
        raise SystemExit(f"No settled receipts found for {city}.")

    reports = [
        ("1. Executive POS Topline KPIs", "topline_kpis", topline_kpis(settled)),
        ("2. City & Region Sales Leaderboard", "city_leaderboard", city_leaderboard(settled, chain_net_sales)),
        ("3a. Department Performance", "department_performance", department_performance(settled)),
        ("3b. Top 5 SKUs by Net Sales", "top5_skus", top_skus(settled)),
        ("4. Monthly Sales Trend & MoM Growth", "monthly_trend", monthly_trend(settled)),
        ("5a. Day-of-Week Performance", "weekday_performance", weekday_performance(settled)),
        ("5b. Shift Performance", "shift_performance", shift_performance(settled)),
        ("6. Register Utilization & Throughput", "register_utilization", register_utilization(settled)),
        ("7a. Receipt Status & Refund/Void Loss", "receipt_status", receipt_status(data)),
        ("7b. Receipt Status by Department", "status_by_department", status_by_department(data)),
        ("8a. Checkout Seconds vs Cashier Rating", "speed_rating_correlation", speed_rating_correlation(data)),
        ("8b. Rating by Checkout Speed Bucket", "speed_buckets", speed_buckets(data)),
        ("9. Promo Tier Basket Comparison", "promo_tiers", promo_tiers(settled)),
        ("10a. Tender Type Adoption", "tender_adoption", tender_adoption(settled)),
        ("10b. Tender Type Share by City (%)", "tender_by_city", tender_by_city(settled)),
    ]

    print(f"GOLD LAYER: STORE KPIS (city: {city.upper() if city == 'All' else city})")
    REPORTS_DIR.mkdir(exist_ok=True)
    for title, name, table in reports:
        print(f"\n{title}")
        shown = table
        if name == "topline_kpis":
            shown = table.assign(Value=[f"{v:,.0f}" if m.startswith("Total") and "Promo" not in m
                                        else f"${v:,.2f}" for m, v in table.to_numpy()])
        print(shown.to_string(index=False, float_format="{:,.2f}".format, na_rep="-"))
        table.round(4 if name == "speed_rating_correlation" else 2).to_csv(
            REPORTS_DIR / f"gold_{name}{suffix}.csv", index=False, encoding="utf-8-sig"
        )
    print(f"\nSaved {len(reports)} files: reports/gold_*{suffix}.csv")


if __name__ == "__main__":
    main()

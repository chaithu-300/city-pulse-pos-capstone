"""BI layer: draw 11 charts from the gold tables and save them in reports/.

Run gold.py first, because this script reads the CSV files it creates.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[1]
REPORTS = PROJECT_DIR / "reports"
BLUE = "#257de0"


def load(name):
    """Read one gold table."""
    return pd.read_csv(REPORTS / f"gold_{name}.csv", encoding="utf-8-sig")


def bar_chart(ax, names, values, labels, title, xlabel, ylabel):
    """Draw bars with a label above each one."""
    bars = ax.bar(names, values, color=BLUE)
    ax.bar_label(bars, labels=labels, padding=3)
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
    ax.margins(y=0.15)  # leave space above the bars for the labels


def save(filename):
    """Save the current chart as a PNG and close it."""
    plt.tight_layout()
    plt.savefig(REPORTS / filename, dpi=150)
    plt.close()
    print("Saved", filename)


# Check that the gold tables match the silver data before drawing anything.
silver = pd.read_csv(PROJECT_DIR / "data" / "silver_data.csv")
silver_net_sales = silver[silver["Receipt_Status"] == "Settled"]["Net_Sales"].sum()
kpis = load("topline_kpis").set_index("Metric")["Value"]
if abs(kpis["Net Sales"] - silver_net_sales) > 0.01:
    raise SystemExit("Gold tables are out of date. Run: python scripts/gold.py --city ALL")


# 1. KPI summary table
rows = [
    ["Settled Receipts", f"{kpis['Total Settled Receipts']:,.0f}"],
    ["Units Sold", f"{kpis['Total Units Sold']:,.0f}"],
    ["Gross Sales", f"${kpis['Gross Sales']:,.2f}"],
    ["Promo Discount", f"${kpis['Total Promo Discount']:,.2f}"],
    ["Net Sales", f"${kpis['Net Sales']:,.2f}"],
    ["Average Basket Value", f"${kpis['Average Basket Value (ABV)']:,.2f}"],
]
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.axis("off")
ax.set_title("City Pulse POS: Executive KPIs, 2025 (settled receipts)")
table = ax.table(cellText=rows, colLabels=["KPI", "Value"], colColours=["#cce3fd"] * 2,
                 cellLoc="left", loc="center")
table.set_fontsize(14)
table.scale(1, 2.4)
save("01_kpi_summary.png")


# 2. Net sales by city
city = load("city_leaderboard")
labels = [f"${sales:,.0f}\n({share:.1f}%)" for sales, share in zip(city["Net_Sales"], city["Chain_Share_Pct"])]
fig, ax = plt.subplots(figsize=(9, 5))
bar_chart(ax, city["Store_City"], city["Net_Sales"], labels,
          "Net Sales by City (% share of chain)", "Store city", "Net sales (USD)")
save("02_city_sales.png")


# 3. Net sales by department (horizontal bars, smallest first so the largest is on top)
dept = load("department_performance").sort_values("Net_Sales")
fig, ax = plt.subplots(figsize=(9, 5))
bars = ax.barh(dept["Department"], dept["Net_Sales"], color=BLUE)
ax.bar_label(bars, fmt="${:,.0f}", padding=3)
ax.set(title="Net Sales by Department", xlabel="Net sales (USD)", ylabel="Department")
ax.margins(x=0.15)
save("03_department_sales.png")


# 4. Top 5 SKUs
sku = load("top5_skus")
fig, ax = plt.subplots(figsize=(9, 5))
bar_chart(ax, sku["Item_SKU"], sku["Net_Sales"], [f"${value:,.0f}" for value in sku["Net_Sales"]],
          "Top 5 SKUs by Net Sales", "Item SKU", "Net sales (USD)")
save("04_top5_skus.png")


# 5. Monthly trend, with growth over the previous month above each point
month = load("monthly_trend")
fig, ax = plt.subplots(figsize=(11, 5))
ax.plot(month["Txn_Month"], month["Net_Sales"], color=BLUE, marker="o")
for i in range(1, len(month)):  # start at 1 because January has no previous month
    ax.annotate(f"{month['MoM_Growth_Pct'][i]:+.1f}%", (i, month["Net_Sales"][i]),
                xytext=(0, 10), textcoords="offset points", ha="center",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
ax.set(title="Monthly Net Sales with Month-over-Month Growth", xlabel="Month", ylabel="Net sales (USD)")
ax.set_ylim(0, month["Net_Sales"].max() * 1.15)
save("05_monthly_trend.png")


# 6. Weekday and shift, side by side
day = load("weekday_performance")
shift = load("shift_performance")
fig, (left, right) = plt.subplots(1, 2, figsize=(15, 5), sharey=True)
bar_chart(left, day["Txn_DayOfWeek"], day["Net_Sales"], [f"${value:,.0f}" for value in day["Net_Sales"]],
          "Net Sales by Weekday", "Day of week", "Net sales (USD)")
bar_chart(right, shift["Shift_Name"], shift["Net_Sales"], [f"${value:,.0f}" for value in shift["Net_Sales"]],
          "Net Sales by Shift", "Store shift", "Net sales (USD)")
save("06_day_and_shift.png")


# 7. Registers: two panels, because receipts and seconds are different units
reg = load("register_utilization")
fig, (top, bottom) = plt.subplots(2, 1, figsize=(11, 8))
bar_chart(top, reg["Register_ID"], reg["Settled_Receipts"], reg["Settled_Receipts"],
          "Settled Receipts by Register", "Register", "Settled receipts")
bar_chart(bottom, reg["Register_ID"], reg["Median_Checkout_Seconds"], reg["Median_Checkout_Seconds"],
          "Median Checkout Time by Register", "Register", "Seconds")
save("07_register_utilization.png")


# 8. Receipt status
status = load("receipt_status")
fig, ax = plt.subplots(figsize=(8, 5))
bar_chart(ax, status["Receipt_Status"], status["Share_Pct"], [f"{value:.1f}%" for value in status["Share_Pct"]],
          "Receipt Status Distribution", "Receipt status", "Share of receipts (%)")
save("08_receipt_status.png")


# 9. Checkout speed and cashier rating
speed = load("speed_buckets")
fig, ax = plt.subplots(figsize=(8, 5))
bar_chart(ax, speed["Checkout_Speed_Bucket"], speed["Mean_Cashier_Rating"], speed["Mean_Cashier_Rating"],
          "Average Cashier Rating by Checkout Speed", "Checkout time", "Mean cashier rating (1 to 5)")
save("09_speed_vs_rating.png")


# 10. Promo tiers
promo = load("promo_tiers")
fig, ax = plt.subplots(figsize=(9, 5))
bar_chart(ax, promo["Promo_Tier"], promo["Avg_Net_Sales_Per_Basket"],
          [f"${value:,.2f}" for value in promo["Avg_Net_Sales_Per_Basket"]],
          "Average Net Sales per Basket by Promo Tier", "Promo tier", "Net sales per basket (USD)")
save("10_promo_tier.png")


# 11. Tender type share by city (each stacked bar adds up to 100%)
tender = load("tender_by_city").set_index("Store_City")
tender = tender[["UPI", "Credit Card", "Debit Card", "Store Wallet", "Cash", "Unknown"]]
colors = [BLUE, "#f47230", "#00b894", "#f2a600", "#ee7fac", "#c2c2c2"]
ax = tender.plot(kind="bar", stacked=True, color=colors, figsize=(11, 6), rot=0)
for bars in ax.containers:
    ax.bar_label(bars, fmt="%.0f%%", label_type="center")
ax.set(title="Tender Type Share by City", xlabel="Store city", ylabel="Share of receipts (%)")
ax.legend(title="Tender type", loc="center left", bbox_to_anchor=(1, 0.5))
save("11_tender_by_city.png")

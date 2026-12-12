
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # save image files without opening a window
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import FuncFormatter

PROJECT_DIR = Path(__file__).resolve().parents[1]
SILVER_PATH = PROJECT_DIR / "data" / "silver_data.csv"
REPORTS_DIR = PROJECT_DIR / "reports"

BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
GRAY = "#c2c2c2"
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"

TENDER_COLORS = {
    "UPI": BLUE, "Credit Card": ORANGE, "Debit Card": AQUA,
    "Store Wallet": YELLOW, "Cash": MAGENTA, "Unknown": GRAY,
}

plt.rcParams.update({
    "font.size": 11, "text.color": INK, "axes.labelcolor": MUTED,
    "axes.edgecolor": GRAY, "axes.titlesize": 14, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.titlepad": 14, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": GRID, "grid.linewidth": 0.8,
})

THOUSANDS = FuncFormatter(lambda value, _: f"${value / 1000:,.0f}K" if value else "$0")


def load_gold(name):
    path = REPORTS_DIR / f"gold_{name}.csv"
    if not path.exists():
        raise SystemExit(f"Missing {path.name}. Run: python scripts/gold.py --city ALL")
    return pd.read_csv(path, encoding="utf-8-sig")


def check_gold_is_current(silver):
    """Stop if the gold CSVs were made from a different version of the silver data."""
    expected = silver.loc[silver["Receipt_Status"] == "Settled", "Net_Sales"].sum()
    kpis = load_gold("topline_kpis").set_index("Metric")["Value"]
    if abs(kpis["Net Sales"] - expected) > 0.01:
        raise SystemExit("Gold CSVs are out of date. Run: python scripts/gold.py --city ALL")


def save(figure, filename):
    figure.tight_layout()
    figure.savefig(REPORTS_DIR / filename, dpi=150, facecolor="white")
    plt.close(figure)
    print(f"  reports/{filename}")


def draw_bars(ax, labels, values, text, title, xlabel, ylabel, money=True, color=BLUE):
    """Vertical bars with a value label above each one."""
    bars = ax.bar(labels, values, color=color, width=0.62)
    ax.bar_label(bars, labels=text, padding=4, color=INK, fontsize=10)
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
    ax.margins(y=0.14)
    ax.grid(axis="y")
    ax.tick_params(length=0)
    if money:
        ax.yaxis.set_major_formatter(THOUSANDS)


def kpi_summary():
    kpis = load_gold("topline_kpis").set_index("Metric")["Value"]
    cards = [
        ("Settled Receipts", f"{kpis['Total Settled Receipts']:,.0f}"),
        ("Units Sold", f"{kpis['Total Units Sold']:,.0f}"),
        ("Gross Sales", f"${kpis['Gross Sales']:,.0f}"),
        ("Promo Discount", f"${kpis['Total Promo Discount']:,.0f}"),
        ("Net Sales", f"${kpis['Net Sales']:,.0f}"),
        ("Average Basket Value", f"${kpis['Average Basket Value (ABV)']:,.2f}"),
    ]
    figure, ax = plt.subplots(figsize=(10, 5))
    ax.set(xlim=(0, 3), ylim=(0, 2))
    ax.axis("off")
    ax.set_title("City Pulse POS: Executive KPIs, 2025 (settled receipts, USD)")
    for index, (label, value) in enumerate(cards):
        x, y = index % 3, 1 - index // 3
        ax.add_patch(FancyBboxPatch(
            (x + 0.06, y + 0.08), 0.88, 0.80, boxstyle="round,pad=0,rounding_size=0.04",
            facecolor="#f5f8fc", edgecolor=GRID,
        ))
        ax.text(x + 0.14, y + 0.64, label, fontsize=12, color=MUTED, va="center")
        ax.text(x + 0.14, y + 0.36, value, fontsize=25, fontweight="bold", va="center")
    save(figure, "01_kpi_summary.png")


def city_sales():
    table = load_gold("city_leaderboard")
    text = [f"${sales:,.0f}\n{share:.1f}%" for sales, share in zip(table["Net_Sales"], table["Chain_Share_Pct"])]
    figure, ax = plt.subplots(figsize=(9, 5.5))
    draw_bars(ax, table["Store_City"], table["Net_Sales"], text,
              "Net Sales by City, with Share of Chain", "Store city", "Net sales (USD)")
    save(figure, "02_city_sales.png")


def department_sales():
    table = load_gold("department_performance").sort_values("Net_Sales")
    figure, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(table["Department"], table["Net_Sales"], color=BLUE, height=0.6)
    ax.bar_label(bars, labels=[f"${value:,.0f}" for value in table["Net_Sales"]], padding=5, color=INK, fontsize=10)
    ax.set(title="Net Sales by Department", xlabel="Net sales (USD)", ylabel="Department")
    ax.xaxis.set_major_formatter(THOUSANDS)
    ax.margins(x=0.12)
    ax.grid(axis="x")
    ax.tick_params(length=0)
    save(figure, "03_department_sales.png")


def top5_skus():
    table = load_gold("top5_skus")
    labels = table["Item_SKU"] + "\n" + table["Department"]
    figure, ax = plt.subplots(figsize=(9, 5.5))
    draw_bars(ax, labels, table["Net_Sales"], [f"${value:,.0f}" for value in table["Net_Sales"]],
              "Top 5 SKUs by Net Sales", "Item SKU", "Net sales (USD)")
    save(figure, "04_top5_skus.png")


def monthly_trend():
    table = load_gold("monthly_trend")
    months = pd.to_datetime(table["Txn_Month"]).dt.strftime("%b")
    sales = table["Net_Sales"]
    figure, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(months, sales, color=BLUE, linewidth=2, marker="o", markersize=8)
    for index, growth in enumerate(table["MoM_Growth_Pct"]):
        if pd.isna(growth):
            continue  # January has no month before it
        # Keep each label off the line: below a dip, up and left on a climb, above a peak.
        next_sales = sales[index + 1] if index + 1 < len(sales) else sales[index]
        if growth < 0:
            offset, align = (0, -20), "center"
        elif next_sales > sales[index]:
            offset, align = (-4, 9), "right"
        else:
            offset, align = (0, 12), "center"
        ax.annotate(f"{growth:+.1f}%", (index, sales[index]), xytext=offset,
                    textcoords="offset points", ha=align, fontsize=10)
    ax.set(title="Monthly Net Sales, 2025 (labels show growth over the previous month)",
           xlabel="Month", ylabel="Net sales (USD)")
    ax.set_ylim(0, sales.max() * 1.15)
    ax.yaxis.set_major_formatter(THOUSANDS)
    ax.grid(axis="y")
    ax.tick_params(length=0)
    save(figure, "05_monthly_trend.png")


def day_and_shift():
    days, shifts = load_gold("weekday_performance"), load_gold("shift_performance")
    figure, axes = plt.subplots(1, 2, figsize=(14, 5.5), sharey=True, width_ratios=[7, 5])
    for ax, labels, table, title, xlabel in (
        (axes[0], days["Txn_DayOfWeek"].str[:3], days, "Net Sales by Weekday", "Day of week"),
        (axes[1], shifts["Shift_Name"], shifts, "Net Sales by Store Shift", "Store shift"),
    ):
        text = [f"${value / 1000:,.1f}K" for value in table["Net_Sales"]]
        draw_bars(ax, labels, table["Net_Sales"], text, title, xlabel, "Net sales (USD)")
    axes[1].tick_params(labelleft=True)
    save(figure, "06_day_and_shift.png")


def register_utilization():
    """Two panels, because receipts and seconds cannot share one scale."""
    table = load_gold("register_utilization")
    labels = table["Register_ID"].str.replace("MOBILE-POS", "MOBILE")
    receipts, seconds = table["Settled_Receipts"], table["Median_Checkout_Seconds"]
    figure, axes = plt.subplots(2, 1, figsize=(11, 8))
    draw_bars(axes[0], labels, receipts, [f"{value:,.0f}" for value in receipts],
              "Settled Receipts by Register", "Register", "Settled receipts", money=False)
    draw_bars(axes[1], labels, seconds, [f"{value:g}s" for value in seconds],
              "Median Checkout Time by Register", "Register", "Median checkout (seconds)", money=False)
    save(figure, "07_register_utilization.png")


def receipt_status():
    table = load_gold("receipt_status")
    text = [f"{share:.1f}%\n({count:,})" for share, count in zip(table["Share_Pct"], table["Receipt_Count"])]
    figure, ax = plt.subplots(figsize=(8, 5.5))
    draw_bars(ax, table["Receipt_Status"], table["Share_Pct"], text,
              "Receipt Status Distribution (all receipts)", "Receipt status", "Share of receipts (%)", money=False)
    save(figure, "08_receipt_status.png")


def speed_vs_rating():
    table = load_gold("speed_buckets")
    correlation = load_gold("speed_rating_correlation")["Value"].iloc[0]
    labels = [f"{bucket}\n({count:,} receipts)" for bucket, count
              in zip(table["Checkout_Speed_Bucket"], table["Receipt_Count"])]
    figure, ax = plt.subplots(figsize=(9, 5.5))
    draw_bars(ax, labels, table["Mean_Cashier_Rating"], [f"{value:.2f}" for value in table["Mean_Cashier_Rating"]],
              f"Cashier Rating by Checkout Speed (Pearson r = {correlation:.2f})",
              "Checkout time", "Mean cashier rating (1 to 5)", money=False)
    ax.set_ylim(0, 5.3)
    save(figure, "09_speed_vs_rating.png")


def promo_tier():
    table = load_gold("promo_tiers")
    labels = [f"{tier}\n({count:,} receipts)" for tier, count in zip(table["Promo_Tier"], table["Receipt_Count"])]
    value = table["Avg_Net_Sales_Per_Basket"]
    figure, ax = plt.subplots(figsize=(9.5, 5.5))
    draw_bars(ax, labels, value, [f"${amount:,.2f}" for amount in value],
              "Average Net Sales per Basket by Promo Tier", "Promo discount tier",
              "Average net sales per basket (USD)", money=False)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda amount, _: f"${amount:,.0f}"))
    save(figure, "10_promo_tier.png")


def tender_by_city():
    table = load_gold("tender_by_city").set_index("Store_City")
    tenders = [tender for tender in TENDER_COLORS if tender in table.columns]
    figure, ax = plt.subplots(figsize=(11, 6))
    bottom = pd.Series(0.0, index=table.index)
    for tender in tenders:
        bars = ax.bar(table.index, table[tender], bottom=bottom, label=tender, width=0.62,
                      color=TENDER_COLORS[tender], edgecolor="white", linewidth=1.5)
        # Slices under 6% are too thin to hold a label.
        text = [f"{share:.0f}%" if share >= 6 else "" for share in table[tender]]
        ax.bar_label(bars, labels=text, label_type="center", fontsize=10,
                     color="white" if tender == "UPI" else INK)
        bottom += table[tender]
    ax.set(title="Tender Type Share by City (% of settled receipts)",
           xlabel="Store city", ylabel="Share of receipts (%)", ylim=(0, 100))
    ax.tick_params(length=0)
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[::-1], labels[::-1], loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False)
    save(figure, "11_tender_by_city.png")


def main():
    check_gold_is_current(pd.read_csv(SILVER_PATH, encoding="utf-8"))
    print("BI LAYER: CHARTS")
    for chart in (kpi_summary, city_sales, department_sales, top5_skus, monthly_trend, day_and_shift,
                  register_utilization, receipt_status, speed_vs_rating, promo_tier, tender_by_city):
        chart()
    print("Saved 11 charts")


if __name__ == "__main__":
    main()

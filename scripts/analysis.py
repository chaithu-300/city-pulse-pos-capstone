"""Print City Pulse POS KPI tables and export the KPI summary."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_DIR / "data" / "cleaned_pos_data.csv"
OUTPUT_PATH = PROJECT_DIR / "data" / "pos_kpi_summary.csv"
CITY_NAMES = ("Mumbai", "Pune", "Bengaluru", "Delhi", "Hyderabad")
SHIFT_ORDER = ("Morning", "Afternoon", "Evening", "Weekend-Peak")
WEEKDAY_ORDER = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
REGISTER_ORDER = tuple(f"POS-{number:02d}" for number in range(1, 9)) + ("MOBILE-POS",)
STATUS_ORDER = ("Settled", "Refunded", "Voided", "Hold")
TENDER_ORDER = ("UPI", "Credit Card", "Debit Card", "Store Wallet", "Cash", "Unknown")


class KPIReport:
    """Collect long-form KPI rows and print each requested analysis table."""

    def __init__(self) -> None:
        self.rows: list[dict[str, object]] = []

    def print_table(self, title: str, table: pd.DataFrame) -> None:
        print(f"\n{title}")
        print(table.to_string(index=False))

    def add(self, analysis: str, group: object, subgroup: object, metric: str, value: object) -> None:
        self.rows.append(
            {
                "Analysis": analysis,
                "Group": group,
                "Subgroup": subgroup,
                "Metric": metric,
                "Value": value,
            }
        )

    def add_table(
        self,
        analysis: str,
        table: pd.DataFrame,
        group_column: str,
        metrics: tuple[tuple[str, str], ...],
        subgroup_column: str | None = None,
    ) -> None:
        for _, row in table.iterrows():
            group = row[group_column]
            subgroup = row[subgroup_column] if subgroup_column else ""
            for column, metric in metrics:
                value = row[column]
                self.add(analysis, group, subgroup, metric, value)

    def dataframe(self) -> pd.DataFrame:
        return pd.DataFrame(
            self.rows,
            columns=("Analysis", "Group", "Subgroup", "Metric", "Value"),
        )


def basket_metrics(frame: pd.DataFrame, group_columns: list[str]) -> pd.DataFrame:
    """Aggregate receipt counts, net sales, units, and basket value."""
    result = frame.groupby(group_columns, dropna=False).agg(
        Receipt_Count=("Receipt_ID", "nunique"),
        Net_Sales=("Net_Sales", "sum"),
        Units_Sold=("Units_Sold", "sum"),
        Gross_Sales=("Gross_Sales", "sum"),
        Average_Promo_Discount=("Promo_Discount", "mean"),
    ).reset_index()
    result["ABV"] = result["Net_Sales"].div(result["Receipt_Count"].replace(0, np.nan))
    return result


def analyze(data: pd.DataFrame) -> KPIReport:
    report = KPIReport()

    # 1. Executive POS topline KPIs.
    settled = data.loc[data["Receipt_Status"].eq("Settled")].copy()
    settled_receipts = settled["Receipt_ID"].nunique()
    gross_sales = settled["Gross_Sales"].sum()
    net_sales = settled["Net_Sales"].sum()
    total_discount = gross_sales - net_sales
    topline = pd.DataFrame(
        [
            ("Total Settled Receipts", settled_receipts),
            ("Total Units Sold", settled["Units_Sold"].sum()),
            ("Gross Sales", gross_sales),
            ("Total Promo Discount", total_discount),
            ("Net Sales", net_sales),
            ("Average Basket Value (ABV)", net_sales / settled_receipts if settled_receipts else 0.0),
        ],
        columns=("Metric", "Value"),
    )
    report.print_table("1. Executive POS Topline KPIs", topline)
    for _, row in topline.iterrows():
        report.add("Executive POS Topline KPIs", "All", "", row["Metric"], row["Value"])

    # 2. City and region leaderboard.
    city = basket_metrics(settled, ["Store_Region", "Store_City"])
    city["Sales_Share_Percent"] = city["Net_Sales"].div(net_sales if net_sales else np.nan).mul(100).fillna(0)
    city = city.sort_values("Net_Sales", ascending=False)
    city_display = city[["Store_Region", "Store_City", "Net_Sales", "Receipt_Count", "ABV", "Sales_Share_Percent"]]
    report.print_table("2. City & Region Sales Leaderboard", city_display)
    for _, row in city.iterrows():
        group = f"{row['Store_Region']} / {row['Store_City']}"
        for column, metric in (("Net_Sales", "Net Sales"), ("Receipt_Count", "Receipt Count"), ("ABV", "ABV"), ("Sales_Share_Percent", "Sales Share (%)")):
            report.add("City & Region Sales Leaderboard", group, row["Store_City"], metric, row[column])

    # 3. Department results and five highest-selling SKUs.
    department = basket_metrics(settled, ["Department"])
    department["Average_Promo_Discount_Percent"] = department["Average_Promo_Discount"] * 100
    department = department.sort_values("Net_Sales", ascending=False)
    department_display = department[["Department", "Net_Sales", "Units_Sold", "Average_Promo_Discount_Percent"]]
    report.print_table("3a. Department Performance", department_display)
    report.add_table(
        "Department Performance",
        department_display,
        "Department",
        (("Net_Sales", "Net Sales"), ("Units_Sold", "Units Sold"), ("Average_Promo_Discount_Percent", "Average Promo Discount (%)")),
    )
    top_skus = (
        settled.groupby("Item_SKU", as_index=False)
        .agg(Net_Sales=("Net_Sales", "sum"), Units_Sold=("Units_Sold", "sum"))
        .sort_values("Net_Sales", ascending=False)
        .head(5)
    )
    report.print_table("3b. Top 5 SKUs by Net Sales", top_skus)
    report.add_table(
        "Top 5 SKU Performance",
        top_skus,
        "Item_SKU",
        (("Net_Sales", "Net Sales"), ("Units_Sold", "Units Sold")),
    )

    # 4. Monthly sales trend, with all months in calendar order.
    months = pd.period_range("2025-01", "2025-12", freq="M").astype(str)
    monthly = settled.groupby("Txn_Month").agg(
        Net_Sales=("Net_Sales", "sum"), Receipt_Count=("Receipt_ID", "nunique")
    ).reindex(months, fill_value=0).rename_axis("Txn_Month").reset_index()
    monthly["MoM_Growth_Percent"] = monthly["Net_Sales"].pct_change(fill_method=None) * 100
    report.print_table("4. Monthly POS Sales Trend & MoM Growth", monthly)
    report.add_table(
        "Monthly POS Sales Trend",
        monthly,
        "Txn_Month",
        (("Net_Sales", "Net Sales"), ("Receipt_Count", "Receipt Count"), ("MoM_Growth_Percent", "MoM Growth (%)")),
    )

    # 5. Weekday and shift performance.
    weekday = basket_metrics(settled, ["Txn_DayOfWeek"])
    weekday["Txn_DayOfWeek"] = pd.Categorical(weekday["Txn_DayOfWeek"], WEEKDAY_ORDER, ordered=True)
    weekday = weekday.sort_values("Txn_DayOfWeek")
    weekday_display = weekday[["Txn_DayOfWeek", "Net_Sales", "Receipt_Count", "ABV"]]
    report.print_table("5a. Day-of-Week Performance", weekday_display)
    report.add_table(
        "Day-of-Week Performance",
        weekday_display,
        "Txn_DayOfWeek",
        (("Net_Sales", "Net Sales"), ("Receipt_Count", "Receipt Count"), ("ABV", "ABV")),
    )
    shift = basket_metrics(settled, ["Shift_Name"])
    shift["Shift_Name"] = pd.Categorical(shift["Shift_Name"], SHIFT_ORDER, ordered=True)
    shift = shift.sort_values("Shift_Name")
    shift_display = shift[["Shift_Name", "Net_Sales", "Receipt_Count", "ABV"]]
    report.print_table("5b. Shift Performance", shift_display)
    report.add_table(
        "Shift Performance",
        shift_display,
        "Shift_Name",
        (("Net_Sales", "Net Sales"), ("Receipt_Count", "Receipt Count"), ("ABV", "ABV")),
    )

    # 6. Throughput for every specified register, including registers with no sales.
    register = basket_metrics(settled, ["Register_ID"]).set_index("Register_ID")
    register = register.reindex(REGISTER_ORDER, fill_value=0).rename_axis("Register_ID").reset_index()
    medians = settled.groupby("Register_ID")["Checkout_Seconds"].median()
    register["Median_Checkout_Seconds"] = register["Register_ID"].map(medians)
    register["Median_Checkout_Seconds"] = register["Median_Checkout_Seconds"].astype("Float64")
    register_display = register[["Register_ID", "Receipt_Count", "Net_Sales", "Median_Checkout_Seconds"]]
    report.print_table("6. Register Utilization & Terminal Throughput", register_display)
    report.add_table(
        "Register Utilization & Terminal Throughput",
        register_display,
        "Register_ID",
        (("Receipt_Count", "Settled Receipts"), ("Net_Sales", "Net Sales"), ("Median_Checkout_Seconds", "Median Checkout Seconds")),
    )

    # 7. Status shares overall and by department, plus gross sales in refunds/voids.
    status = data.groupby("Receipt_Status").agg(Receipt_Count=("Receipt_ID", "nunique")).reindex(STATUS_ORDER, fill_value=0)
    status["Share_Percent"] = status["Receipt_Count"].div(status["Receipt_Count"].sum()).mul(100)
    status = status.rename_axis("Receipt_Status").reset_index()
    report.print_table("7a. Receipt Status Breakdown (Overall)", status)
    report.add_table(
        "Receipt Status Breakdown (Overall)",
        status,
        "Receipt_Status",
        (("Receipt_Count", "Receipt Count"), ("Share_Percent", "Share (%)")),
    )
    department_status_counts = pd.crosstab(data["Department"], data["Receipt_Status"]).reindex(columns=STATUS_ORDER, fill_value=0)
    department_status_share = department_status_counts.div(department_status_counts.sum(axis=1).replace(0, np.nan), axis=0).mul(100).fillna(0)
    department_status_share = department_status_share.reset_index()
    report.print_table("7b. Receipt Status Share by Department (%)", department_status_share)
    for _, row in department_status_share.iterrows():
        for status_name in STATUS_ORDER:
            report.add("Receipt Status Share by Department", row["Department"], status_name, "Share (%)", row[status_name])
    loss = data.loc[data["Receipt_Status"].isin(("Refunded", "Voided"))].groupby("Receipt_Status")["Gross_Sales"].sum().reindex(("Refunded", "Voided"), fill_value=0)
    loss_table = pd.DataFrame({"Receipt_Status": loss.index, "Gross_Sales_Lost": loss.values})
    loss_table.loc[len(loss_table)] = ["Refunded + Voided", loss.sum()]
    report.print_table("7c. Gross Sales Associated with Refunds and Voids", loss_table)
    report.add_table(
        "Refund and Void Gross Sales Audit",
        loss_table,
        "Receipt_Status",
        (("Gross_Sales_Lost", "Gross Sales Lost"),),
    )

    # 8. Checkout speed and cashier rating across all receipts.
    correlation = data["Checkout_Seconds"].corr(data["Cashier_Rating"], method="pearson")
    report.print_table("8a. Checkout Seconds / Cashier Rating Pearson Correlation", pd.DataFrame([{"Pearson_Correlation": correlation}]))
    report.add("Checkout Speed vs Cashier Rating", "All", "", "Pearson Correlation", correlation)
    speed_labels = ("<=30s", "31-60s", "61-120s", ">120s")
    speed = data.copy()
    speed["Checkout_Speed_Bucket"] = pd.cut(
        speed["Checkout_Seconds"],
        bins=(-np.inf, 30, 60, 120, np.inf),
        labels=speed_labels,
        right=True,
        ordered=True,
    )
    speed_summary = speed.groupby("Checkout_Speed_Bucket", observed=False).agg(
        Mean_Cashier_Rating=("Cashier_Rating", "mean"), Receipt_Count=("Receipt_ID", "nunique")
    ).reindex(speed_labels).rename_axis("Checkout_Speed_Bucket").reset_index()
    report.print_table("8b. Rating and Receipt Count by Checkout Speed", speed_summary)
    report.add_table(
        "Checkout Speed Buckets",
        speed_summary,
        "Checkout_Speed_Bucket",
        (("Mean_Cashier_Rating", "Mean Cashier Rating"), ("Receipt_Count", "Receipt Count")),
    )

    # 9. Basket results by promo tier, using settled receipts.
    tiers = ("0% (Full Price)", "1%-10% (Low)", "11%-20% (Medium)", ">20% (Deep)")
    promo = settled.copy()
    promo["Promo_Tier"] = pd.cut(
        promo["Promo_Discount"],
        bins=(-np.inf, 0, 0.10, 0.20, np.inf),
        labels=tiers,
        right=True,
        ordered=True,
    )
    promo.loc[promo["Promo_Discount"].eq(0), "Promo_Tier"] = tiers[0]
    promo_summary = promo.groupby("Promo_Tier", observed=False).agg(
        Average_Units_Per_Basket=("Units_Sold", "mean"),
        Average_Net_Sales_Per_Basket=("Net_Sales", "mean"),
    ).reindex(tiers).rename_axis("Promo_Tier").reset_index()
    report.print_table("9. Promo Discount Tier Basket Elasticity", promo_summary)
    report.add_table(
        "Promo Discount Tier Basket Elasticity",
        promo_summary,
        "Promo_Tier",
        (("Average_Units_Per_Basket", "Average Units per Basket"), ("Average_Net_Sales_Per_Basket", "Average Net Sales per Basket")),
    )

    # 10. Tender adoption and each city's tender composition.
    tender = basket_metrics(settled, ["Tender_Type"]).set_index("Tender_Type").reindex(TENDER_ORDER, fill_value=0).rename_axis("Tender_Type").reset_index()
    tender["Sales_Share_Percent"] = tender["Net_Sales"].div(net_sales if net_sales else np.nan).mul(100).fillna(0)
    tender_display = tender[["Tender_Type", "Receipt_Count", "Sales_Share_Percent", "ABV"]]
    report.print_table("10a. Tender Type Adoption", tender_display)
    report.add_table(
        "Tender Type Adoption",
        tender_display,
        "Tender_Type",
        (("Receipt_Count", "Receipt Count"), ("Sales_Share_Percent", "Sales Share (%)"), ("ABV", "ABV")),
    )
    tender_city = pd.crosstab(settled["Tender_Type"], settled["Store_City"], normalize="columns").mul(100)
    tender_city = tender_city.reindex(index=TENDER_ORDER, columns=CITY_NAMES, fill_value=0).rename_axis("Tender_Type").reset_index()
    report.print_table("10b. Tender Type Share within Each City (%)", tender_city)
    for _, row in tender_city.iterrows():
        for city_name in CITY_NAMES:
            report.add("Tender Type Share by City", row["Tender_Type"], city_name, "Share (%)", row[city_name])

    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze cleaned City Pulse POS data.")
    parser.add_argument("--city", default="ALL", help="Filter to a city, or use ALL (default).")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data = pd.read_csv(INPUT_PATH)
    if args.city.strip().casefold() != "all":
        city_map = {city.casefold(): city for city in CITY_NAMES}
        selected_city = city_map.get(args.city.strip().casefold())
        if selected_city is None:
            raise SystemExit(f"Unknown city '{args.city}'. Choose ALL or one of: {', '.join(CITY_NAMES)}")
        data = data.loc[data["Store_City"].eq(selected_city)].copy()
        if data.empty:
            raise SystemExit(f"No cleaned receipt data found for {selected_city}.")

    report = analyze(data)
    report.dataframe().to_csv(OUTPUT_PATH, index=False)
    print(f"\nKPI summary exported to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

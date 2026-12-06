

import argparse

import numpy as np
import pandas as pd


# get the city from the command line (default is ALL)
parser = argparse.ArgumentParser()
parser.add_argument("--city", default="ALL")
args = parser.parse_args()


# load the cleaned data and filter by city if needed
df = pd.read_csv("data/cleaned_pos_data.csv")

if args.city != "ALL":
    df = df[df["Store_City"] == args.city]

settled = df[df["Receipt_Status"] == "Settled"]


# list to store the key numbers for the summary csv
summary_rows = []


def save(analysis, group, metric, value):
    summary_rows.append({"Analysis": analysis, "Group": group, "Metric": metric, "Value": value})


# 1. topline KPIs for settled receipts
print("\n1. Executive POS Topline KPIs")

total_receipts = settled["Receipt_ID"].nunique()
total_units = settled["Units_Sold"].sum()
gross_sales = settled["Gross_Sales"].sum()
net_sales = settled["Net_Sales"].sum()
total_discount = gross_sales - net_sales
abv = net_sales / total_receipts

print("Total Settled Receipts :", total_receipts)
print("Total Units Sold       :", total_units)
print("Gross Sales            :", round(gross_sales, 2))
print("Total Promo Discount   :", round(total_discount, 2))
print("Net Sales              :", round(net_sales, 2))
print("Average Basket Value   :", round(abv, 2))

save("Topline KPIs", "All", "Total Settled Receipts", total_receipts)
save("Topline KPIs", "All", "Total Units Sold", total_units)
save("Topline KPIs", "All", "Gross Sales", round(gross_sales, 2))
save("Topline KPIs", "All", "Total Promo Discount", round(total_discount, 2))
save("Topline KPIs", "All", "Net Sales", round(net_sales, 2))
save("Topline KPIs", "All", "Average Basket Value", round(abv, 2))


# 2. sales by city and region, ranked by net sales
print("\n2. City & Region Sales Leaderboard")

city_table = settled.groupby(["Store_Region", "Store_City"]).agg(
    Net_Sales=("Net_Sales", "sum"),
    Receipt_Count=("Receipt_ID", "nunique"),
).reset_index()
city_table["ABV"] = city_table["Net_Sales"] / city_table["Receipt_Count"]
city_table["Sales_Share_%"] = city_table["Net_Sales"] / net_sales * 100
city_table = city_table.sort_values("Net_Sales", ascending=False)
print(city_table.round(2).to_string(index=False))

for index, row in city_table.iterrows():
    save("City Leaderboard", row["Store_City"], "Net Sales", round(row["Net_Sales"], 2))
    save("City Leaderboard", row["Store_City"], "Receipt Count", row["Receipt_Count"])
    save("City Leaderboard", row["Store_City"], "ABV", round(row["ABV"], 2))
    save("City Leaderboard", row["Store_City"], "Sales Share %", round(row["Sales_Share_%"], 2))


# 3. department sales and the top 5 SKUs
print("\n3a. Department Performance")

dept_table = settled.groupby("Department").agg(
    Net_Sales=("Net_Sales", "sum"),
    Units_Sold=("Units_Sold", "sum"),
    Avg_Discount_Pct=("Promo_Discount", "mean"),
).reset_index()
dept_table["Avg_Discount_Pct"] = dept_table["Avg_Discount_Pct"] * 100
print(dept_table.round(2).to_string(index=False))

for index, row in dept_table.iterrows():
    save("Department Performance", row["Department"], "Net Sales", round(row["Net_Sales"], 2))
    save("Department Performance", row["Department"], "Units Sold", row["Units_Sold"])
    save("Department Performance", row["Department"], "Avg Discount %", round(row["Avg_Discount_Pct"], 2))

print("\n3b. Top 5 SKUs by Net Sales")

top_5_skus = settled.groupby("Item_SKU")["Net_Sales"].sum().reset_index()
top_5_skus = top_5_skus.sort_values("Net_Sales", ascending=False).head(5)
print(top_5_skus.round(2).to_string(index=False))

for index, row in top_5_skus.iterrows():
    save("Top 5 SKUs", row["Item_SKU"], "Net Sales", round(row["Net_Sales"], 2))


# 4. monthly sales and growth compared to last month
print("\n4. Monthly POS Sales Trend & MoM Growth")

month_table = settled.groupby("Txn_Month").agg(
    Net_Sales=("Net_Sales", "sum"),
    Receipt_Count=("Receipt_ID", "nunique"),
).reset_index()
month_table["MoM_Growth_%"] = month_table["Net_Sales"].pct_change() * 100
print(month_table.round(2).to_string(index=False))

for index, row in month_table.iterrows():
    save("Monthly Trend", row["Txn_Month"], "Net Sales", round(row["Net_Sales"], 2))
    save("Monthly Trend", row["Txn_Month"], "Receipt Count", row["Receipt_Count"])
    save("Monthly Trend", row["Txn_Month"], "MoM Growth %", round(row["MoM_Growth_%"], 2))


# 5. sales by day of the week and by shift
print("\n5a. Day-of-Week Performance")

day_table = settled.groupby("Txn_DayOfWeek").agg(
    Net_Sales=("Net_Sales", "sum"),
    Receipt_Count=("Receipt_ID", "nunique"),
).reset_index()
day_table["ABV"] = day_table["Net_Sales"] / day_table["Receipt_Count"]
print(day_table.round(2).to_string(index=False))

for index, row in day_table.iterrows():
    save("Day of Week", row["Txn_DayOfWeek"], "Net Sales", round(row["Net_Sales"], 2))
    save("Day of Week", row["Txn_DayOfWeek"], "Receipt Count", row["Receipt_Count"])
    save("Day of Week", row["Txn_DayOfWeek"], "ABV", round(row["ABV"], 2))

print("\n5b. Shift Performance")

shift_table = settled.groupby("Shift_Name").agg(
    Net_Sales=("Net_Sales", "sum"),
    Receipt_Count=("Receipt_ID", "nunique"),
).reset_index()
shift_table["ABV"] = shift_table["Net_Sales"] / shift_table["Receipt_Count"]
print(shift_table.round(2).to_string(index=False))

for index, row in shift_table.iterrows():
    save("Shift Performance", row["Shift_Name"], "Net Sales", round(row["Net_Sales"], 2))
    save("Shift Performance", row["Shift_Name"], "Receipt Count", row["Receipt_Count"])
    save("Shift Performance", row["Shift_Name"], "ABV", round(row["ABV"], 2))


# 6. compare all the registers
print("\n6. Register Utilization & Terminal Throughput")

register_table = settled.groupby("Register_ID").agg(
    Settled_Receipts=("Receipt_ID", "nunique"),
    Net_Sales=("Net_Sales", "sum"),
    Median_Checkout_Seconds=("Checkout_Seconds", "median"),
).reset_index()
print(register_table.round(2).to_string(index=False))

for index, row in register_table.iterrows():
    save("Register Utilization", row["Register_ID"], "Settled Receipts", row["Settled_Receipts"])
    save("Register Utilization", row["Register_ID"], "Net Sales", round(row["Net_Sales"], 2))
    save("Register Utilization", row["Register_ID"], "Median Checkout Seconds", row["Median_Checkout_Seconds"])


# 7. receipt status split and money lost to refunds and voids (all receipts)
print("\n7a. Receipt Status Breakdown (%)")

status_share = df["Receipt_Status"].value_counts(normalize=True) * 100
print(status_share.round(2))

for status, share in status_share.items():
    save("Receipt Status", status, "Share %", round(share, 2))

print("\n7b. Receipt Status by Department (%)")

dept_status = pd.crosstab(df["Department"], df["Receipt_Status"], normalize="index") * 100
print(dept_status.round(2))

print("\n7c. Gross Sales Lost to Refunds and Voids")

refunded_loss = df[df["Receipt_Status"] == "Refunded"]["Gross_Sales"].sum()
voided_loss = df[df["Receipt_Status"] == "Voided"]["Gross_Sales"].sum()
print("Refunded :", round(refunded_loss, 2))
print("Voided   :", round(voided_loss, 2))
print("Total    :", round(refunded_loss + voided_loss, 2))

save("Refund and Void Loss", "Refunded", "Gross Sales Lost", round(refunded_loss, 2))
save("Refund and Void Loss", "Voided", "Gross Sales Lost", round(voided_loss, 2))
save("Refund and Void Loss", "Total", "Gross Sales Lost", round(refunded_loss + voided_loss, 2))


# 8. check if checkout time affects cashier rating
print("\n8. Checkout Speed vs Cashier Rating")

correlation = df["Checkout_Seconds"].corr(df["Cashier_Rating"])
print("Pearson correlation:", round(correlation, 3))
save("Checkout vs Rating", "All", "Pearson Correlation", round(correlation, 3))

speed = df.copy()
speed["Speed_Bucket"] = pd.cut(
    speed["Checkout_Seconds"],
    bins=[-1, 30, 60, 120, np.inf],
    labels=["<=30s", "31-60s", "61-120s", ">120s"],
)
speed_table = speed.groupby("Speed_Bucket", observed=False).agg(
    Mean_Rating=("Cashier_Rating", "mean"),
    Receipt_Count=("Receipt_ID", "nunique"),
).reset_index()
print(speed_table.round(2).to_string(index=False))

for index, row in speed_table.iterrows():
    save("Checkout Speed Buckets", row["Speed_Bucket"], "Mean Rating", round(row["Mean_Rating"], 2))
    save("Checkout Speed Buckets", row["Speed_Bucket"], "Receipt Count", row["Receipt_Count"])


# 9. group receipts by discount size and compare basket size
print("\n9. Promo Discount Tier Basket Elasticity")

promo = settled.copy()
promo["Promo_Tier"] = pd.cut(
    promo["Promo_Discount"],
    bins=[-1, 0, 0.10, 0.20, 1],
    labels=["0% (Full Price)", "1%-10% (Low)", "11%-20% (Medium)", ">20% (Deep)"],
)
promo_table = promo.groupby("Promo_Tier", observed=False).agg(
    Avg_Units_Per_Basket=("Units_Sold", "mean"),
    Avg_Net_Sales_Per_Basket=("Net_Sales", "mean"),
).reset_index()
print(promo_table.round(2).to_string(index=False))

for index, row in promo_table.iterrows():
    save("Promo Tiers", row["Promo_Tier"], "Avg Units per Basket", round(row["Avg_Units_Per_Basket"], 2))
    save("Promo Tiers", row["Promo_Tier"], "Avg Net Sales per Basket", round(row["Avg_Net_Sales_Per_Basket"], 2))


# 10. payment types used, overall and per city
print("\n10a. Tender Type Adoption")

tender_table = settled.groupby("Tender_Type").agg(
    Receipt_Count=("Receipt_ID", "nunique"),
    Net_Sales=("Net_Sales", "sum"),
).reset_index()
tender_table["Sales_Share_%"] = tender_table["Net_Sales"] / net_sales * 100
tender_table["ABV"] = tender_table["Net_Sales"] / tender_table["Receipt_Count"]
tender_table = tender_table.drop(columns="Net_Sales")
print(tender_table.round(2).to_string(index=False))

for index, row in tender_table.iterrows():
    save("Tender Adoption", row["Tender_Type"], "Receipt Count", row["Receipt_Count"])
    save("Tender Adoption", row["Tender_Type"], "Sales Share %", round(row["Sales_Share_%"], 2))
    save("Tender Adoption", row["Tender_Type"], "ABV", round(row["ABV"], 2))

print("\n10b. Tender Type Share by City (%)")

tender_city = pd.crosstab(settled["Tender_Type"], settled["Store_City"], normalize="columns") * 100
print(tender_city.round(2))


# save everything to the summary csv
summary = pd.DataFrame(summary_rows)
summary.to_csv("data/pos_kpi_summary.csv", index=False)
print("\nSaved to data/pos_kpi_summary.csv")
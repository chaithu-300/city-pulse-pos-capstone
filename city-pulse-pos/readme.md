# City Pulse POS: In-Store Checkout & Terminal Analytics

A pandas pipeline that cleans a year of store receipts from Mumbai, Pune, Bengaluru, Delhi and Hyderabad, adds analysis columns, calculates store KPIs, and draws 11 charts for leadership.

## Architecture

Each layer saves its output, and the next layer reads it.

| Layer | Script | Reads | Writes |
| :--- | :--- | :--- | :--- |
| Bronze: cleaning | `scripts/bronze.py` | `data/raw_data.csv` | `data/bronze_data.csv` |
| Silver: enrichment | `scripts/silver.py` | `data/bronze_data.csv` | `data/silver_data.csv` |
| Gold: store KPIs | `scripts/gold.py` | `data/silver_data.csv` | `reports/gold_*.csv` |
| BI: charts | `scripts/bi.py` | `data/silver_data.csv`, `reports/gold_*.csv` | `reports/*.png` |

## Project structure

```text
city-pulse-pos/
├── readme.md
├── setup.sh                  # creates the virtual environment and installs packages
├── requirement.txt           # pandas, numpy, matplotlib
├── .gitattributes            # keeps setup.sh working on Windows
├── data/
│   ├── raw_data.csv          # original receipts
│   ├── bronze_data.csv       # made by bronze.py
│   └── silver_data.csv       # made by silver.py
├── scripts/
│   ├── bronze.py             # cleaning
│   ├── silver.py             # new columns
│   ├── gold.py               # store KPIs
│   └── bi.py                 # charts
└── reports/
    ├── gold_*.csv            # 15 KPI tables made by gold.py
    └── 01_*.png to 11_*.png  # 11 charts made by bi.py
```

## Setup and run

In VS Code, open this folder and a Git Bash terminal (or any terminal on macOS/Linux):

```bash
bash setup.sh
source .venv/Scripts/activate    # macOS/Linux: source .venv/bin/activate
python scripts/bronze.py
python scripts/silver.py
python scripts/gold.py --city ALL
python scripts/bi.py
```

### CLI flag

`gold.py` accepts `--city` with `ALL` (default), `Mumbai`, `Pune`, `Bengaluru`, `Delhi` or `Hyderabad`. Upper or lower case both work.

```bash
python scripts/gold.py --city Pune
```

A city run saves files with the city in the name, such as `reports/gold_monthly_trend_pune.csv`. The chain-wide files that the charts use are not overwritten.

## Cleaning rules (bronze)

| # | Rule |
| :--- | :--- |
| 1 | Drop exact duplicate rows, then keep the first valid row for each `Receipt_ID` |
| 2 | Trim spaces, apply Title Case, standardize tender names (`CC` to `Credit Card`); missing tender becomes `Unknown` |
| 3 | Map 19 city spellings to 5 city names |
| 4 | Parse four date formats; drop missing and impossible dates |
| 5 | Turn `two`, `$35.72` and `20 sec` into numbers |
| 6 | Turn discounts into decimals from 0 to 0.80; missing or invalid values become 0 |
| 7 | Fill region from city, register with `MOBILE-POS`, shift with `Afternoon`, and missing or non-positive prices with the SKU median |
| 8 | Drop units below 1 or above 100; replace missing or negative checkout times with the median |
| 9 | Replace missing ratings and ratings outside 1 to 5 with the department median |
| 10 | Stop if any null or duplicate receipt remains, then export |

Row audit:

| Reason | Rows |
| :--- | ---: |
| Raw rows | 1,235 |
| Exact duplicates | -29 |
| Missing or invalid dates | -51 |
| Invalid units | -31 |
| Repeated receipt IDs | -5 |
| **Clean rows** | **1,119** |

### Two decisions to know about

- **Dates:** the brief suggests `pd.to_datetime(..., format='mixed', dayfirst=True)`. On pandas 3.1.2 that call also swaps day and month in `YYYY-MM-DD` dates, so `2025-08-03` becomes 8 March. It gave a wrong date for 283 of the 1,206 de-duplicated rows. This pipeline parses each of the four formats by name instead.
- **Repeated receipt IDs:** these are resolved after invalid dates and units are dropped, because the brief asks for the first *valid* receipt.

## Enrichment features (silver)

| Feature | Meaning |
| :--- | :--- |
| `Gross_Sales` | `Units_Sold` x `Unit_Price` |
| `Net_Sales` | `Gross_Sales` x (1 - `Promo_Discount`) |
| `Promo_Amount` | `Gross_Sales` - `Net_Sales` |
| `Txn_Month`, `Txn_DayOfWeek`, `Is_Weekend` | Calendar fields from `Txn_Date` |
| `Promo_Tier` | 0%, 1-10%, 11-20%, above 20% |
| `Checkout_Speed_Bucket` | Up to 30s, 31-60s, 61-120s, above 120s |
| `Is_Mobile_POS` | True for `MOBILE-POS` |
| `Sales_Lost` | `Gross_Sales` for refunded and voided receipts, otherwise 0 |

## Key findings

Sales figures cover settled receipts only, in USD.

![KPI summary](reports/01_kpi_summary.png)

**Bengaluru and Mumbai bring in 53% of net sales.** Bengaluru leads with $80,001. Mumbai has more receipts (258 against 225) but a smaller average basket ($298 against $356).

![City sales](reports/02_city_sales.png)

**Electronics earns 59% of net sales.** One product, `POS-EL-102`, makes up 30% of net sales from only 48 receipts.

![Department sales](reports/03_department_sales.png)
![Top 5 SKUs](reports/04_top5_skus.png)

**April was the best month ($33,252) and July the weakest ($15,779).** There are only 64 to 86 receipts a month, so a few large electronics sales can move a month a lot. This is not proof of a seasonal pattern.

![Monthly trend](reports/05_monthly_trend.png)

**Saturday and the evening shift sell the most** ($51,831 and $94,462).

![Day and shift](reports/06_day_and_shift.png)

**No register is slower than the others.** The median checkout is 50 seconds on all nine. POS-08 handled the most receipts (116) and POS-06 the highest net sales ($42,921).

![Register utilization](reports/07_register_utilization.png)

**Refunds and voids cost $76,665 in gross sales.** Electronics accounts for 76% of that loss.

![Receipt status](reports/08_receipt_status.png)

**Slower checkouts go with lower ratings.** The mean rating falls from 4.60 at 30 seconds or less to 3.54 above 120 seconds (Pearson r = -0.68). This is a correlation, not proof of cause.

![Speed vs rating](reports/09_speed_vs_rating.png)

**Discounts above 20% go with the smallest baskets by value:** $210, against $316 at full price. Only 42 receipts are in that tier, so treat it as an early sign.

![Promo tier](reports/10_promo_tier.png)

**UPI is the most used tender,** with 298 of 914 receipts, and it leads in every city. Its average basket ($275) is the lowest of all tender types.

![Tender by city](reports/11_tender_by_city.png)

## Data limits

- Filled-in values (shift, register, price, rating, checkout time) are estimates. For example, every missing shift is counted as `Afternoon`.
- `Weekend-Peak` is a shift label in the source data. 133 of its 200 receipts are dated Monday to Friday, so it should not be read as weekend sales.

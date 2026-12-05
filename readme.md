# city-pulse-pos

# CityPulse-Group5

## Team Members

| S.No | Name       | Roll No        | Role  |
|------|------------|----------------|-------|
| 1    | chaithanya | AU25UG008      | Owner |
| 2    | Nanda Kishore raju   | AU25UG028     | Member |
| 3    | Bhuvan   | AU25UG018      | Member |
| 4    | Sanghavi     | AU25UG071     | Member |
| 5    | Toshimah    | AU25UG      | Member |

## Who did what

The ten cleaning steps are split between four members. Each member's steps are in their own file in `scripts/`.

| Member | Cleaning steps | File |
|--------|----------------|------|
| Nanda Kishore Raju | 1 Remove duplicates, 2 Standardize text, 3 Normalize cities | `scripts/nanda_kishore_clean.py` |
| Chaithanya | 4 Parse dates, 5 Convert numbers | `scripts/chaitanya_clean.py` (on branch `chaithanya`, pending merge) |
| Bhuvan | 6 Fix discounts, 7 Fill missing values | `scripts/bhuvan_clean.py` |
| Sanghavi | 8 Handle outliers, 9 Validate ratings, 10 Add features, final checks | `scripts/sanghavi_clean.py` |

Notes:

- The four part files use the Retail dataset's column names (for example `Order_Date` and `Quantity`). The complete cleaner for this repo's POS data is `scripts/clean.py`.
- `scripts/analysis.py` is an optional extra. The required file is `scripts/clean.py`.

## Architecture

The project uses `pandas` and `numpy` to process POS receipt records. Run `scripts/clean.py` first to create `data/cleaned_pos_data.csv`. Then run `scripts/analysis.py` to print the KPI tables and create `data/pos_kpi_summary.csv`.

## Cleaning rules

The cleaning pipeline removes exact duplicate rows and duplicate receipt IDs, standardizes text and city names, parses mixed transaction dates, and removes invalid dates. It converts quantity, price, discount, and checkout fields to numeric values; imputes missing region, register, shift, price, checkout duration, and rating values according to the assignment rules; removes invalid unit quantities; creates gross/net sales and transaction calendar fields; and asserts that no nulls remain. The row audit is printed when the cleaner runs.

## Analysis CLI

`analysis.py` accepts `--city` to filter the report to one canonical city. It defaults to `ALL`.

```bash
python scripts/clean.py
python scripts/analysis.py --city ALL
```

## Store performance findings

Across all cities, Bengaluru led city net sales at `$80,001.50`, followed by Mumbai at `$76,813.80`. Electronics led department net sales at `$174,357.72`. August had the highest monthly net sales (`$31,888.44`), while October had the lowest (`$17,655.73`). Evening shifts had the highest net sales (`$94,462.34`). UPI was the most-used tender with 298 settled receipts. Checkout time and cashier rating had a Pearson correlation of `-0.680` across all cleaned receipts.

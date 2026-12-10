# Q3 revenue per active customer

The finance deck quotes **$792.80** (run `python3 pipeline.py`).

## Reporting rules

- Report in US dollars. Orders in AUD are converted at 0.65 USD per AUD.
- Q3 is 1 July to 30 September 2025, both days included.
- Only paid orders count. Cancelled orders do not.
- Internal accounts (segment `internal`) are staff test accounts and are excluded.
- `customers.csv` keeps history. A customer whose region changed has one row per region; the current row has an
  empty `valid_to`.
- An active customer is one with at least one order that counts under these rules.

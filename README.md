# financial-data-profiler

CLI tool for profiling financial datasets — detect nulls, outliers, schema drift, and data reconciliation gaps. Outputs clean markdown reports.

Built from real experience profiling enterprise financial datasets: the kind of profiling work that usually happens in Jupyter notebooks, now in a repeatable CLI.

## Features

- **Profile**: null rates, cardinality, distributions, IQR outlier detection
- **Drift**: detect schema changes, type changes, null rate spikes, distribution shifts between two snapshots
- **Reconcile**: compare source vs target datasets by key column, find unmatched rows and value discrepancies
- Schema hash fingerprinting to detect any structural change
- Output: terminal table, Markdown report, JSON

## Install

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Profile a CSV
python -m profiler.cli profile data/transactions.csv

# Profile with markdown report
python -m profiler.cli profile data/transactions.csv --output markdown --save report.md

# Profile a Parquet file
python -m profiler.cli profile data/accounts.parquet --output json

# Detect drift between two snapshots
python -m profiler.cli drift data/baseline.csv data/current.csv

# Save drift report
python -m profiler.cli drift yesterday.csv today.csv --save drift.md
```

## Example Output

```
╭──────────────────────────────────────────╮
│ Profiling transactions.csv               │
╰──────────────────────────────────────────╯
1,240,000 rows × 12 columns | Schema hash: a3f9e1b2 | 3 anomalies

┌──────────────────┬──────────┬───────┬────────┬───────────────────────────────┐
│ Column           │ Type     │ Nulls │ Unique │ Anomalies                     │
├──────────────────┼──────────┼───────┼────────┼───────────────────────────────┤
│ amount           │ float64  │   0%  │   98%  │ 342 outliers (0.03%) IQR      │
│ account_id       │ object   │   0%  │  100%  │ All values unique — ID column │
│ risk_score       │ float64  │  23%  │   89%  │ High null rate: 23%           │
└──────────────────┴──────────┴───────┴────────┴───────────────────────────────┘
```

## Stack

- `pandas` — data processing
- `pyarrow` — Parquet support
- `duckdb` — SQL-based profiling
- `rich` — terminal output
- `click` — CLI

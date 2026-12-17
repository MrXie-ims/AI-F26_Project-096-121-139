# Smart Fee & Risk Triage Agent

CLI-driven fee risk triage tool following a modular Perceive / Decide / Act architecture.

## Setup

```bash
pip install -r requirements.txt
```

## CLI Usage

```bash
python main.py --sim-date 2026-12-28
```

### Optional Arguments

- `--sim-date`: Simulation date in YYYY-MM-DD format (default: 2026-12-28)
- `--cutoff-day`: Monthly cutoff day (default: 28)
- `--structures`: Path to fee_structures.csv
- `--challans`: Path to fee_challans.csv
- `--history`: Path to payment_history.csv
- `--csv-out`: Output CSV path (default: outputs/next_month_challan_flags.csv)
- `--md-out`: Output Markdown report path (default: outputs/admin_triage_report.md)

## Outputs

- **Console Summary:** High-level tier counts and prioritized triage table printed to stdout.
- **`outputs/next_month_challan_flags.csv`:** Full per-challan triage scores, tiers, and next-month flags.
- **`outputs/admin_triage_report.md`:** Administrator report highlighting next-month Red Entry escalations and setup/data anomalies.

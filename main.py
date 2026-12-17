from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

import pandas as pd

from src.reporter import (
    print_console_summary,
    write_admin_report_md,
    write_challan_flags_csv,
)
from src.triage_engine import run_triage


def _fallback_sample_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Fallback synthetic inputs used when CSV fixtures are not yet present."""
    structures = pd.DataFrame(
        [
            {"class_name": "Four", "fee_head": "Monthly Tuition", "monthly_amount": 5000, "due_day": 10, "is_active": True},
            {"class_name": "Five", "fee_head": "Monthly Tuition", "monthly_amount": 3000, "due_day": 10, "is_active": True},
            {"class_name": "Eight", "fee_head": "Monthly Tuition", "monthly_amount": 2500, "due_day": 10, "is_active": True},
        ]
    )
    challans = pd.DataFrame(
        [
            {"challan_id": "CH-01", "roll_no": "S-101", "student_name": "Bilal Tariq", "class_name": "Four", "billing_month": "2026-12", "total_amount": 5000, "paid_amount": 5000, "remaining_amount": 0, "status": "Paid"},
            {"challan_id": "CH-02", "roll_no": "S-102", "student_name": "Zainab Noor", "class_name": "Five", "billing_month": "2026-12", "total_amount": 3000, "paid_amount": 0, "remaining_amount": 3000, "status": "Unpaid"},
            {"challan_id": "CH-03", "roll_no": "S-103", "student_name": "Hamza Raza", "class_name": "Eight", "billing_month": "2026-12", "total_amount": 2500, "paid_amount": 1000, "remaining_amount": 1500, "status": "Partial"},
            {"challan_id": "CH-04", "roll_no": "S-104", "student_name": "Hira Mahmood", "class_name": "Four", "billing_month": "2026-12", "total_amount": 5000, "paid_amount": 0, "remaining_amount": 5000, "status": "Unpaid"},
            {"challan_id": "CH-05", "roll_no": "S-105", "student_name": "Usman Farooq", "class_name": "Six", "billing_month": "2026-12", "total_amount": 0, "paid_amount": 0, "remaining_amount": 0, "status": "Unpaid"},
        ]
    )
    history = pd.DataFrame(
        [
            {"roll_no": "S-101", "billing_month": "2026-11", "amount_due": 5000, "amount_paid": 5000, "paid_date": "2026-11-08", "days_late": 0},
            {"roll_no": "S-102", "billing_month": "2026-11", "amount_due": 3000, "amount_paid": 3000, "paid_date": "2026-11-12", "days_late": 2},
            {"roll_no": "S-103", "billing_month": "2026-11", "amount_due": 2500, "amount_paid": 2500, "paid_date": "2026-11-22", "days_late": 12},
            {"roll_no": "S-103", "billing_month": "2026-10", "amount_due": 2500, "amount_paid": 2500, "paid_date": "2026-11-01", "days_late": 22},
            {"roll_no": "S-104", "billing_month": "2026-11", "amount_due": 5000, "amount_paid": 0, "paid_date": "", "days_late": 20},
            {"roll_no": "S-104", "billing_month": "2026-10", "amount_due": 5000, "amount_paid": 0, "paid_date": "", "days_late": 30},
        ]
    )
    return structures, challans, history


def _load_inputs(
    structures_path: Optional[str],
    challans_path: Optional[str],
    history_path: Optional[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Use src.data_loader if available and CSVs exist; otherwise fall back safely."""
    s_file = Path(structures_path or "data/fee_structures.csv")
    c_file = Path(challans_path or "data/fee_challans.csv")
    h_file = Path(history_path or "data/payment_history.csv")

    if s_file.exists() and c_file.exists():
        try:
            from src import data_loader  # type: ignore

            if hasattr(data_loader, "load_all_data"):
                loaded = data_loader.load_all_data(
                    structures_path=s_file,
                    challans_path=c_file,
                    history_path=h_file if h_file.exists() else None,
                )
                if isinstance(loaded, tuple) and len(loaded) == 3:
                    return loaded[0], loaded[1], loaded[2]
        except Exception:
            pass

        structures_df = pd.read_csv(s_file)
        challans_df = pd.read_csv(c_file)
        history_df = pd.read_csv(h_file) if h_file.exists() else pd.DataFrame()
        return structures_df, challans_df, history_df

    return _fallback_sample_data()


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Run Smart Fee & Risk Triage Agent CLI")
    parser.add_argument(
        "--sim-date",
        default="2026-12-28",
        help="Simulation date in YYYY-MM-DD format (default: 2026-12-28)",
    )
    parser.add_argument("--cutoff-day", type=int, default=28, help="Monthly cutoff day (default: 28)")
    parser.add_argument("--structures", default=None, help="Path to fee_structures.csv")
    parser.add_argument("--challans", default=None, help="Path to fee_challans.csv")
    parser.add_argument("--history", default=None, help="Path to payment_history.csv")
    parser.add_argument(
        "--csv-out",
        default="outputs/next_month_challan_flags.csv",
        help="Output CSV path",
    )
    parser.add_argument(
        "--md-out",
        default="outputs/admin_triage_report.md",
        help="Output Markdown report path",
    )
    args = parser.parse_args(argv)

    structures_df, challans_df, history_df = _load_inputs(
        args.structures, args.challans, args.history
    )
    triage_df = run_triage(
        fee_structures_df=structures_df,
        fee_challans_df=challans_df,
        payment_history_df=history_df,
        sim_date=args.sim_date,
        cutoff_day=args.cutoff_day,
    )

    print_console_summary(triage_df, sim_date=args.sim_date)
    csv_path = write_challan_flags_csv(triage_df, output_path=args.csv_out)
    md_path = write_admin_report_md(triage_df, sim_date=args.sim_date, output_path=args.md_out)
    print(f"\nSaved CSV flags to: {csv_path}")
    print(f"Saved Markdown report to: {md_path}")


if __name__ == "__main__":
    main()

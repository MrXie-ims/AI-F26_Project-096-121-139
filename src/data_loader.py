from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

import pandas as pd


def load_csv(path: Union[str, Path]) -> pd.DataFrame:
    """Load a CSV file into a pandas DataFrame."""
    csv_path = Path(path)
    if not csv_path.exists():
        raise FileNotFoundError(f"Required data file not found: {csv_path}")
    return pd.read_csv(csv_path)


def load_all_data(
    structures_path: Union[str, Path] = "data/fee_structures.csv",
    challans_path: Union[str, Path] = "data/fee_challans.csv",
    history_path: Optional[Union[str, Path]] = "data/payment_history.csv",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load fee structures, fee challans, and optional payment history CSVs."""
    structures_df = load_csv(structures_path)
    challans_df = load_csv(challans_path)

    if history_path is not None and Path(history_path).exists():
        history_df = load_csv(history_path)
    else:
        history_df = pd.DataFrame(
            columns=["roll_no", "billing_month", "amount_due", "amount_paid", "paid_date", "days_late"]
        )

    return structures_df, challans_df, history_df

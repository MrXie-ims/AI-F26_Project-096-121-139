from __future__ import annotations

from datetime import date, datetime
from typing import Union

import numpy as np
import pandas as pd

DateLike = Union[date, datetime, str]


def _parse_sim_date(sim_date: DateLike) -> date:
    """Parse a date, datetime, or YYYY-MM-DD string into a datetime.date."""
    if isinstance(sim_date, datetime):
        return sim_date.date()
    if isinstance(sim_date, date):
        return sim_date
    if isinstance(sim_date, str):
        return datetime.strptime(sim_date.strip(), "%Y-%m-%d").date()
    raise TypeError(f"Unsupported sim_date type: {type(sim_date).__name__}")


def _to_bool_series(series: pd.Series) -> pd.Series:
    """Convert common boolean representations in CSVs safely to bool."""
    if series.dtype == bool:
        return series
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin({"true", "1", "yes", "y", "active"})
    )


def _summarize_payment_history(history_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate historical payment behavior per student roll_no."""
    expected_cols = [
        "roll_no",
        "past_records",
        "past_late_count",
        "past_unpaid_count",
        "avg_days_late",
    ]
    if history_df is None or history_df.empty:
        return pd.DataFrame(columns=expected_cols)

    df = history_df.copy()
    df["roll_no"] = df["roll_no"].astype(str).str.strip()

    days_late = pd.to_numeric(df.get("days_late", 0), errors="coerce").fillna(0.0)
    amount_due = pd.to_numeric(df.get("amount_due", 0), errors="coerce").fillna(0.0)
    amount_paid = pd.to_numeric(df.get("amount_paid", 0), errors="coerce").fillna(0.0)
    paid_date_col = df["paid_date"] if "paid_date" in df.columns else pd.Series([""] * len(df))

    is_unpaid = (amount_due > 0) & (
        (amount_paid <= 0)
        | (
            paid_date_col.isna()
            | (paid_date_col.astype(str).str.strip().str.lower().isin({"", "none", "null", "nan"}))
        )
    )
    is_late = (~is_unpaid) & (days_late > 0)

    df["_is_late"] = is_late.astype(int)
    df["_is_unpaid"] = is_unpaid.astype(int)
    df["_days_late_pos"] = np.maximum(days_late.to_numpy(), 0.0)

    grouped = (
        df.groupby("roll_no", as_index=False)
        .agg(
            past_records=("roll_no", "count"),
            past_late_count=("_is_late", "sum"),
            past_unpaid_count=("_is_unpaid", "sum"),
            avg_days_late=("_days_late_pos", "mean"),
        )
    )
    grouped["avg_days_late"] = grouped["avg_days_late"].round(1)
    return grouped


def run_triage(
    fee_structures_df: pd.DataFrame,
    fee_challans_df: pd.DataFrame,
    payment_history_df: pd.DataFrame | None = None,
    sim_date: DateLike = "2026-12-28",
    cutoff_day: int = 28,
) -> pd.DataFrame:
    """
    Evaluate fee challans against fee structures, payment history, and a simulation date.

    Returns a DataFrame with anomaly flags, risk scores (0-100), Tier 1/2/3 classifications,
    next_month_red_entry flags, recommended actions, and priority ranks.
    """
    eval_date = _parse_sim_date(sim_date)
    is_cutoff_reached = eval_date.day >= cutoff_day

    challans = fee_challans_df.copy()
    challans["roll_no"] = challans["roll_no"].astype(str).str.strip()
    challans["class_name"] = challans["class_name"].astype(str).str.strip()

    challans["total_amount"] = pd.to_numeric(challans.get("total_amount", 0), errors="coerce").fillna(0.0)
    challans["paid_amount"] = pd.to_numeric(challans.get("paid_amount", 0), errors="coerce").fillna(0.0)

    if "remaining_amount" in challans.columns:
        challans["remaining_amount"] = pd.to_numeric(
            challans["remaining_amount"], errors="coerce"
        ).fillna(challans["total_amount"] - challans["paid_amount"])
    else:
        challans["remaining_amount"] = challans["total_amount"] - challans["paid_amount"]

    structures = fee_structures_df.copy()
    structures["class_name"] = structures["class_name"].astype(str).str.strip()
    structures["monthly_amount"] = pd.to_numeric(
        structures.get("monthly_amount", 0), errors="coerce"
    ).fillna(0.0)
    structures["due_day"] = (
        pd.to_numeric(structures.get("due_day", 10), errors="coerce")
        .fillna(10)
        .clip(1, 28)
        .astype(int)
    )
    if "is_active" in structures.columns:
        structures["_active"] = _to_bool_series(structures["is_active"])
    else:
        structures["_active"] = True

    active_classes = set(structures.loc[structures["_active"], "class_name"])
    due_day_map = (
        structures.loc[structures["_active"]]
        .groupby("class_name")["due_day"]
        .min()
        .to_dict()
    )

    challans["has_active_fee_structure"] = challans["class_name"].isin(active_classes)
    challans["due_day"] = challans["class_name"].map(due_day_map).fillna(10).astype(int)

    history_summary = _summarize_payment_history(payment_history_df)
    df = challans.merge(history_summary, on="roll_no", how="left")
    df["past_records"] = df["past_records"].fillna(0).astype(int)
    df["past_late_count"] = df["past_late_count"].fillna(0).astype(int)
    df["past_unpaid_count"] = df["past_unpaid_count"].fillna(0).astype(int)
    df["avg_days_late"] = df["avg_days_late"].fillna(0.0)

    # 1. Anomaly Gate: missing active fee structure, zero/negative total, or negative remaining
    is_anomaly = (
        (~df["has_active_fee_structure"])
        | (df["total_amount"] <= 0)
        | (df["remaining_amount"] < 0)
    )

    raw_overdue = eval_date.day - df["due_day"]
    df["days_overdue"] = np.where(
        (~is_anomaly) & (df["remaining_amount"] > 0),
        np.maximum(raw_overdue, 0),
        0,
    )

    df["unpaid_ratio"] = np.where(
        df["total_amount"] > 0,
        np.clip(df["remaining_amount"] / df["total_amount"], 0.0, 1.5),
        0.0,
    )

    # 2. Delinquency Risk Score (0-100) for non-anomaly accounts
    overdue_pts = np.clip((df["days_overdue"] / 20.0) * 35.0, 0.0, 35.0)
    unpaid_ratio_pts = np.clip(df["unpaid_ratio"] * 25.0, 0.0, 25.0)
    history_pts = np.clip(
        df["past_late_count"] * 10.0 + df["past_unpaid_count"] * 20.0,
        0.0,
        30.0,
    )
    balance_pts = np.clip((df["remaining_amount"] / 10000.0) * 10.0, 0.0, 10.0)

    raw_score = np.where(
        is_anomaly | (df["remaining_amount"] <= 0),
        0.0,
        overdue_pts + unpaid_ratio_pts + history_pts + balance_pts,
    )
    df["risk_score"] = np.round(np.clip(raw_score, 0.0, 100.0), 1)

    # 3. Classify status, risk_tier (Tier 1 / Tier 2 / Tier 3), and next_month_red_entry
    status_categories: list[str] = []
    risk_tiers: list[str] = []
    red_entry_flags: list[bool] = []
    recommended_actions: list[str] = []
    reasons: list[str] = []

    for row in df.itertuples(index=False):
        if not row.has_active_fee_structure or row.total_amount <= 0 or row.remaining_amount < 0:
            anomaly_reasons = []
            if not row.has_active_fee_structure:
                anomaly_reasons.append(f"no active fee structure for class '{row.class_name}'")
            if row.total_amount <= 0:
                anomaly_reasons.append("challan total is Rs. 0")
            if row.remaining_amount < 0:
                anomaly_reasons.append("negative remaining balance")

            status_categories.append("Setup Anomaly")
            risk_tiers.append("Anomaly")
            red_entry_flags.append(False)
            recommended_actions.append("Configure active fee structure / regenerate challan before billing")
            reasons.append("; ".join(anomaly_reasons).capitalize())

        elif row.remaining_amount == 0:
            status_categories.append("Clear")
            risk_tiers.append("None")
            red_entry_flags.append(False)
            recommended_actions.append("No action required")
            reasons.append("Challan balance is fully cleared")

        elif not is_cutoff_reached:
            status_categories.append("Early Watch")
            risk_tiers.append("Watch")
            red_entry_flags.append(False)
            recommended_actions.append(f"Monitor until day {cutoff_day} cutoff")
            reasons.append(
                f"Balance Rs. {row.remaining_amount:,.0f} open before day {cutoff_day} cutoff (score {row.risk_score})"
            )

        else:
            is_tier_3 = (
                row.risk_score >= 70.0
                or row.past_unpaid_count >= 2
                or (row.days_overdue >= 18 and row.unpaid_ratio >= 0.8 and row.past_late_count >= 1)
            )
            is_tier_2 = (
                (not is_tier_3)
                and (
                    row.risk_score >= 40.0
                    or row.past_late_count >= 2
                    or row.past_unpaid_count == 1
                )
            )

            if is_tier_3:
                status_categories.append("Delinquent - Red Entry")
                risk_tiers.append("Tier 3")
                red_entry_flags.append(True)
                recommended_actions.append("Mark Red Entry for next month; escalate to admin / guardian meeting")
                reasons.append(
                    f"High risk ({row.risk_score}/100), Rs. {row.remaining_amount:,.0f} due, "
                    f"{row.past_unpaid_count} past unpaid / {row.past_late_count} past late"
                )
            elif is_tier_2:
                status_categories.append("Delinquent - Warning")
                risk_tiers.append("Tier 2")
                red_entry_flags.append(False)
                recommended_actions.append("Issue formal warning; offer installment / clearance deadline")
                reasons.append(
                    f"Moderate-high risk ({row.risk_score}/100), Rs. {row.remaining_amount:,.0f} due, "
                    f"{row.past_late_count} past late / {row.past_unpaid_count} past unpaid"
                )
            else:
                status_categories.append("Delinquent - Grace")
                risk_tiers.append("Tier 1")
                red_entry_flags.append(False)
                recommended_actions.append("Send polite grace reminder before next billing cycle")
                reasons.append(
                    f"Lower risk ({row.risk_score}/100), Rs. {row.remaining_amount:,.0f} due, "
                    f"limited prior delinquency"
                )

    df["sim_date"] = eval_date.isoformat()
    df["status_category"] = status_categories
    df["risk_tier"] = risk_tiers
    df["next_month_red_entry"] = red_entry_flags
    df["recommended_action"] = recommended_actions
    df["triage_reason"] = reasons

    # 4. Priority ranking: Tier 3 -> Tier 2 -> Tier 1 -> Watch -> Anomaly -> Clear
    tier_order = {
        "Tier 3": 1,
        "Tier 2": 2,
        "Tier 1": 3,
        "Watch": 4,
        "Anomaly": 5,
        "None": 6,
    }
    df["_tier_rank"] = df["risk_tier"].map(tier_order).fillna(9)
    df = df.sort_values(
        by=["_tier_rank", "risk_score", "remaining_amount", "roll_no"],
        ascending=[True, False, False, True],
    ).reset_index(drop=True)

    df["priority_rank"] = np.where(
        df["risk_tier"].isin(["Tier 3", "Tier 2", "Tier 1", "Anomaly"]),
        np.arange(1, len(df) + 1),
        np.nan,
    )
    df = df.drop(columns=["_tier_rank", "has_active_fee_structure"])
    return df


if __name__ == "__main__":
    sample_structures = pd.DataFrame(
        [
            {"class_name": "Four", "fee_head": "Monthly Tuition", "monthly_amount": 5000, "due_day": 10, "is_active": True},
            {"class_name": "Five", "fee_head": "Monthly Tuition", "monthly_amount": 3000, "due_day": 10, "is_active": True},
            {"class_name": "Eight", "fee_head": "Monthly Tuition", "monthly_amount": 2500, "due_day": 10, "is_active": True},
        ]
    )

    sample_challans = pd.DataFrame(
        [
            {"challan_id": "CH-01", "roll_no": "S-101", "student_name": "Bilal Tariq", "class_name": "Four", "billing_month": "2026-12", "total_amount": 5000, "paid_amount": 5000, "remaining_amount": 0, "status": "Paid"},
            {"challan_id": "CH-02", "roll_no": "S-102", "student_name": "Zainab Noor", "class_name": "Five", "billing_month": "2026-12", "total_amount": 3000, "paid_amount": 0, "remaining_amount": 3000, "status": "Unpaid"},
            {"challan_id": "CH-03", "roll_no": "S-103", "student_name": "Hamza Raza", "class_name": "Eight", "billing_month": "2026-12", "total_amount": 2500, "paid_amount": 1000, "remaining_amount": 1500, "status": "Partial"},
            {"challan_id": "CH-04", "roll_no": "S-104", "student_name": "Hira Mahmood", "class_name": "Four", "billing_month": "2026-12", "total_amount": 5000, "paid_amount": 0, "remaining_amount": 5000, "status": "Unpaid"},
            {"challan_id": "CH-05", "roll_no": "S-105", "student_name": "Usman Farooq", "class_name": "Six", "billing_month": "2026-12", "total_amount": 0, "paid_amount": 0, "remaining_amount": 0, "status": "Unpaid"},
        ]
    )

    sample_history = pd.DataFrame(
        [
            {"roll_no": "S-101", "billing_month": "2026-11", "amount_due": 5000, "amount_paid": 5000, "paid_date": "2026-11-08", "days_late": 0},
            {"roll_no": "S-102", "billing_month": "2026-11", "amount_due": 3000, "amount_paid": 3000, "paid_date": "2026-11-12", "days_late": 2},
            {"roll_no": "S-103", "billing_month": "2026-11", "amount_due": 2500, "amount_paid": 2500, "paid_date": "2026-11-22", "days_late": 12},
            {"roll_no": "S-103", "billing_month": "2026-10", "amount_due": 2500, "amount_paid": 2500, "paid_date": "2026-11-01", "days_late": 22},
            {"roll_no": "S-104", "billing_month": "2026-11", "amount_due": 5000, "amount_paid": 0, "paid_date": "", "days_late": 20},
            {"roll_no": "S-104", "billing_month": "2026-10", "amount_due": 5000, "amount_paid": 0, "paid_date": "", "days_late": 30},
        ]
    )

    result = run_triage(
        fee_structures_df=sample_structures,
        fee_challans_df=sample_challans,
        payment_history_df=sample_history,
        sim_date="2026-12-28",
    )
    print(
        result[
            [
                "priority_rank",
                "roll_no",
                "student_name",
                "class_name",
                "remaining_amount",
                "risk_score",
                "risk_tier",
                "next_month_red_entry",
                "triage_reason",
            ]
        ].to_string(index=False)
    )
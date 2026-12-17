from __future__ import annotations

from pathlib import Path
from typing import Union

import pandas as pd


def print_console_summary(triage_df: pd.DataFrame, sim_date: str) -> None:
    """Print a concise triage summary and prioritized action table to stdout."""
    total_count = len(triage_df)
    tier_counts = triage_df["risk_tier"].value_counts().to_dict() if "risk_tier" in triage_df.columns else {}
    red_entry_count = (
        int(triage_df["next_month_red_entry"].astype(bool).sum())
        if "next_month_red_entry" in triage_df.columns
        else 0
    )

    print(f"=== Smart Fee & Risk Triage Summary (sim_date={sim_date}) ===")
    print(f"Total challans evaluated: {total_count}")
    print(
        "Tiers -> "
        f"Tier 3: {tier_counts.get('Tier 3', 0)}, "
        f"Tier 2: {tier_counts.get('Tier 2', 0)}, "
        f"Tier 1: {tier_counts.get('Tier 1', 0)}, "
        f"Watch: {tier_counts.get('Watch', 0)}, "
        f"Anomaly: {tier_counts.get('Anomaly', 0)}, "
        f"Clear: {tier_counts.get('None', 0)}"
    )
    print(f"Next-month Red Entry flags: {red_entry_count}")

    display_cols = [
        col
        for col in [
            "priority_rank",
            "roll_no",
            "student_name",
            "class_name",
            "remaining_amount",
            "risk_score",
            "risk_tier",
            "next_month_red_entry",
            "recommended_action",
        ]
        if col in triage_df.columns
    ]
    if display_cols and not triage_df.empty:
        print("\n--- Prioritized Triage Table ---")
        print(triage_df[display_cols].to_string(index=False))


def write_challan_flags_csv(
    triage_df: pd.DataFrame,
    output_path: Union[str, Path] = "outputs/next_month_challan_flags.csv",
) -> Path:
    """Write next-month challan flags and triage results to CSV."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    triage_df.to_csv(path, index=False)
    return path


def write_admin_report_md(
    triage_df: pd.DataFrame,
    sim_date: str,
    output_path: Union[str, Path] = "outputs/admin_triage_report.md",
) -> Path:
    """Write a human-readable Markdown triage report for administrators."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    tier_counts = triage_df["risk_tier"].value_counts().to_dict() if "risk_tier" in triage_df.columns else {}
    red_entry_df = (
        triage_df[triage_df["next_month_red_entry"].astype(bool)]
        if "next_month_red_entry" in triage_df.columns
        else pd.DataFrame()
    )
    anomaly_df = (
        triage_df[triage_df["risk_tier"] == "Anomaly"]
        if "risk_tier" in triage_df.columns
        else pd.DataFrame()
    )

    lines: list[str] = [
        "# Smart Fee & Risk Triage Report",
        "",
        f"- **Simulation Date:** `{sim_date}`",
        f"- **Total Challans Evaluated:** {len(triage_df)}",
        f"- **Tier 3 (Red Entry):** {tier_counts.get('Tier 3', 0)}",
        f"- **Tier 2 (Warning):** {tier_counts.get('Tier 2', 0)}",
        f"- **Tier 1 (Grace):** {tier_counts.get('Tier 1', 0)}",
        f"- **Watch:** {tier_counts.get('Watch', 0)}",
        f"- **Setup / Data Anomalies:** {tier_counts.get('Anomaly', 0)}",
        f"- **Clear:** {tier_counts.get('None', 0)}",
        "",
        "## Next-Month Red Entry Escalations",
        "",
    ]

    if red_entry_df.empty:
        lines.append("No students flagged for Next-Month Red Entry.")
    else:
        lines.append("| Roll No | Student | Class | Remaining (Rs.) | Score | Reason |")
        lines.append("| --- | --- | --- | ---: | ---: | --- |")
        for row in red_entry_df.itertuples(index=False):
            roll_no = getattr(row, "roll_no", "")
            student_name = getattr(row, "student_name", "")
            class_name = getattr(row, "class_name", "")
            remaining = getattr(row, "remaining_amount", 0)
            score = getattr(row, "risk_score", 0)
            reason = getattr(row, "triage_reason", "")
            lines.append(
                f"| {roll_no} | {student_name} | {class_name} | {remaining} | {score} | {reason} |"
            )

    lines.extend(["", "## Setup & Data Anomalies", ""])
    if anomaly_df.empty:
        lines.append("No anomalies detected.")
    else:
        for row in anomaly_df.itertuples(index=False):
            roll_no = getattr(row, "roll_no", "")
            student_name = getattr(row, "student_name", "")
            reason = getattr(row, "triage_reason", "")
            action = getattr(row, "recommended_action", "")
            lines.append(f"- **{roll_no} ({student_name}):** {reason} — *{action}*")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path

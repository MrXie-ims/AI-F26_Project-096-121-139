# Smart Fee & Risk Triage Agent

## Team

| Name | Roll Number | GitHub |
| --- | --- | --- |
| Pending (Unresponsive) | 24014119-096 | https://github.com/salmansajid727-dotcom |
| Hassan Iqbal | 24014119-121 | https://github.com/MrXie-ims |
| Subhan Minhas | 24014119-139 | https://github.com/SubhanAli-SOC |

## Idea

**One sentence:** An agent that evaluates monthly fee challans against fee structures, payment history, and a simulated cutoff date (such as the 28th) to isolate setup or zero-amount anomalies, classify defaulters into Tier 1, Tier 2, and Tier 3, and generate a next-month flag ledger and prioritized admin report.

**Who uses it and why:** School administrators and accountants managing monthly fee structures, challans, and defaulter tracking use it. Checking unpaid status with a single `if date == 28` rule is brittle because it cannot separate occasional late payers from repeat defaulters and can misclassify unbilled or zero-amount challans caused by missing fee rules.

## Agent Design

**What it perceives (input):** Local synthetic CSV files (`fee_structures.csv`, `fee_challans.csv`, and `payment_history.csv`) containing class fee amounts, due days, challan balances, and past payment records, plus a `--sim-date` CLI argument (such as `2026-12-28`).

**How it decides:** First, it checks for missing active fee structures or `Rs. 0` challans and routes them to a setup-anomaly queue rather than treating them as defaulters. For valid accounts at or past the cutoff with remaining balance, it computes delinquency risk scores from days overdue, unpaid/partial ratio, and payment history, classifying defaulters into **Tier 1 (Grace / Reminder)**, **Tier 2 (Warning / Installment Candidate)**, or **Tier 3 (Red Entry / Escalation)** and ranking follow-up priority.

**What it does (output / action):** Writes `outputs/next_month_challan_flags.csv` (with risk scores, tiers, and next-month `Red Entry` flags) and `outputs/admin_triage_report.md` (with collected vs. pending totals, anomalies, and prioritized defaulters).

### Diagram

```mermaid
flowchart TD
    A["Start: python main.py --sim-date 2026-12-28"] --> B["Perceive: load fee structures, challans, and history"]
    B --> C{"Active fee rule and balance > 0?"}
    C -- "No" --> D["Mark as setup / zero-balance anomaly"]
    C -- "Yes" --> E["Decide: compute overdue days and history score"]
    E --> F{"At or past cutoff with balance due?"}
    F -- "No" --> G["Mark Clear / On Track"]
    F -- "Yes" --> H["Assign Tier 1 / Tier 2 / Tier 3 Red Entry and rank"]
    D --> I["Write next_month_challan_flags.csv and admin_triage_report.md"]
    G --> I
    H --> I
    I --> J["Print summary and end"]

```

## Tools and Libraries

| Need | What we will use |
| --- | --- |
| Getting data | Python `csv` / `pandas` and `argparse` (`--sim-date`) on local synthetic CSVs |
| Processing & scoring | `pandas`, `numpy`, and `datetime` |
| Decision making | Deterministic risk-scoring rules and Tier 1 / Tier 2 / Tier 3 thresholds |
| Output | `outputs/next_month_challan_flags.csv`, `outputs/admin_triage_report.md`, and terminal summary |

**How to run it:**

```bash
pip install -r requirements.txt
python main.py --sim-date 2026-12-28

```

## Constraints Check

* [x] Runs from a Python script on a local computer
* [x] Does not use n8n, Zapier, GitHub Actions or a hosting service
* [x] Setup steps will be in the README and `requirements.txt` is included
* [x] No API keys are needed, so none are committed
* [x] Can be shown working in about five minutes using synthetic CSV data

## Plan

| Milestone | Goal | Owner |
| --- | --- | --- |
| 1 | Load synthetic CSVs and `--sim-date` and print parsed records | Member 1 / Hassan Iqbal |
| 2 | Anomaly checks, risk scoring, and Tier 1 / Tier 2 / Tier 3 classification | Hassan Iqbal |
| 3 | Next-month `Red Entry` CSV export, Markdown admin report, and CLI output | Member 3 |
| 4 | README, `requirements.txt`, fresh-clone test, and 5-minute demo practice | Active team members |

## Risks

| What could go wrong | What we will do about it |
| --- | --- |
| Missing fee rules or `Rs. 0` challans skew defaulter counts | Route unconfigured or zero-balance challans to a separate anomaly list first |
| Real 28th cutoff is not today during presentation | Use `--sim-date` (such as `2026-12-28`) to trigger and show the cutoff live in under five minutes |
| Team member delay or running out of time | Keep core scoring and CSV/Markdown outputs focused; redistribute or cut optional extras early |


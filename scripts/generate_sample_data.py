"""Deterministically generate the bundled sample dataset.

Two CSVs land under data/:
  sample_sprints.csv  - one row per (team, sprint) with goal + start/end
  sample_issues.csv   - issue-level rows that join into sprints

Random seed is fixed so the dataset is identical across regenerations.
Run once from repo root:
    python scripts/generate_sample_data.py
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(42)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data"
OUT.mkdir(exist_ok=True)

TEAMS = {
    "Orders-Eng": {
        "issue_prefix": "ORDERS",
        "base_velocity": 48,        # target points per sprint
        "velocity_jitter": 6,       # +/- range
        "completion_rate": 0.88,    # share of committed work that finishes
        "scope_creep_rate": 0.16,   # share of work that gets added mid-sprint
        "summary_pool": [
            "Refactor cart pricing engine",
            "Add idempotency key to checkout API",
            "Migrate order history to v3 schema",
            "Fix race condition in inventory reservation",
            "Wire up shipping rate cache",
            "Reduce N+1 queries in order list",
            "Add retries to payment authorization",
            "Surface partial-shipment status in UI",
            "Backfill missing tax_class on legacy orders",
            "Improve tracing on checkout-api",
        ],
    },
    "Payments-Eng": {
        "issue_prefix": "PAY",
        "base_velocity": 34,
        "velocity_jitter": 10,
        "completion_rate": 0.76,
        "scope_creep_rate": 0.22,
        "summary_pool": [
            "PSD2 SCA fallback flow",
            "Add Klarna provider adapter",
            "Tokenise stored cards via new vault",
            "Fix chargeback webhook idempotency",
            "Stripe API version bump",
            "Settle currency rounding on EUR payouts",
            "Refund workflow for partial captures",
            "Add fraud score field to payment events",
            "Document the 3DS retry matrix",
            "Migrate off deprecated SEPA endpoint",
        ],
    },
}

STORY_POINT_CHOICES = [1, 2, 3, 5, 5, 8, 8, 13]
SPRINT_COUNT = 12          # sprints per team
SPRINT_LENGTH_DAYS = 14
FIRST_SPRINT_START = date(2025, 9, 1)


def _sprint_dates() -> list[tuple[date, date]]:
    out: list[tuple[date, date]] = []
    for i in range(SPRINT_COUNT):
        start = FIRST_SPRINT_START + timedelta(days=i * SPRINT_LENGTH_DAYS)
        end = start + timedelta(days=SPRINT_LENGTH_DAYS - 1)
        out.append((start, end))
    return out


def _pick_status_and_completion(start: date, end: date, completion_rate: float) -> tuple[str, str]:
    if random.random() < completion_rate:
        offset = random.randint(2, SPRINT_LENGTH_DAYS - 1)
        completed = start + timedelta(days=offset)
        return "Done", completed.isoformat()
    if random.random() < 0.45:
        return "In Progress", ""
    return "To Do", ""


def _issue_summary(team_cfg: dict, counter: int) -> str:
    base = random.choice(team_cfg["summary_pool"])
    suffix = random.choice(["", f" (part {random.randint(2, 4)})", " - follow up", " - polish"])
    return f"{base}{suffix}".strip()


def build() -> None:
    sprint_rows = []
    issue_rows = []
    issue_counter = {team: 1000 for team in TEAMS}

    for team_name, cfg in TEAMS.items():
        for sprint_index, (start, end) in enumerate(_sprint_dates(), start=1):
            sprint_id = f"{cfg['issue_prefix']}-S{sprint_index:02d}"
            target = cfg["base_velocity"] + random.randint(-cfg["velocity_jitter"], cfg["velocity_jitter"])
            sprint_rows.append({
                "sprint_id": sprint_id,
                "name": f"{team_name} Sprint {sprint_index}",
                "team": team_name,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "goal": f"Hit {target} points across {team_name} commitments",
            })

            committed_points = 0
            while committed_points < target:
                points = random.choice(STORY_POINT_CHOICES)
                committed_points += points
                issue_counter[team_name] += 1
                issue_key = f"{cfg['issue_prefix']}-{issue_counter[team_name]}"
                added_at = start - timedelta(days=random.randint(0, 5))
                status, completed_at = _pick_status_and_completion(start, end, cfg["completion_rate"])
                issue_rows.append({
                    "issue_key": issue_key,
                    "summary": _issue_summary(cfg, issue_counter[team_name]),
                    "sprint_id": sprint_id,
                    "team": team_name,
                    "story_points": points,
                    "status": status,
                    "added_at": added_at.isoformat(),
                    "completed_at": completed_at,
                })

            creep_target = int(committed_points * cfg["scope_creep_rate"])
            creep_so_far = 0
            while creep_so_far < creep_target:
                points = random.choice([1, 2, 3, 3, 5])
                creep_so_far += points
                issue_counter[team_name] += 1
                issue_key = f"{cfg['issue_prefix']}-{issue_counter[team_name]}"
                added_at = start + timedelta(days=random.randint(1, SPRINT_LENGTH_DAYS - 2))
                status, completed_at = _pick_status_and_completion(start, end, cfg["completion_rate"] - 0.15)
                issue_rows.append({
                    "issue_key": issue_key,
                    "summary": _issue_summary(cfg, issue_counter[team_name]) + " [added mid-sprint]",
                    "sprint_id": sprint_id,
                    "team": team_name,
                    "story_points": points,
                    "status": status,
                    "added_at": added_at.isoformat(),
                    "completed_at": completed_at,
                })

    pd.DataFrame(sprint_rows).to_csv(OUT / "sample_sprints.csv", index=False)
    pd.DataFrame(issue_rows).to_csv(OUT / "sample_issues.csv", index=False)
    print(f"wrote {len(sprint_rows)} sprints and {len(issue_rows)} issues to {OUT}")


if __name__ == "__main__":
    build()

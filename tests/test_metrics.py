from datetime import date

import pandas as pd

from src.metrics import (
    committed_per_sprint,
    rolling_velocity,
    summary_table,
    team_overview,
    throughput_per_sprint,
    velocity_per_sprint,
)


def _make_sprint(sprint_id: str, team: str = "Orders-Eng", start: str = "2026-01-01", end: str = "2026-01-14"):
    return {
        "sprint_id": sprint_id, "name": sprint_id, "team": team,
        "start_date": date.fromisoformat(start), "end_date": date.fromisoformat(end),
        "sprint_index": int(sprint_id.split("-S")[1]) if "-S" in sprint_id else 1,
    }


def _make_issue(sprint_id, points, status, added_at, completed_at=None, committed=True, team="Orders-Eng"):
    return {
        "issue_key": f"K-{points}-{status[:1]}-{added_at}",
        "sprint_id": sprint_id, "team": team, "story_points": points,
        "status": status, "added_at": date.fromisoformat(added_at),
        "completed_at": date.fromisoformat(completed_at) if completed_at else pd.NaT,
        "committed": committed, "added_mid_sprint": not committed,
        "start_date": date(2026, 1, 1), "end_date": date(2026, 1, 14),
    }


def test_velocity_counts_only_done_items():
    issues = pd.DataFrame([
        _make_issue("S1", 5, "Done", "2026-01-01", "2026-01-05"),
        _make_issue("S1", 3, "In Progress", "2026-01-01"),
        _make_issue("S1", 8, "Done", "2026-01-01", "2026-01-10"),
    ])
    out = velocity_per_sprint(issues)
    assert out.iloc[0]["delivered_points"] == 13


def test_committed_excludes_mid_sprint_additions():
    issues = pd.DataFrame([
        _make_issue("S1", 5, "Done", "2026-01-01", "2026-01-05", committed=True),
        _make_issue("S1", 3, "Done", "2026-01-08", "2026-01-12", committed=False),
    ])
    out = committed_per_sprint(issues)
    assert out.iloc[0]["committed_points"] == 5


def test_predictability_caps_at_one():
    sprints = pd.DataFrame([_make_sprint("ORDERS-S01")])
    issues = pd.DataFrame([
        _make_issue("ORDERS-S01", 10, "Done", "2026-01-01", "2026-01-05", committed=True),
        _make_issue("ORDERS-S01", 8, "Done", "2026-01-06", "2026-01-09", committed=False),
    ])
    summary = summary_table(sprints, issues)
    assert summary.iloc[0]["predictability"] == 1.0


def test_scope_creep_ratio():
    sprints = pd.DataFrame([_make_sprint("ORDERS-S01")])
    issues = pd.DataFrame([
        _make_issue("ORDERS-S01", 10, "Done", "2026-01-01", "2026-01-05", committed=True),
        _make_issue("ORDERS-S01", 5, "Done", "2026-01-08", "2026-01-12", committed=False),
    ])
    summary = summary_table(sprints, issues)
    assert summary.iloc[0]["scope_creep"] == 0.5


def test_throughput_counts_done_issues_not_points():
    issues = pd.DataFrame([
        _make_issue("S1", 5, "Done", "2026-01-01", "2026-01-05"),
        _make_issue("S1", 13, "Done", "2026-01-02", "2026-01-09"),
        _make_issue("S1", 3, "To Do", "2026-01-01"),
    ])
    out = throughput_per_sprint(issues)
    assert out.iloc[0]["throughput"] == 2


def test_rolling_velocity_smooths_per_team():
    sprints = pd.DataFrame([_make_sprint(f"ORDERS-S0{i}") for i in range(1, 5)])
    issues = pd.DataFrame([
        _make_issue("ORDERS-S01", 10, "Done", "2026-01-01", "2026-01-05"),
        _make_issue("ORDERS-S02", 30, "Done", "2026-01-15", "2026-01-20"),
        _make_issue("ORDERS-S03", 20, "Done", "2026-01-29", "2026-02-03"),
        _make_issue("ORDERS-S04", 40, "Done", "2026-02-12", "2026-02-17"),
    ])
    summary = rolling_velocity(summary_table(sprints, issues), window=3)
    assert summary.iloc[2]["rolling_velocity"] == 20.0
    assert summary.iloc[3]["rolling_velocity"] == 30.0


def test_team_overview_aggregates_across_sprints():
    sprints = pd.DataFrame([_make_sprint(f"ORDERS-S0{i}") for i in range(1, 4)])
    issues = pd.DataFrame([
        _make_issue("ORDERS-S01", 30, "Done", "2026-01-01", "2026-01-05"),
        _make_issue("ORDERS-S02", 40, "Done", "2026-01-15", "2026-01-20"),
        _make_issue("ORDERS-S03", 50, "Done", "2026-01-29", "2026-02-03"),
    ])
    summary = summary_table(sprints, issues)
    teams = team_overview(summary)
    assert teams.iloc[0]["mean_velocity"] == 40.0
    assert teams.iloc[0]["sprints"] == 3

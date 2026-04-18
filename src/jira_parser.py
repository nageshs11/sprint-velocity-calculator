"""Read Jira-style sprint and issue exports into normalised dataframes.

The app expects two CSVs:
  - sprints CSV with columns: sprint_id, name, team, start_date, end_date, goal
  - issues  CSV with columns: issue_key, summary, sprint_id, team, story_points,
                              status, added_at, completed_at

`load_dataset` returns both frames with dates parsed and a few derived
columns the rest of the codebase relies on (sprint_index, committed flag,
added-mid-sprint flag).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import IO, Union

import pandas as pd

PathLike = Union[str, Path, IO[bytes], IO[str]]

REQUIRED_SPRINT_COLS = {"sprint_id", "name", "team", "start_date", "end_date"}
REQUIRED_ISSUE_COLS = {
    "issue_key", "sprint_id", "team", "story_points", "status", "added_at",
}


@dataclass
class Dataset:
    sprints: pd.DataFrame
    issues: pd.DataFrame


def _check_columns(df: pd.DataFrame, required: set[str], label: str) -> None:
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{label} CSV missing columns: {sorted(missing)}")


def load_sprints(source: PathLike) -> pd.DataFrame:
    df = pd.read_csv(source)
    _check_columns(df, REQUIRED_SPRINT_COLS, "sprints")
    df["start_date"] = pd.to_datetime(df["start_date"]).dt.date
    df["end_date"] = pd.to_datetime(df["end_date"]).dt.date
    df = df.sort_values(["team", "start_date"]).reset_index(drop=True)
    df["sprint_index"] = df.groupby("team").cumcount() + 1
    return df


def load_issues(source: PathLike) -> pd.DataFrame:
    df = pd.read_csv(source)
    _check_columns(df, REQUIRED_ISSUE_COLS, "issues")
    df["added_at"] = pd.to_datetime(df["added_at"]).dt.date
    df["completed_at"] = pd.to_datetime(df.get("completed_at"), errors="coerce").dt.date
    df["story_points"] = pd.to_numeric(df["story_points"], errors="coerce").fillna(0).astype(int)
    df["status"] = df["status"].fillna("To Do").astype(str)
    return df


def attach_sprint_flags(sprints: pd.DataFrame, issues: pd.DataFrame) -> pd.DataFrame:
    """Add `committed` and `added_mid_sprint` flags by joining sprint windows."""
    joined = issues.merge(
        sprints[["sprint_id", "start_date", "end_date"]],
        on="sprint_id", how="left",
    )
    joined["committed"] = joined["added_at"] <= joined["start_date"]
    joined["added_mid_sprint"] = ~joined["committed"]
    return joined


def load_dataset(sprints_source: PathLike, issues_source: PathLike) -> Dataset:
    sprints = load_sprints(sprints_source)
    issues = load_issues(issues_source)
    issues = attach_sprint_flags(sprints, issues)
    return Dataset(sprints=sprints, issues=issues)

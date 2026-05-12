"""Sprint metrics: velocity, predictability, throughput, scope creep.

Everything here operates on the merged issue frame returned by
`jira_parser.load_dataset` and the sprint frame, and returns either a
per-sprint summary or a single scalar.
"""

from __future__ import annotations

import pandas as pd

DELIVERED_STATUSES = {"Done", "Closed", "Resolved"}


def _is_delivered(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().isin(DELIVERED_STATUSES)


def velocity_per_sprint(issues: pd.DataFrame) -> pd.DataFrame:
    """Delivered story points per sprint (Done / Closed / Resolved)."""
    done = issues[_is_delivered(issues["status"])]
    out = done.groupby(["team", "sprint_id"], as_index=False)["story_points"].sum()
    return out.rename(columns={"story_points": "delivered_points"})


def committed_per_sprint(issues: pd.DataFrame) -> pd.DataFrame:
    """Points that were on the board at sprint kick-off."""
    committed = issues[issues["committed"]]
    out = committed.groupby(["team", "sprint_id"], as_index=False)["story_points"].sum()
    return out.rename(columns={"story_points": "committed_points"})


def added_mid_sprint_per_sprint(issues: pd.DataFrame) -> pd.DataFrame:
    creep = issues[issues["added_mid_sprint"]]
    out = creep.groupby(["team", "sprint_id"], as_index=False)["story_points"].sum()
    return out.rename(columns={"story_points": "added_mid_sprint_points"})


def throughput_per_sprint(issues: pd.DataFrame) -> pd.DataFrame:
    """Number of issues completed per sprint."""
    done = issues[_is_delivered(issues["status"])]
    out = done.groupby(["team", "sprint_id"], as_index=False).size()
    return out.rename(columns={"size": "throughput"})


def _predictability(row: pd.Series) -> float:
    committed = row.get("committed_points", 0) or 0
    delivered = row.get("delivered_points", 0) or 0
    if committed <= 0:
        return 0.0
    return min(delivered / committed, 1.0)


def _scope_creep(row: pd.Series) -> float:
    committed = row.get("committed_points", 0) or 0
    added = row.get("added_mid_sprint_points", 0) or 0
    if committed <= 0:
        return 0.0
    return added / committed


def summary_table(sprints: pd.DataFrame, issues: pd.DataFrame) -> pd.DataFrame:
    """Per-sprint summary frame with all the headline metrics."""
    base = sprints[["sprint_id", "team", "sprint_index", "name", "start_date", "end_date"]].copy()
    pieces = [
        velocity_per_sprint(issues),
        committed_per_sprint(issues),
        added_mid_sprint_per_sprint(issues),
        throughput_per_sprint(issues),
    ]
    out = base
    for piece in pieces:
        out = out.merge(piece, on=["team", "sprint_id"], how="left")

    for column in ["delivered_points", "committed_points", "added_mid_sprint_points", "throughput"]:
        if column not in out.columns:
            out[column] = 0
        out[column] = out[column].fillna(0).astype(int)

    out["predictability"] = out.apply(_predictability, axis=1)
    out["scope_creep"] = out.apply(_scope_creep, axis=1)
    return out.sort_values(["team", "sprint_index"]).reset_index(drop=True)


def rolling_velocity(summary: pd.DataFrame, window: int = 3) -> pd.DataFrame:
    """Add a rolling-mean velocity column per team."""
    out = summary.copy()
    out["rolling_velocity"] = (
        out.groupby("team")["delivered_points"]
        .transform(lambda s: s.rolling(window, min_periods=1).mean().round(1))
    )
    return out


def team_overview(summary: pd.DataFrame) -> pd.DataFrame:
    """One row per team: mean velocity, mean predictability, mean scope creep."""
    if summary.empty:
        return summary
    agg = summary.groupby("team").agg(
        sprints=("sprint_id", "count"),
        mean_velocity=("delivered_points", "mean"),
        velocity_stddev=("delivered_points", "std"),
        mean_predictability=("predictability", "mean"),
        mean_scope_creep=("scope_creep", "mean"),
    ).reset_index()
    agg["mean_velocity"] = agg["mean_velocity"].round(1)
    agg["velocity_stddev"] = agg["velocity_stddev"].round(1)
    agg["mean_predictability"] = agg["mean_predictability"].round(3)
    agg["mean_scope_creep"] = agg["mean_scope_creep"].round(3)
    return agg

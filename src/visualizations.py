"""Plotly chart builders. Pure functions that take frames and return figures."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


def velocity_chart(summary: pd.DataFrame) -> go.Figure:
    """Per-sprint velocity bars with a rolling-mean line on top."""
    fig = go.Figure()
    for team, group in summary.groupby("team"):
        fig.add_bar(
            x=group["sprint_index"], y=group["delivered_points"],
            name=f"{team} delivered", opacity=0.75,
        )
        fig.add_scatter(
            x=group["sprint_index"], y=group["rolling_velocity"],
            mode="lines+markers", name=f"{team} rolling avg",
            line=dict(width=3),
        )
    fig.update_layout(
        title="Velocity per sprint with rolling average",
        xaxis_title="Sprint", yaxis_title="Story points",
        barmode="group", height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig


def predictability_chart(summary: pd.DataFrame) -> go.Figure:
    """Predictability as a percentage line per team."""
    fig = go.Figure()
    for team, group in summary.groupby("team"):
        fig.add_scatter(
            x=group["sprint_index"],
            y=(group["predictability"] * 100).round(1),
            mode="lines+markers", name=team, line=dict(width=3),
        )
    fig.update_layout(
        title="Predictability over time (delivered / committed, capped at 100%)",
        xaxis_title="Sprint", yaxis_title="Predictability (%)",
        yaxis_range=[0, 105], height=380,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig


def scope_creep_chart(summary: pd.DataFrame) -> go.Figure:
    """Committed vs added-mid-sprint stacked bars per team."""
    fig = go.Figure()
    for team, group in summary.groupby("team"):
        fig.add_bar(
            x=group["sprint_index"], y=group["committed_points"],
            name=f"{team} committed",
        )
        fig.add_bar(
            x=group["sprint_index"], y=group["added_mid_sprint_points"],
            name=f"{team} added mid-sprint",
        )
    fig.update_layout(
        title="Scope: committed vs added mid-sprint",
        xaxis_title="Sprint", yaxis_title="Story points",
        barmode="stack", height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig


def burndown_chart(issues: pd.DataFrame, sprint_id: str, start, end) -> go.Figure:
    """Daily remaining story points across a single sprint window."""
    sprint_issues = issues[issues["sprint_id"] == sprint_id]
    if sprint_issues.empty:
        return go.Figure()

    days = pd.date_range(start=start, end=end, freq="D").date
    committed_points = int(sprint_issues[sprint_issues["committed"]]["story_points"].sum())

    remaining_committed = []
    remaining_with_scope = []
    for day in days:
        burned = sprint_issues[
            (sprint_issues["status"] == "Done")
            & (sprint_issues["completed_at"].notna())
            & (sprint_issues["completed_at"] <= day)
        ]["story_points"].sum()
        added_so_far = sprint_issues[
            sprint_issues["added_mid_sprint"] & (sprint_issues["added_at"] <= day)
        ]["story_points"].sum()

        remaining_committed.append(committed_points - int(burned))
        remaining_with_scope.append(committed_points + int(added_so_far) - int(burned))

    ideal = [committed_points * (1 - i / max(1, len(days) - 1)) for i in range(len(days))]

    fig = go.Figure()
    fig.add_scatter(x=days, y=ideal, mode="lines", line=dict(dash="dash", color="#adb5bd"), name="Ideal")
    fig.add_scatter(x=days, y=remaining_committed, mode="lines+markers", name="Remaining (committed only)")
    fig.add_scatter(x=days, y=remaining_with_scope, mode="lines+markers", name="Remaining (with scope creep)")
    fig.update_layout(
        title=f"Burndown - {sprint_id}",
        xaxis_title="Day", yaxis_title="Story points remaining",
        height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig

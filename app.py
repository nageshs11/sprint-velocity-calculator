"""Streamlit entry point for the sprint velocity calculator."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.forecasting import forecast_all_teams
from src.jira_parser import load_dataset
from src.metrics import rolling_velocity, summary_table, team_overview
from src.visualizations import (
    burndown_chart,
    predictability_chart,
    scope_creep_chart,
    velocity_chart,
)

DATA_DIR = Path(__file__).parent / "data"
DEFAULT_SPRINTS = DATA_DIR / "sample_sprints.csv"
DEFAULT_ISSUES = DATA_DIR / "sample_issues.csv"


st.set_page_config(
    page_title="Sprint Velocity Calculator",
    page_icon=":zap:",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def _load_default():
    return load_dataset(DEFAULT_SPRINTS, DEFAULT_ISSUES)


def _kpi_strip(summary: pd.DataFrame) -> None:
    top = st.columns(4)
    top[0].metric("Sprints in view", len(summary))
    top[1].metric("Avg velocity", f"{summary['delivered_points'].mean():.1f}")
    top[2].metric("Avg predictability", f"{summary['predictability'].mean() * 100:.0f}%")
    top[3].metric("Avg scope creep", f"{summary['scope_creep'].mean() * 100:.0f}%")


def _forecast_chart(forecast_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for _, row in forecast_df.iterrows():
        fig.add_trace(go.Scatter(
            x=[row["p10"], row["p90"]], y=[row["team"], row["team"]],
            mode="lines", line=dict(width=12, color="#74c0fc"),
            showlegend=False, hovertemplate=f"{row['team']}<br>p10-p90: {row['p10']} - {row['p90']}<extra></extra>",
        ))
        fig.add_trace(go.Scatter(
            x=[row["p50"]], y=[row["team"]], mode="markers",
            marker=dict(size=14, color="#1971c2", line=dict(color="white", width=2)),
            showlegend=False, name=row["team"],
            hovertemplate=f"{row['team']} p50: {row['p50']}<extra></extra>",
        ))
    fig.update_layout(
        title="Next-sprint capacity forecast (p10 to p90, median dot)",
        xaxis_title="Story points", height=260,
        margin=dict(l=120, r=40, t=70, b=40),
    )
    return fig


def main() -> None:
    st.title("Sprint Velocity Calculator")
    st.caption("Velocity tells you about capacity, not about effort. Use it that way.")

    st.sidebar.header("Data")
    sprints_upload = st.sidebar.file_uploader("Sprints CSV", type=["csv"], key="sprints")
    issues_upload = st.sidebar.file_uploader("Issues CSV", type=["csv"], key="issues")

    if sprints_upload is not None and issues_upload is not None:
        dataset = load_dataset(sprints_upload, issues_upload)
    else:
        dataset = _load_default()

    full_summary = rolling_velocity(summary_table(dataset.sprints, dataset.issues))
    available_teams = sorted(full_summary["team"].unique())
    team_filter = st.sidebar.multiselect("Teams", available_teams, default=available_teams)
    summary = full_summary[full_summary["team"].isin(team_filter)]

    if summary.empty:
        st.info("Select at least one team in the sidebar to see metrics.")
        return

    teams = team_overview(summary)
    _kpi_strip(summary)

    overview_tab, burndown_tab, forecast_tab, compare_tab = st.tabs(
        ["Overview", "Burndown", "Forecast", "Team compare"]
    )

    with overview_tab:
        st.plotly_chart(velocity_chart(summary), use_container_width=True)
        col1, col2 = st.columns(2)
        col1.plotly_chart(predictability_chart(summary), use_container_width=True)
        col2.plotly_chart(scope_creep_chart(summary), use_container_width=True)
        st.subheader("Per-sprint summary")
        st.dataframe(
            summary[[
                "team", "sprint_index", "name",
                "committed_points", "delivered_points", "added_mid_sprint_points",
                "rolling_velocity", "predictability", "scope_creep", "throughput",
            ]],
            use_container_width=True, hide_index=True,
        )

    with burndown_tab:
        sprint_options = summary[["sprint_id", "name", "team"]].to_dict("records")
        if not sprint_options:
            st.info("No sprints to show with the current filters.")
        else:
            labels = [f"{s['sprint_id']} - {s['name']}" for s in sprint_options]
            choice = st.selectbox("Sprint", labels)
            chosen = sprint_options[labels.index(choice)]
            sprint_row = summary[summary["sprint_id"] == chosen["sprint_id"]].iloc[0]
            fig = burndown_chart(
                dataset.issues, chosen["sprint_id"],
                sprint_row["start_date"], sprint_row["end_date"],
            )
            st.plotly_chart(fig, use_container_width=True)

    with forecast_tab:
        window = st.slider("Sprints in the resampling window", 3, 12, 6)
        forecast_df = forecast_all_teams(summary, window=window)
        st.plotly_chart(_forecast_chart(forecast_df), use_container_width=True)
        st.dataframe(forecast_df, use_container_width=True, hide_index=True)
        st.caption(
            "Bands are bootstrap percentiles from the team's own last N delivered "
            "velocities. If the window is small, the band is wide on purpose."
        )

    with compare_tab:
        st.subheader("Team overview")
        st.dataframe(teams, use_container_width=True, hide_index=True)
        st.caption(
            "Mean velocity is what you'd hear in stand-up. Stddev is what tells you "
            "whether the team can be planned around or just guessed at."
        )


if __name__ == "__main__":
    main()

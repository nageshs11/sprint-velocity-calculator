"""Streamlit entry point for the sprint velocity calculator."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.jira_parser import load_dataset
from src.metrics import rolling_velocity, summary_table, team_overview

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

    summary = rolling_velocity(summary_table(dataset.sprints, dataset.issues))
    teams = team_overview(summary)

    st.subheader("Per-team overview")
    st.dataframe(teams, use_container_width=True, hide_index=True)

    st.subheader("Per-sprint summary")
    st.dataframe(
        summary[[
            "team", "sprint_index", "name",
            "committed_points", "delivered_points", "added_mid_sprint_points",
            "rolling_velocity", "predictability", "scope_creep", "throughput",
        ]],
        use_container_width=True,
        hide_index=True,
    )


if __name__ == "__main__":
    main()

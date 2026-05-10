"""Render dashboard preview images for the README.

Produces three PNGs under screenshots/:
  - overview.png   : KPI strip plus velocity, predictability, scope creep
  - burndown.png   : one sprint's burndown with ideal / actual / scope-creep lines
  - forecast.png   : per-team Monte Carlo capacity band

Run from repo root:
    python scripts/generate_screenshots.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.forecasting import forecast_all_teams
from src.jira_parser import load_dataset
from src.metrics import rolling_velocity, summary_table

OUT = ROOT / "screenshots"
OUT.mkdir(exist_ok=True)

TEAM_COLOURS = {"Orders-Eng": "#4c6ef5", "Payments-Eng": "#fab005"}

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#dee2e6",
    "axes.labelcolor": "#212529",
    "xtick.color": "#495057",
    "ytick.color": "#495057",
    "axes.titlecolor": "#212529",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def _kpi_tile(ax, label: str, value, color: str = "#212529") -> None:
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.add_patch(patches.FancyBboxPatch(
        (0.02, 0.05), 0.96, 0.9,
        boxstyle="round,pad=0.02,rounding_size=0.04",
        linewidth=1, edgecolor="#dee2e6", facecolor="#f8f9fa",
    ))
    ax.text(0.5, 0.7, str(value), ha="center", va="center",
            fontsize=28, fontweight="bold", color=color)
    ax.text(0.5, 0.25, label, ha="center", va="center",
            fontsize=11, color="#495057")


def render_overview(summary: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(14, 8))
    gs = fig.add_gridspec(3, 4, height_ratios=[0.7, 1.6, 1.6], hspace=0.5, wspace=0.35)
    fig.suptitle("Sprint Velocity Calculator - Overview", x=0.02, ha="left",
                 fontsize=18, fontweight="bold", y=0.96)

    kpis = [
        ("Sprints in view", len(summary), "#212529"),
        ("Avg velocity", f"{summary['delivered_points'].mean():.1f}", "#1971c2"),
        ("Avg predictability", f"{summary['predictability'].mean() * 100:.0f}%", "#2e8b57"),
        ("Avg scope creep", f"{summary['scope_creep'].mean() * 100:.0f}%", "#e8590c"),
    ]
    for col, (label, value, colour) in enumerate(kpis):
        _kpi_tile(fig.add_subplot(gs[0, col]), label, value, colour)

    ax1 = fig.add_subplot(gs[1, :])
    ax1.set_title("Velocity per sprint with rolling 3-sprint average", loc="left",
                  fontweight="bold", fontsize=12)
    for team, group in summary.groupby("team"):
        ax1.bar(group["sprint_index"] + (0.2 if team == "Payments-Eng" else -0.2),
                group["delivered_points"], width=0.4,
                color=TEAM_COLOURS.get(team, "#868e96"), alpha=0.7, label=f"{team} delivered")
        ax1.plot(group["sprint_index"], group["rolling_velocity"],
                 marker="o", linewidth=2.5, color=TEAM_COLOURS.get(team, "#868e96"),
                 label=f"{team} rolling avg")
    ax1.set_xlabel("Sprint")
    ax1.set_ylabel("Story points")
    ax1.spines[["top", "right"]].set_visible(False)
    ax1.legend(loc="upper left", fontsize=9, frameon=False, ncol=2)

    ax2 = fig.add_subplot(gs[2, 0:2])
    ax2.set_title("Predictability over time", loc="left", fontweight="bold", fontsize=12)
    for team, group in summary.groupby("team"):
        ax2.plot(group["sprint_index"], (group["predictability"] * 100).round(1),
                 marker="o", linewidth=2.5, color=TEAM_COLOURS.get(team, "#868e96"), label=team)
    ax2.set_ylim(0, 110); ax2.set_xlabel("Sprint"); ax2.set_ylabel("Predictability (%)")
    ax2.spines[["top", "right"]].set_visible(False)
    ax2.legend(loc="lower right", fontsize=9, frameon=False)

    ax3 = fig.add_subplot(gs[2, 2:4])
    ax3.set_title("Scope creep ratio per sprint", loc="left", fontweight="bold", fontsize=12)
    for team, group in summary.groupby("team"):
        ax3.bar(group["sprint_index"] + (0.2 if team == "Payments-Eng" else -0.2),
                (group["scope_creep"] * 100).round(1), width=0.4,
                color=TEAM_COLOURS.get(team, "#868e96"), label=team)
    ax3.set_xlabel("Sprint"); ax3.set_ylabel("Scope creep (%)")
    ax3.spines[["top", "right"]].set_visible(False)
    ax3.legend(loc="upper right", fontsize=9, frameon=False)

    fig.savefig(OUT / "overview.png", dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", OUT / "overview.png")


def render_burndown(issues: pd.DataFrame, summary: pd.DataFrame) -> None:
    candidate = summary.sort_values("added_mid_sprint_points", ascending=False).iloc[0]
    sprint_id = candidate["sprint_id"]
    sprint_issues = issues[issues["sprint_id"] == sprint_id]
    days = pd.date_range(start=candidate["start_date"], end=candidate["end_date"], freq="D").date
    committed = int(sprint_issues[sprint_issues["committed"]]["story_points"].sum())

    remaining_committed, remaining_with_scope = [], []
    for day in days:
        burned = sprint_issues[(sprint_issues["status"] == "Done")
                               & sprint_issues["completed_at"].notna()
                               & (sprint_issues["completed_at"] <= day)]["story_points"].sum()
        added = sprint_issues[sprint_issues["added_mid_sprint"]
                              & (sprint_issues["added_at"] <= day)]["story_points"].sum()
        remaining_committed.append(committed - int(burned))
        remaining_with_scope.append(committed + int(added) - int(burned))
    ideal = [committed * (1 - i / max(1, len(days) - 1)) for i in range(len(days))]

    fig, ax = plt.subplots(figsize=(13, 6))
    fig.suptitle(f"Burndown - {sprint_id} ({candidate['team']})", x=0.02, ha="left",
                 fontsize=17, fontweight="bold", y=0.96)
    ax.plot(days, ideal, linestyle="--", color="#adb5bd", linewidth=2, label="Ideal")
    ax.plot(days, remaining_committed, marker="o", linewidth=2.5, color="#1971c2",
            label="Remaining (committed only)")
    ax.plot(days, remaining_with_scope, marker="s", linewidth=2.5, color="#e8590c",
            label="Remaining (with scope creep)")
    ax.set_xlabel("Day"); ax.set_ylabel("Story points remaining")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper right", frameon=False, fontsize=10)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=9)

    fig.savefig(OUT / "burndown.png", dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", OUT / "burndown.png")


def render_forecast(summary: pd.DataFrame) -> None:
    forecast = forecast_all_teams(summary, window=6, trials=10000)
    fig, ax = plt.subplots(figsize=(13, 4.5))
    fig.suptitle("Next-sprint capacity forecast (Monte Carlo on last 6 sprints)",
                 x=0.02, ha="left", fontsize=17, fontweight="bold", y=0.96)

    for i, row in enumerate(forecast.itertuples()):
        ax.plot([row.p10, row.p90], [i, i], linewidth=14,
                color=TEAM_COLOURS.get(row.team, "#74c0fc"), alpha=0.5,
                solid_capstyle="round")
        ax.plot(row.p50, i, marker="o", markersize=18,
                color=TEAM_COLOURS.get(row.team, "#1971c2"),
                markeredgecolor="white", markeredgewidth=2)
        ax.text(row.p90 + 1.5, i, f"p10={row.p10}   p50={row.p50}   p90={row.p90}",
                va="center", fontsize=10, color="#495057")

    ax.set_yticks(range(len(forecast)))
    ax.set_yticklabels(forecast["team"])
    ax.set_xlabel("Story points")
    ax.set_xlim(0, max(forecast["p90"]) * 1.45)
    ax.spines[["top", "right"]].set_visible(False)

    fig.savefig(OUT / "forecast.png", dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", OUT / "forecast.png")


def main() -> None:
    dataset = load_dataset(ROOT / "data" / "sample_sprints.csv",
                           ROOT / "data" / "sample_issues.csv")
    summary = rolling_velocity(summary_table(dataset.sprints, dataset.issues))
    render_overview(summary)
    render_burndown(dataset.issues, summary)
    render_forecast(summary)


if __name__ == "__main__":
    main()

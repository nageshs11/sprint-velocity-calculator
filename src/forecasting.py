"""Capacity forecast using historical velocity samples.

No ML. We resample from the team's last N sprints with replacement, run
a few thousand trials, and return the percentile spread. This is the
honest answer to 'what should we commit next sprint?' - a band of
plausible outcomes from the team's own recent track record.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DEFAULT_TRIALS = 10_000
DEFAULT_WINDOW = 6


@dataclass(frozen=True)
class ForecastBand:
    team: str
    samples_used: int
    p10: float
    p50: float
    p90: float
    mean: float


def _percentile_band(samples: np.ndarray) -> tuple[float, float, float, float]:
    p10, p50, p90 = np.percentile(samples, [10, 50, 90])
    return round(float(p10), 1), round(float(p50), 1), round(float(p90), 1), round(float(samples.mean()), 1)


def forecast_team(
    velocities: pd.Series,
    trials: int = DEFAULT_TRIALS,
    rng: np.random.Generator | None = None,
) -> tuple[float, float, float, float]:
    """Run Monte Carlo on a series of historical velocities, return (p10, p50, p90, mean)."""
    rng = rng or np.random.default_rng(seed=7)
    values = velocities.dropna().to_numpy()
    if len(values) == 0:
        return 0.0, 0.0, 0.0, 0.0
    samples = rng.choice(values, size=trials, replace=True)
    return _percentile_band(samples)


def forecast_all_teams(
    summary: pd.DataFrame,
    window: int = DEFAULT_WINDOW,
    trials: int = DEFAULT_TRIALS,
) -> pd.DataFrame:
    """Forecast next-sprint capacity for every team in the summary frame."""
    rows = []
    for team, group in summary.sort_values("sprint_index").groupby("team"):
        recent = group.tail(window)["delivered_points"]
        p10, p50, p90, mean = forecast_team(recent, trials=trials)
        rows.append(ForecastBand(
            team=team, samples_used=len(recent),
            p10=p10, p50=p50, p90=p90, mean=mean,
        ).__dict__)
    return pd.DataFrame(rows)

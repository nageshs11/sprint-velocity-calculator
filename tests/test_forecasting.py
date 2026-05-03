import numpy as np
import pandas as pd

from src.forecasting import forecast_all_teams, forecast_team


def test_forecast_team_returns_band_within_history():
    rng = np.random.default_rng(0)
    series = pd.Series([30, 40, 50, 45, 35, 42])
    p10, p50, p90, mean = forecast_team(series, trials=5000, rng=rng)
    assert series.min() <= p10 <= p50 <= p90 <= series.max()
    assert series.mean() - 2 < mean < series.mean() + 2


def test_forecast_team_with_constant_history_collapses_band():
    rng = np.random.default_rng(0)
    series = pd.Series([42] * 6)
    p10, p50, p90, mean = forecast_team(series, trials=2000, rng=rng)
    assert p10 == p50 == p90 == mean == 42.0


def test_forecast_team_empty_history_returns_zeros():
    p10, p50, p90, mean = forecast_team(pd.Series(dtype=float), trials=1000)
    assert (p10, p50, p90, mean) == (0.0, 0.0, 0.0, 0.0)


def test_forecast_all_teams_one_row_per_team():
    summary = pd.DataFrame({
        "team": ["A", "A", "A", "A", "B", "B", "B", "B"],
        "sprint_index": [1, 2, 3, 4, 1, 2, 3, 4],
        "delivered_points": [30, 35, 32, 38, 50, 55, 48, 52],
    })
    out = forecast_all_teams(summary, window=4, trials=2000)
    assert set(out["team"]) == {"A", "B"}
    assert len(out) == 2
    band_a = out[out["team"] == "A"].iloc[0]
    band_b = out[out["team"] == "B"].iloc[0]
    assert band_a["p50"] < band_b["p50"]

# Sprint Velocity Calculator

> Velocity is a planning aid, not a productivity metric. This tool treats it that way.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Streamlit](https://img.shields.io/badge/built%20with-Streamlit-ff4b4b)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-11%20passing-brightgreen)

![Overview](screenshots/overview.png)

## The problem

Velocity is the most-misused number in agile. Teams get held to it as a
target, executives read it as an effort metric, and "we hit our velocity"
becomes shorthand for "we worked hard." It is none of those things. It is
a noisy, team-local capacity signal that only tells you something useful
when you look at the spread, the predictability, and the scope that got
shovelled in mid-sprint.

This is a small Streamlit app that does that part for you. Drop in a
Jira-style sprint and issue export and it gives you velocity *plus* the
context that makes velocity honest: rolling average, predictability
(delivered / committed, capped at 100%), scope creep, throughput, a
per-sprint burndown that separates committed work from scope creep, and
a Monte-Carlo capacity forecast for next sprint based on the team's own
last six.

## What it does

- **Per-sprint summary** — velocity, committed vs delivered, scope creep
  ratio, throughput (item count), predictability percent, rolling
  3-sprint mean.
- **Per-team overview** — mean velocity, standard deviation,
  predictability, scope creep. Standard deviation is the bit most teams
  ignore and the thing that tells you whether you can plan around the
  team or just hope.
- **Burndown** — for any sprint, the ideal line plus two actuals: one
  for committed work only, one with scope creep added back in. The gap
  between those two lines is the conversation worth having at
  retrospective.
- **Capacity forecast** — Monte Carlo resample from the last N delivered
  velocities, 10k trials, p10 / p50 / p90 per team. No regression, no
  ML, no overfitting. It is exactly as smart as your last six sprints
  and no smarter.
- **Team compare** — side-by-side overview so cross-team conversations
  (or pre-PI planning) are not done from memory.

## Architecture

```mermaid
flowchart LR
    A[Sprints CSV] --> P[Jira parser]
    B[Issues CSV] --> P
    P --> M[Metrics module]
    P --> F[Forecasting module]
    M --> V[Visualizations]
    F --> V
    V --> U[Streamlit UI]
```

Four small modules under `src/`: `jira_parser` (load and normalise),
`metrics` (per-sprint and per-team calculations), `forecasting` (Monte
Carlo on historical velocities), `visualizations` (plotly figure
builders). The Streamlit `app.py` is glue.

## Quick start

```bash
git clone https://github.com/nageshs11/sprint-velocity-calculator.git
cd sprint-velocity-calculator
pip install -r requirements.txt
streamlit run app.py
```

The app boots against the bundled 24-sprint sample dataset so you can
see what the dashboard looks like before plumbing in your own Jira
export.

## Bring your own Jira export

Two CSVs, joined on `sprint_id`.

### Sprints CSV

| Column | Type | Notes |
| --- | --- | --- |
| `sprint_id` | string | Stable key shared with the issues sheet |
| `name` | string | Display name in tables |
| `team` | string | One row per (team, sprint) pair |
| `start_date` | ISO date | e.g. `2026-05-04` |
| `end_date` | ISO date | |
| `goal` | string | Optional sprint goal |

### Issues CSV

| Column | Type | Notes |
| --- | --- | --- |
| `issue_key` | string | e.g. `ORDERS-1234` |
| `summary` | string | Optional, shown in burndown drill-down |
| `sprint_id` | string | Foreign key to sprints |
| `team` | string | Should match the sprint's team |
| `story_points` | int | Empty cells treated as 0 |
| `status` | string | `Done` counts toward velocity, anything else does not |
| `added_at` | ISO date | Used to compute commitment vs scope creep |
| `completed_at` | ISO date | Used to compute burndown; empty for not-yet-done items |

If your Jira gives you a single flat export, the cleanest path is to
join it once and split into the two shapes above. A bundled sample under
`data/` shows the exact column order expected.

## Metrics explained

| Metric | Definition | What it tells you |
| --- | --- | --- |
| **Velocity** | sum of story points of `Done` issues in a sprint | Delivered capacity, *not* effort |
| **Committed points** | points on the board at sprint start (`added_at <= start_date`) | What the team signed up for |
| **Predictability** | `min(delivered / committed, 1.0)` | How honestly the team plans. Capped at 100% on purpose — a "130%" team usually has invisible scope creep |
| **Scope creep** | `added_mid_sprint / committed` | Where the planning process is leaking |
| **Throughput** | count of completed issues | Useful counter-weight when story points lie |
| **Rolling velocity** | 3-sprint moving mean of delivered points | The number you should plan against, not the latest sprint |
| **Forecast band** | Monte Carlo p10 / p50 / p90 over the last N velocities | The honest answer to "what can we commit next sprint?" |

## Screenshots

### Burndown with scope creep separated out

![Burndown](screenshots/burndown.png)

### Per-team capacity forecast

![Forecast](screenshots/forecast.png)

## Tests

```bash
pip install pytest
pytest -q
```

11 tests across metrics (velocity / predictability cap / scope creep /
throughput / rolling mean / team overview) and forecasting (band stays
inside history, collapses on a flat series, empty history is a no-op,
multi-team correctness).

## Real-world use cases

- **Sprint planning** — open the forecast tab, look at the team's p50.
  Commit there, not at the optimistic peak.
- **Retrospective** — open the burndown tab for the sprint that just
  closed. If the scope-creep line is materially above the committed
  line, the retro is about intake, not execution.
- **Executive reporting** — the team-compare table replaces the "are
  they on track" guessing game with mean / stddev / predictability /
  scope creep. Same view across teams.

## Roadmap

- Direct pull from the Jira Cloud REST API so the CSV step is optional.
- Predictability targets per team with a visual warning band.
- Export the per-sprint summary table to DOCX / PDF for reporting.
- Optional per-engineer view (off by default — see the warning below).

## A caveat I will repeat anywhere this code goes

Do not use this tool to grade people. Velocity is a team signal with
high variance, sensitive to the kind of work in flight, story-point
calibration, and who is on holiday. Used as a personal performance
metric it produces inflated estimates, padded tickets, and quiet
demoralisation. Used as a planning aid it helps the team commit to
sprints they can actually finish.

## License

MIT — see [LICENSE](LICENSE).

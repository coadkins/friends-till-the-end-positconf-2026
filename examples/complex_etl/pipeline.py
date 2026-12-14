"""
❌ Complex ETL, scheduling, and retries -- where Hamilton stops being the tool.

This module is a *deliberate anti-pattern*. The slide it renders argues that
once a pipeline grows real Extract and Load boundaries you want an external
orchestrator (Airflow, Dagster, Prefect), not an embedded dataflow.

Hamilton is superb at the **T** in ETL: every node is a pure Python function,
wired by parameter name, deterministic, testable, and cacheable. That same
design is exactly what makes the **E** and **L** awkward:

* EXTRACT (`raw_*`) reads from flaky external systems -- a REST API, a research
  Postgres, a partner CSV on SFTP. In production these calls time out,
  rate-limit, and drop connections. Hamilton runs a node once; if it raises,
  the whole ``execute()`` aborts. There is no per-node retry, no exponential
  backoff, no circuit breaker -- the things an orchestrator gives you for free.

* LOAD (`load_*`, `refresh_*`, `notify_*`) are *side effects*: they write to a
  warehouse, kick a dashboard refresh, post to Slack. Hamilton orders work only
  by *data* dependency, so to run the dashboard refresh after both warehouse
  writes we have to thread the load results through as fake inputs (see
  ``refresh_dashboard``). And there is no transaction: if ``load_warehouse_dims``
  fails after ``load_warehouse_facts`` has already committed, nothing rolls back
  and there is no way to resume from the failed node -- you re-run everything.

* SCHEDULING isn't here at all. "Every morning at 06:00, and backfill any missed
  days" lives outside the DAG, in cron or an orchestrator.

Every external-I/O node is tagged so the render can single it out:

    layer    = "extract" | "transform" | "load"   (all nodes)
    external = the outside system it touches       (extract / load only)
    retry    = "required"                          (extract / load only -- red)

The transform core is what Hamilton does better than an orchestrator; the
tagged extract and load nodes at the edges are where you'd reach for one.
"""

import numpy as np
import pandas as pd
from hamilton.function_modifiers import tag

_SEED = 6273

# Failure injection for the "no retry" demo (run.py / visualize_failure.py).
# SIMULATE_FAILURES turns the flaky external I/O on; FAIL_AT makes one chosen
# external call fail *deterministically* so the demo is reproducible. Set
# FAIL_AT to None to fail randomly at _FAIL_RATE instead.
SIMULATE_FAILURES = False
FAIL_AT = "warehouse dims"
_FAIL_RATE = 0.5

_SPECIES = np.array(["Adelie", "Gentoo", "Chinstrap"])
_ISLANDS = np.array(["Torgersen", "Biscoe", "Dream"])
_N_BIRDS = 40


def _maybe_fail(system: str) -> None:
    """Stand in for a flaky external call; raises when SIMULATE_FAILURES is on."""
    if not SIMULATE_FAILURES:
        return
    if FAIL_AT is None:
        should_fail = np.random.default_rng().random() < _FAIL_RATE
    else:
        should_fail = system == FAIL_AT
    if should_fail:
        raise ConnectionError(
            f"{system}: transient failure (timeout / rate-limit). "
            "An orchestrator would retry with backoff -- Hamilton just raised."
        )


def _tag_ids() -> np.ndarray:
    return np.array([f"N{i:02d}" for i in range(1, _N_BIRDS + 1)])


# --- Extract ---


@tag(layer="extract", external="REST API - field sensors", retry="required")
def raw_sensor_readings_api() -> pd.DataFrame:
    """EXTRACT: RFID gate-crossing events from the colony sensor API.

    Real life: paginated HTTPS, an auth token, rate limits, retries. Here we
    synthesize a day of crossings so the DAG stays runnable.
    """
    _maybe_fail("sensor API")
    rng = np.random.default_rng(_SEED)
    ids = _tag_ids()
    n = 300
    start = pd.Timestamp("2026-03-14 04:00")
    return pd.DataFrame(
        {
            "tag_id": rng.choice(ids, size=n),
            "timestamp": start + pd.to_timedelta(rng.integers(0, 12 * 60, n), unit="m"),
            "gate": rng.choice(["north", "south"], size=n),
            "direction": rng.choice(["out", "in"], size=n),
        }
    )


@tag(layer="extract", external="Postgres - colony DB", retry="required")
def raw_colony_db() -> pd.DataFrame:
    """EXTRACT: per-bird observations from the research Postgres."""
    _maybe_fail("colony Postgres")
    rng = np.random.default_rng(_SEED + 1)
    return pd.DataFrame(
        {
            "tag_id": _tag_ids(),
            "species": rng.choice(_SPECIES, size=_N_BIRDS),
            "island": rng.choice(_ISLANDS, size=_N_BIRDS),
            "observed_on": pd.Timestamp("2026-03-14"),
        }
    )


@tag(layer="extract", external="SFTP - partner CSV", retry="required")
def raw_partner_measurements_csv() -> pd.DataFrame:
    """EXTRACT: morphometrics dropped by a partner institution as a CSV."""
    _maybe_fail("partner SFTP")
    rng = np.random.default_rng(_SEED + 2)
    df = pd.DataFrame(
        {
            "tag_id": _tag_ids(),
            "bill_length_mm": rng.normal(45, 5, _N_BIRDS).round(1),
            "bill_depth_mm": rng.normal(17, 2, _N_BIRDS).round(1),
            "flipper_length_mm": rng.normal(200, 12, _N_BIRDS).round(0),
            "body_mass_g": rng.normal(4200, 800, _N_BIRDS).round(0),
        }
    )
    # Partner files are messy: blank out a few body-mass readings at random.
    holes = rng.choice(_N_BIRDS, size=4, replace=False)
    df.loc[holes, "body_mass_g"] = np.nan
    return df


# --- Transform ---


@tag(layer="transform")
def clean_sensor_readings(raw_sensor_readings_api: pd.DataFrame) -> pd.DataFrame:
    """De-duplicate and order the crossing events."""
    return (
        raw_sensor_readings_api.drop_duplicates()
        .sort_values(["tag_id", "timestamp"])
        .reset_index(drop=True)
    )


@tag(layer="transform")
def clean_observations(raw_colony_db: pd.DataFrame) -> pd.DataFrame:
    """Standardize the categorical fields and drop rows with no tag_id."""
    df = raw_colony_db.dropna(subset=["tag_id"]).copy()
    df["species"] = df["species"].str.title()
    df["island"] = df["island"].str.title()
    return df


@tag(layer="transform")
def clean_measurements(raw_partner_measurements_csv: pd.DataFrame) -> pd.DataFrame:
    """Drop rows missing the body-mass measurement."""
    return raw_partner_measurements_csv.dropna(subset=["body_mass_g"]).reset_index(
        drop=True
    )


@tag(layer="transform")
def foraging_trips(clean_sensor_readings: pd.DataFrame) -> pd.DataFrame:
    """Sessionize crossings into a per-bird foraging-trip count."""
    trips = (
        clean_sensor_readings.groupby("tag_id")
        .agg(n_crossings=("timestamp", "size"))
        .reset_index()
    )
    trips["n_trips"] = (trips["n_crossings"] // 2).clip(lower=1)
    return trips


@tag(layer="transform")
def observations_enriched(
    clean_observations: pd.DataFrame, clean_measurements: pd.DataFrame
) -> pd.DataFrame:
    """Join observations to morphometrics on tag_id."""
    return clean_observations.merge(clean_measurements, on="tag_id", how="inner")


@tag(layer="transform")
def penguin_360(
    observations_enriched: pd.DataFrame, foraging_trips: pd.DataFrame
) -> pd.DataFrame:
    """One row per bird: identity, morphometrics, and foraging behavior."""
    return observations_enriched.merge(foraging_trips, on="tag_id", how="left")


@tag(layer="transform")
def daily_colony_metrics(penguin_360: pd.DataFrame) -> pd.DataFrame:
    """Aggregate to the per-species / per-island grain the warehouse expects."""
    return (
        penguin_360.groupby(["species", "island"], as_index=False)
        .agg(
            n_birds=("tag_id", "size"),
            mean_body_mass_g=("body_mass_g", "mean"),
            mean_trips=("n_trips", "mean"),
        )
        .round({"mean_body_mass_g": 0, "mean_trips": 1})
    )


# --- Load ---


@tag(layer="load", external="Warehouse - facts", retry="required")
def load_warehouse_facts(daily_colony_metrics: pd.DataFrame) -> dict:
    """LOAD: write the metrics fact table to the warehouse (side effect)."""
    _maybe_fail("warehouse facts")
    # e.g. daily_colony_metrics.to_sql("fact_daily_colony_metrics", engine, ...)
    return {"table": "fact_daily_colony_metrics", "rows": len(daily_colony_metrics)}


@tag(layer="load", external="Warehouse - dims", retry="required")
def load_warehouse_dims(penguin_360: pd.DataFrame) -> dict:
    """LOAD: refresh the per-bird dimension table (side effect)."""
    _maybe_fail("warehouse dims")
    # e.g. penguin_360.to_sql("dim_penguin", engine, if_exists="replace")
    return {"table": "dim_penguin", "rows": len(penguin_360)}


@tag(layer="load", external="BI dashboard", retry="required")
def refresh_dashboard(load_warehouse_facts: dict, load_warehouse_dims: dict) -> dict:
    """LOAD: refresh the dashboard after both warehouse writes.

    The load results are unused; they are fake edges that force the ordering.
    """
    _maybe_fail("BI dashboard")
    return {
        "refreshed": [load_warehouse_facts["table"], load_warehouse_dims["table"]],
        "status": "ok",
    }


@tag(layer="load", external="Slack", retry="required")
def notify_slack(refresh_dashboard: dict, daily_colony_metrics: pd.DataFrame) -> dict:
    """LOAD: post the daily summary -- last, again ordered via a fake edge."""
    _maybe_fail("Slack")
    message = (
        f"Colony ETL complete: {int(daily_colony_metrics['n_birds'].sum())} birds "
        f"across {daily_colony_metrics.shape[0]} species/island groups."
    )
    return {"channel": "#penguin-ops", "message": message}

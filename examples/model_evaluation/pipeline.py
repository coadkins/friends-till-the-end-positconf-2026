"""
Evaluating custom Bayesian models, reimagined as a Hamilton DAG.

A 2x2 model grid over one synthetic dataset -- two ways to represent the
feature (binned vs. spline basis) crossed with two likelihoods (binomial
vs. ordinal):

                        ┌──► binned_features ──► ┬──► binned_binomial ──┐
    synthetic_data ──►  │                        └──► binned_ordinal ───┤
                        ├──► spline_features ──► ┌──► spline_binomial ──┤──► model_comparison
                        │                        └──► spline_ordinal ───┤
                        ├──► y_binomial ──► (binomial fits)             │
                        └──► y_ordinal ───► (ordinal fits)              ┘

Each fit is the same subroutine (fitting.py), replayed with @subdag under
its own namespace, inputs, and config -- write the pipeline once, run it
four times, and the whole grid stays visible in one DAG.
"""

import numpy as np
import pandas as pd
from hamilton.function_modifiers import source, subdag
from scipy.interpolate import BSpline
from scipy.special import expit

import fitting


# --- synthetic data -------------------------------------------------------
def synthetic_data() -> pd.DataFrame:
    """Arbitrary synthetic data: a single continuous predictor."""
    rng = np.random.default_rng(7391)
    return pd.DataFrame({"x": rng.uniform(-2, 2, 100)})


def binned_features(synthetic_data: pd.DataFrame) -> np.ndarray:
    """Feature style 1: x cut into dummy-coded bins."""
    bins = pd.cut(synthetic_data["x"], bins=5)
    return pd.get_dummies(bins, drop_first=True).to_numpy(dtype=float)


def spline_features(synthetic_data: pd.DataFrame) -> np.ndarray:
    """Feature style 2: cubic B-spline basis expansion of x."""
    x = synthetic_data["x"].to_numpy()
    interior = np.quantile(x, [1 / 3, 2 / 3])
    knots = np.concatenate(([x.min()] * 4, interior, [x.max()] * 4))
    return BSpline.design_matrix(x, knots, 3).toarray()


def _latent_propensity(synthetic_data: pd.DataFrame) -> np.ndarray:
    """Nonlinear signal both outcomes are generated from (not a node)."""
    x = synthetic_data["x"].to_numpy()
    return np.sin(1.5 * x) + 0.4 * x


def y_binomial(synthetic_data: pd.DataFrame) -> np.ndarray:
    """Binomial outcome: successes out of 10 trials."""
    rng = np.random.default_rng(4816)
    return rng.binomial(10, expit(_latent_propensity(synthetic_data)))


def y_ordinal(synthetic_data: pd.DataFrame) -> np.ndarray:
    """Ordinal outcome: noisy latent propensity cut into 4 categories."""
    rng = np.random.default_rng(9025)
    latent = _latent_propensity(synthetic_data) + rng.normal(
        0, 1.0, len(synthetic_data)
    )
    return np.digitize(latent, np.quantile(latent, [0.25, 0.5, 0.75])) + 1


# --- the 2x2 grid: one subroutine, four namespaced replays -----------------
@subdag(
    fitting,
    inputs={"features": source("binned_features"), "outcome": source("y_binomial")},
    config={"family": "binomial"},
)
def binned_binomial(fit_summary: dict) -> dict:
    """Binned features, binomial likelihood."""
    return fit_summary


@subdag(
    fitting,
    inputs={"features": source("binned_features"), "outcome": source("y_ordinal")},
    config={"family": "ordinal"},
)
def binned_ordinal(fit_summary: dict) -> dict:
    """Binned features, ordinal likelihood."""
    return fit_summary


@subdag(
    fitting,
    inputs={"features": source("spline_features"), "outcome": source("y_binomial")},
    config={"family": "binomial"},
)
def spline_binomial(fit_summary: dict) -> dict:
    """Spline features, binomial likelihood."""
    return fit_summary


@subdag(
    fitting,
    inputs={"features": source("spline_features"), "outcome": source("y_ordinal")},
    config={"family": "ordinal"},
)
def spline_ordinal(fit_summary: dict) -> dict:
    """Spline features, ordinal likelihood."""
    return fit_summary


# --- comparison -------------------------------------------------------------
def model_comparison(
    binned_binomial: dict,
    binned_ordinal: dict,
    spline_binomial: dict,
    spline_ordinal: dict,
) -> pd.DataFrame:
    """Side-by-side posterior summaries -- one node, four upstream models."""
    fits = {
        "binned_binomial": binned_binomial,
        "binned_ordinal": binned_ordinal,
        "spline_binomial": spline_binomial,
        "spline_ordinal": spline_ordinal,
    }
    return pd.DataFrame([{"model": name, **summary} for name, summary in fits.items()])

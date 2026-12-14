"""
Palmer penguins, reimagined as a Hamilton DAG.

Every function is a node; Hamilton wires them together from their names alone:

                        ┌──► penguins_bill_measures_c ──┬──► penguin_fit_bill_only ──┐
    penguin_df ──►      │                               └──► penguin_fit_full ──────┤──► fit_comparison
                        └──► flipper_length_mm_centered ──►

The `# start/end snippet <name>` comments mark the code index.qmd shows on
slides (via filters/include-snippet.lua). Edit freely: the
slides pick up changes on the next render.
"""

import palmerpenguins
import polars as pl
import polars.selectors as cs
import statsmodels.api as sm


# start snippet penguin_df
def penguin_df() -> pl.DataFrame:
    """The single, canonical input -- one dataset, loaded once."""
    return pl.from_pandas(palmerpenguins.load_penguins())
    # end snippet penguin_df


# start snippet penguins_bill_measures_c
def penguins_bill_measures_c(
    penguin_df: pl.DataFrame,
) -> pl.DataFrame:
    """Center all bill_* columns by subtracting their means."""
    bill = cs.starts_with("bill_")
    return penguin_df.select(
        (bill - bill.mean()).name.suffix("_c"),
    )
    # end snippet penguins_bill_measures_c


def flipper_length_mm_centered(penguin_df: pl.DataFrame) -> pl.Series:
    """Flipper length, mean-centered (Polars mean ignores nulls)."""
    flipper = penguin_df.get_column("flipper_length_mm")
    return flipper - flipper.mean()


def _fit(df: pl.DataFrame) -> sm.regression.linear_model.RegressionResultsWrapper:
    """OLS of body_mass_g on all remaining columns (nulls dropped)."""
    df = df.drop_nulls()
    x = sm.add_constant(df.drop("body_mass_g").to_pandas())
    y = df.get_column("body_mass_g").to_pandas()
    return sm.OLS(y, x).fit()


def penguin_fit_bill_only(
    penguin_df: pl.DataFrame,
    penguins_bill_measures_c: pl.DataFrame,
) -> sm.regression.linear_model.RegressionResultsWrapper:
    """OLS of body_mass_g on centered bill measures only."""
    return _fit(penguin_df.select("body_mass_g").hstack(penguins_bill_measures_c))


def penguin_fit_full(
    penguin_df: pl.DataFrame,
    penguins_bill_measures_c: pl.DataFrame,
    flipper_length_mm_centered: pl.Series,
) -> sm.regression.linear_model.RegressionResultsWrapper:
    """OLS of body_mass_g on centered bill measures plus centered flipper length."""
    return _fit(
        penguin_df.select("body_mass_g").hstack(
            penguins_bill_measures_c.with_columns(flipper_length_mm_centered)
        )
    )


# start snippet fit_comparison
def fit_comparison(
    penguin_fit_bill_only: sm.regression.linear_model.RegressionResultsWrapper,
    penguin_fit_full: sm.regression.linear_model.RegressionResultsWrapper,
) -> pl.DataFrame:
    """Side-by-side fit statistics -- one node, two upstream models."""
    return pl.DataFrame(
        {
            "model": ["bill_only", "full"],
            "r_squared": [penguin_fit_bill_only.rsquared, penguin_fit_full.rsquared],
            "aic": [penguin_fit_bill_only.aic, penguin_fit_full.aic],
            "bic": [penguin_fit_bill_only.bic, penguin_fit_full.bic],
        }
    )
    # end snippet fit_comparison

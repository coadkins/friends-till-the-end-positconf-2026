"""Use an R transformation in a Hamilton DAG, with a cacheable Python result."""

import palmerpenguins
import pandas as pd
import polars as pl
import rpy2_arrow.arrow as rpy2_arrow
from hamilton.function_modifiers import cache
from rpy2 import robjects as ro


def penguin_df() -> pl.DataFrame:
    """The single, canonical input -- one dataset, loaded once."""
    return pl.from_pandas(palmerpenguins.load_penguins())


@cache(format="feather")
def r_species_summary(penguin_df: pl.DataFrame) -> pd.DataFrame:
    """Summarize penguins in R and return a pandas DataFrame.

    Keep the R source inline so edits to it invalidate the cache (see README).

    The cache uses feather because ``@cache(format="parquet")`` is broken here on MacOS.
    The feather saver opens the file directly, so it works.
    """
    # Oldest compat level: plain (large) strings rather than string views,
    # which older R arrow releases cannot read.
    input_table = penguin_df.to_arrow(compat_level=pl.CompatLevel.oldest())

    summarize_in_r = ro.r(
        """
        function(penguins_tbl) {
            penguins <- as.data.frame(penguins_tbl)
            penguins <- penguins[
                !is.na(penguins$body_mass_g) & !is.na(penguins$bill_length_mm),
            ]

            counts <- aggregate(
                body_mass_g ~ species, data = penguins, FUN = length
            )
            names(counts)[2] <- "n"

            means <- aggregate(
                cbind(body_mass_g, bill_length_mm) ~ species,
                data = penguins,
                FUN = mean
            )
            names(means)[2:3] <- c(
                "mean_body_mass_g", "mean_bill_length_mm"
            )

            summary <- merge(counts, means, by = "species", sort = TRUE)
            arrow::as_arrow_table(summary)
        }
        """
    )

    print("Executing R species summary")
    # The converter maps pyarrow.Table <-> R arrow::Table through the Arrow
    # C data interface, so neither direction serializes the data.
    with rpy2_arrow.converter.context():
        output_table = summarize_in_r(input_table)
    # Cross back into an ordinary Python object that Hamilton can cache.
    return output_table.to_pandas()


def heaviest_species(r_species_summary: pd.DataFrame) -> str:
    """Consume the R result in a downstream Python node."""
    heaviest = r_species_summary.loc[r_species_summary["mean_body_mass_g"].idxmax()]
    return f"{heaviest['species']}: {heaviest['mean_body_mass_g']:.0f} g mean body mass"

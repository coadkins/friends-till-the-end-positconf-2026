"""Render a Quarto report for every penguin species found at runtime."""

import shutil
import subprocess
from pathlib import Path

import palmerpenguins
import polars as pl
from hamilton.htypes import Collect, Parallelizable

_EXAMPLE_DIR = Path(__file__).parent.resolve()
_REPORT_TEMPLATE = _EXAMPLE_DIR / "report.qmd"
_OUTPUT_DIR = _EXAMPLE_DIR / "output"
_MEASURES = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]


def penguin_df() -> pl.DataFrame:
    """The single, canonical input -- one dataset, loaded once."""
    return pl.from_pandas(palmerpenguins.load_penguins())


def penguin_species(penguin_df: pl.DataFrame) -> Parallelizable[str]:
    """Expand the DAG into one branch per species present in the data."""
    yield from penguin_df.get_column("species").drop_nulls().unique().sort()


def species_summary(
    penguin_df: pl.DataFrame,
    penguin_species: str,
) -> dict[str, str | int | float]:
    """Summarize one dynamically created species branch."""
    species_data = penguin_df.filter(pl.col("species") == penguin_species)
    means = species_data.select(
        pl.col(_MEASURES).mean().round(2).name.prefix("mean_"),
    )
    return {
        "species": penguin_species,
        "count": species_data.height,
        **means.row(0, named=True),
    }


def species_report(species_summary: dict[str, str | int | float]) -> Path:
    """Render one report in an isolated directory, safe for concurrent branches."""
    slug = str(species_summary["species"]).lower().replace(" ", "_")
    report_dir = _OUTPUT_DIR / slug
    report_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_REPORT_TEMPLATE, report_dir / "report.qmd")

    output_name = f"{slug}.html"
    command = ["quarto", "render", "report.qmd", "--output", output_name]
    for name, value in species_summary.items():
        command.extend(["--metadata", f"{name}:{value}"])
    subprocess.run(command, cwd=report_dir, check=True)
    return report_dir / output_name


def species_reports(species_report: Collect[Path]) -> list[Path]:
    """Join the dynamic branches after every species report has rendered."""
    return sorted(species_report)

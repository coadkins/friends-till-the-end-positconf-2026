"""
my-analysis, reimagined as a Hamilton DAG.

Every function is a node; Hamilton wires them together from their names alone,
so there are no numbered scripts to keep in sync.
"""

import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from hamilton.function_modifiers import config, dataloader, datasaver
from plotnine import aes, geom_line, geom_point, ggplot, ggsave, labs

from posit_conf.dag_render import git_sha

_EXAMPLE_DIR = Path(__file__).parent
_DATA = _EXAMPLE_DIR / "data" / "survey_2026-03-14.csv"


@dataloader()
def survey_data() -> tuple[pd.DataFrame, dict]:
    """Replaces the survey_final confusion: one dated file, tagged with its source."""
    survey_path = _DATA
    df = pd.read_csv(survey_path)
    metadata = {"source": survey_path.name, "git_sha": git_sha()}
    return df, metadata


def cleaned_survey(survey_data: pd.DataFrame) -> pd.DataFrame:
    """Replaces 01_clean_data.R -- one place to find the cleaning logic."""
    df = survey_data.dropna(subset=["response_time", "satisfaction"])
    # responses taking under a second are junk
    return df[df["response_time"] > 1]


def outliers(cleaned_survey: pd.DataFrame) -> pd.DataFrame:
    """The outlier decision, explicit -- not a file named 02b_..."""
    q1, q3 = cleaned_survey["response_time"].quantile([0.25, 0.75])
    iqr = q3 - q1
    mask = cleaned_survey["response_time"].between(q1 - 1.5 * iqr, q3 + 1.5 * iqr)
    return cleaned_survey[mask]


@config.when(remove_outliers=False)
def fitted_model__all_data(cleaned_survey: pd.DataFrame) -> np.ndarray:
    """Replaces 02_fit_model.R: fit satisfaction ~ response_time on all data."""
    return np.polyfit(
        cleaned_survey["response_time"], cleaned_survey["satisfaction"], 1
    )


@config.when(remove_outliers=True)
def fitted_model__no_outliers(outliers: pd.DataFrame) -> np.ndarray:
    """Replaces 02b_fit_model_no_outliers.R: same node, chosen by config."""
    return np.polyfit(outliers["response_time"], outliers["satisfaction"], 1)


def fig1_data(fitted_model: np.ndarray, cleaned_survey: pd.DataFrame) -> pd.DataFrame:
    """Fitted line over the raw points, ready for a plot."""
    return cleaned_survey.assign(
        predicted_satisfaction=np.polyval(fitted_model, cleaned_survey["response_time"])
    )


def model_summary(fitted_model: np.ndarray) -> dict:
    """What report.qmd actually needs -- no hand-copying numbers from logs."""
    slope, intercept = fitted_model
    return {"slope": float(slope), "intercept": float(intercept)}


def fig1(fig1_data: pd.DataFrame) -> ggplot:
    """Replaces 03_make_plots.R: satisfaction vs. response time, with fit.

    Returns the ggplot object; the driver decides where to save it.
    """
    plot = (
        ggplot(fig1_data, aes(x="response_time", y="satisfaction"))
        + geom_point(alpha=0.6)
        + geom_line(
            aes(y="predicted_satisfaction"),
            color="#447099",
            size=1.2,
        )
        + labs(
            title="Survey: satisfaction vs. response time",
            subtitle="Line shows the fitted model",
            x="Response time (s)",
            y="Satisfaction",
        )
    )
    return plot


_FIG1_OUT = _EXAMPLE_DIR / "output" / "fig1.png"

_REPORT_QMD = _EXAMPLE_DIR / "report.qmd"
_REPORT_OUT = _REPORT_QMD.with_suffix(".html")


@datasaver()
def quarto_render_report(model_summary: dict, fig1: ggplot) -> dict:
    """Replaces report.qmd plumbing: render the report from the DAG."""
    ggsave(fig1, _FIG1_OUT)
    subprocess.run(
        [
            "quarto",
            "render",
            str(_REPORT_QMD),
            "-P",
            f"slope:{model_summary['slope']}",
            "-P",
            f"intercept:{model_summary['intercept']}",
        ],
        check=True,
        cwd=_REPORT_QMD.parent,
    )
    return {"destination": _REPORT_OUT.name, "git_sha": git_sha()}

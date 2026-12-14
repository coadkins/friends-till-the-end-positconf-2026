"""Render the penguins DAG to examples/penguin_features/dag*.png for the slides.

The base render (dag.png) shows the full graph. Each entry in FOCUS_STATES
additionally produces dag_focus_<name>.png with every node and edge outside
the focus set grayed out, for the "In targets/Hamilton, the dataflow is
explicit/implicit" slides, which crossfade between variants as they step
through the code.
"""

from pathlib import Path

from hamilton import driver

from posit_conf.dag_render import render_focus_states, with_dpi

import pipeline

_EXAMPLE_DIR = Path(__file__).parent

# One entry per click on the slide: output suffix -> nodes kept at full
# strength. Edges stay lit if they touch a focused node.
FOCUS_STATES = {
    "input": {"penguin_df"},
    "bill": {"penguin_df", "penguins_bill_measures_c"},
    "fits": {"penguin_fit_bill_only", "penguin_fit_full", "fit_comparison"},
}

dr = driver.Builder().with_modules(pipeline).build()
digraph = dr.visualize_execution(["fit_comparison"], show_legend=False)

render_focus_states(with_dpi(digraph.source), _EXAMPLE_DIR / "dag", FOCUS_STATES)

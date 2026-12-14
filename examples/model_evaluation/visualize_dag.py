"""Render the model-evaluation DAG to examples/model_evaluation/dag*.png.

Hamilton lays out the four @subdag replays as flat, interleaved chains, so
we post-process the digraph source to wrap each namespaced subdag in a
labeled cluster box -- one box per cell of the 2x2 model grid.

The base render (dag.png) shows the full grid. Each entry in FOCUS_CELLS
additionally produces dag_focus_<cell>.png with everything outside that
cell's subdag grayed out, for the slide's crossfade.

Does not execute any nodes -- no Stan compilation required.
"""

from pathlib import Path

from hamilton import driver

from posit_conf.dag_render import (
    cluster_subdags,
    nodes_in_namespace,
    render_focus_states,
    with_dpi,
)

import pipeline

_EXAMPLE_DIR = Path(__file__).parent

# One cluster per @subdag namespace (the decorated function's name).
NAMESPACES = ["binned_binomial", "binned_ordinal", "spline_binomial", "spline_ordinal"]

# One entry per click on the slide: the subdag kept at full strength. Add
# more cells to step through the whole grid.
FOCUS_CELLS = ["binned_ordinal"]

dr = driver.Builder().with_modules(pipeline).build()
digraph = dr.visualize_execution(["model_comparison"], show_legend=False)

src = cluster_subdags(with_dpi(digraph.source), NAMESPACES)
render_focus_states(
    src,
    _EXAMPLE_DIR / "dag",
    {cell: nodes_in_namespace(src, cell) for cell in FOCUS_CELLS},
)

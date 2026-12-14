"""Render the *failure state* of the complex-ETL DAG to dag_failure.png.

Here we run the pipeline with ``pipeline.SIMULATE_FAILURES = True`` so the flaky external I/O
fires: ``load_warehouse_dims`` raises, Hamilton aborts the whole run with no
retry, and everything downstream never executes. A lifecycle hook records what
actually happened at runtime and the nodes are colored by run state:

    green -- side effect committed, and NOT rolled back (there is no transaction)
    red   -- the node that failed (no retry, no backoff)
    grey  -- never ran (the entire run stopped at the failure)
"""

import contextlib
from pathlib import Path

from hamilton import driver
from hamilton.lifecycle import NodeExecutionHook

import pipeline

pipeline.SIMULATE_FAILURES = True

_EXAMPLE_DIR = Path(__file__).parent

_GREEN = {
    "style": "filled",
    "fillcolor": "#d5f5e3",
    "color": "#186a3b",
    "penwidth": "2",
}
_RED = {
    "style": "filled",
    "fillcolor": "#f1948a",  # light enough that black node + xlabel text stay legible
    "color": "#922b21",
    "penwidth": "3",
}
_GREY = {
    "style": "filled,dashed",
    "fillcolor": "#f2f3f4",
    "color": "#aab7b8",
    "fontcolor": "#909497",
}


class RunRecorder(NodeExecutionHook):
    """Capture which nodes committed vs failed vs never ran."""

    def __init__(self):
        self.succeeded: set[str] = set()
        self.failed: set[str] = set()

    def run_before_node_execution(self, **kwargs):
        pass

    def run_after_node_execution(self, *, node_name, success, error, **kwargs):
        (self.succeeded if success else self.failed).add(node_name)


recorder = RunRecorder()
dr = driver.Builder().with_modules(pipeline).with_adapters(recorder).build()

# expected: the flaky load raises and the run dies with no retry
with contextlib.suppress(Exception):
    dr.execute(["notify_slack"])


def failure_style(*, node, node_class):
    """Color each node by what happened at runtime."""
    name = node.name
    if name in recorder.failed:
        return ({**_RED, "xlabel": "FAILED - no retry"}, node_class, None)
    if name not in recorder.succeeded:
        return ({**_GREY, "xlabel": "never ran"}, node_class, None)
    if node.tags.get("layer") == "load":
        return ({**_GREEN, "xlabel": "committed - NOT rolled back"}, node_class, None)
    return ({}, node_class, None)  # extract / transform ran fine -- Hamilton's job


# display_all_functions (not visualize_execution) so no node is painted gold as
# the "requested output" -- here notify_slack never ran, so it should read grey.
digraph = dr.display_all_functions(
    custom_style_function=failure_style,
    show_legend=False,
    graphviz_kwargs=dict(
        graph_attr=dict(
            rankdir="LR",  # extract -> transform -> load, left to right
            size="16,9",
            ratio="fill",
            nodesep="0.4",
            ranksep="0.7",
            dpi="300",
            pad="0.5",  # room so the top node's xlabel isn't clipped
            forcelabels="true",  # draw every xlabel, even the failed top node's
        )
    ),
)

if __name__ == "__main__":
    digraph.render(str(_EXAMPLE_DIR / "dag_failure"), format="png", cleanup=True)

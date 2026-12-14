"""Render the latest cached run to output/cache_run.png for the slides.

Orange outlines mark nodes served from cache; plain nodes were recomputed.
For the contrast demo: clear .hamilton_cache, run with remove_outliers=False,
switch remove_outliers to True, then run this script.

`dr.cache.view_run()` only sees runs executed in this process (Hamilton keeps
each run's graph in memory on the adapter), so we import `run` for the cached
driver -- keeping the config in exactly one place -- and execute here, where
the run's timing is under our control.
"""

from pathlib import Path

from posit_conf.dag_render import (
    SLIDE_DPI,
    append_graph_attrs,
    git_sha,
    inject_captions,
    node_captions,
    render_png,
)

_EXAMPLE_DIR = Path(__file__).parent


def style_digraph(
    src: str,
    sha: str | None = None,
    captions: dict[str, str] | None = None,
    slide_size: tuple[float, float] | None = (12.8, 7.2),
) -> str:
    """Apply the slide styling to Hamilton digraph source; return new source.

    * caption nodes carrying user tags (`captions`: node name -> xlabel text),
    * pin the remove_outliers config card beside fitted_model with a dashed edge,
    * add the git `sha` (if known) as an 18pt title, rendered at SLIDE_DPI,
    * stretch the canvas to fill a 16:9 slide frame of `slide_size` inches
      (ratio="fill"), so text ends up larger relative to the frame than on
      graphviz's natural canvas. Pass None to opt out.
    """
    src = inject_captions(src, captions or {})

    # Pin the config card beside fitted_model, the node it selects.
    assert src.endswith("}\n")
    src = (
        src[:-2]
        + "\t{ rank=same; remove_outliers; fitted_model }\n"
        + "\tremove_outliers -> fitted_model [style=dashed arrowhead=none constraint=false]\n"
        + "}\n"
    )

    # The fixed-width title label leaves the result a hair taller than 16:9.
    fill = f' ratio="fill" size="{slide_size[0]},{slide_size[1]}"' if slide_size else ""

    # Scope the 18pt size to the sha; a graph-level fontsize would enlarge
    # every node's text too.
    title = (
        ' fontname="Helvetica" labelloc="t"'
        " label=<"
        '<table border="0" cellborder="0" cellspacing="0" cellpadding="2">'
        f'<tr><td><font point-size="18"><b>git: {sha}</b></font></td></tr>'
        "</table>"
        ">"
        if sha
        else ""
    )
    return append_graph_attrs(src, f"dpi={SLIDE_DPI}{fill}{title}")


if __name__ == "__main__":
    from run import dr

    dr.execute(["quarto_render_report"])

    # view_run has no custom_style_function hook, so tag captions are
    # injected into the digraph source instead.
    styled = style_digraph(
        dr.cache.view_run().source,
        sha=git_sha(),
        captions=node_captions(dr.list_available_variables()),
    )
    render_png(styled, _EXAMPLE_DIR / "output" / "cache_run")

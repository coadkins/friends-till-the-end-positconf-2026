"""Post-processing for Hamilton digraph source, shared by the slide renders.

Every helper takes DOT source (`digraph.source`) and returns new source, so
they compose freely before a single `render_png` call:

* `append_graph_attrs` / `with_dpi`: add graph-level attributes (e.g. the
  200 dpi used by every slide render).
* `focus_digraph`: gray out everything outside a focus set, for the slides
  that crossfade between variants. Only *color* attributes are overridden --
  labels, margins, and penwidth are untouched -- so dot lays out every
  variant identically and the crossfade never makes the graph jump.
* `cluster_subdags`: wrap each @subdag namespace in a labeled cluster box.
* `node_captions` / `inject_captions`: caption nodes with their user tags.
"""

import re
import subprocess
from collections.abc import Iterable, Mapping
from pathlib import Path

from graphviz import Source

# --- DOT source parsing ----------------------------------------------------
# Node names may be namespaced by @subdag (`binned_ordinal.stan_fit`) and are
# quoted when they contain a dot; lines nested in a cluster get an extra tab.
_NAME = r'"?([\w.]+)"?'
_NODE = re.compile(rf"^\s+{_NAME} \[")
_EDGE = re.compile(rf"^\s+{_NAME} -> {_NAME}")
_CLUSTER = re.compile(r'^\tsubgraph "cluster_(\w+)" \{')
_KEYWORDS = {"graph", "node", "edge"}  # default-attribute statements, not nodes

# Hamilton's digraph always opens with this graph attribute statement.
_GRAPH_ATTRS = "compound=true concentrate=true"

# --- palette -----------------------------------------------------------------
CLUSTER_COLOR = "#9ecae1"
DIM_TEXT = "#a6a6a6"
DIM_EDGE = "#d9d9d9"
DIM_FILL = "#f5f5f5"
DIM_BORDER = "#c9c9c9"

SLIDE_DPI = 200


# --- graph attributes --------------------------------------------------------
def append_graph_attrs(src: str, attrs: str) -> str:
    """Append raw DOT `attrs` to Hamilton's graph attribute statement."""
    if _GRAPH_ATTRS not in src:
        raise ValueError(f"{_GRAPH_ATTRS!r} not found in digraph source")
    return src.replace(_GRAPH_ATTRS, f"{_GRAPH_ATTRS} {attrs}", 1)


def with_dpi(src: str, dpi: int = SLIDE_DPI) -> str:
    """Raise the render resolution so PNGs stay crisp on a projector."""
    return append_graph_attrs(src, f"dpi={dpi}")


# --- focus / dimming ---------------------------------------------------------
def _node_name(line: str) -> str | None:
    match = _NODE.match(line)
    return match.group(1) if match else None


def _dim_label(line: str) -> str:
    """Gray the HTML-like label text (wrap each <b>/<i> run in <font color>)."""
    for tag in ("b", "i"):
        line = line.replace(f"<{tag}>", f'<font color="{DIM_TEXT}"><{tag}>')
        line = line.replace(f"</{tag}>", f"</{tag}></font>")
    return line


def focus_digraph(src: str, focus: set[str]) -> str:
    """Return digraph source with everything outside `focus` grayed out.

    Edges stay lit if they touch a focused node. Clusters (see
    `cluster_subdags`) whose name is not in `focus` get a gray border and
    label. Overrides are appended as a second attribute list
    (`node [..] [..]`), which DOT allows (later values win).
    """
    out = []
    dim_cluster = False
    for line in src.splitlines():
        cluster = _CLUSTER.match(line)
        edge = _EDGE.match(line)
        node = _node_name(line)
        if cluster:
            dim_cluster = cluster.group(1) not in focus
        elif line == "\t}":
            dim_cluster = False
        elif dim_cluster and line.lstrip().startswith("label="):
            line += f' fontcolor="{DIM_TEXT}"'
        elif dim_cluster and line.lstrip().startswith("style="):
            line = line.replace(f'color="{CLUSTER_COLOR}"', f'color="{DIM_EDGE}"')
        elif edge and focus.isdisjoint(edge.groups()):
            line += f' [color="{DIM_EDGE}"]'
        elif node and node not in focus | _KEYWORDS:
            line = _dim_label(line) + f' [fillcolor="{DIM_FILL}" color="{DIM_BORDER}"]'
        out.append(line)
    return "\n".join(out) + "\n"


# --- @subdag clusters --------------------------------------------------------
def _in_namespace(name: str | None, namespace: str) -> bool:
    """True for a subdag's final node (`ns`) and its namespaced nodes (`ns.*`)."""
    return name is not None and (name == namespace or name.startswith(namespace + "."))


def nodes_in_namespace(src: str, namespace: str) -> set[str]:
    """Every node declared in one @subdag namespace, including its final node."""
    return {
        name
        for line in src.splitlines()
        if _in_namespace(name := _node_name(line), namespace)
    }


def cluster_subdags(src: str, namespaces: Iterable[str]) -> str:
    """Wrap each @subdag namespace's node declarations in a labeled cluster box.

    Hamilton lays out @subdag replays as flat, interleaved chains; one box
    per namespace makes the grid readable.
    """
    grouped: dict[str, list[str]] = {ns: [] for ns in namespaces}
    body = []
    for line in src.splitlines():
        name = _node_name(line)
        ns = next((ns for ns in grouped if _in_namespace(name, ns)), None)
        (grouped[ns] if ns else body).append(line)
    if body[-1] != "}":
        raise ValueError("digraph source does not end with a closing brace")
    body.pop()
    for ns, decls in grouped.items():
        body.append(f'\tsubgraph "cluster_{ns}" {{')
        body.append(f'\t\tlabel="{ns}"')
        body.append(f'\t\tstyle="rounded" color="{CLUSTER_COLOR}" penwidth=2')
        body.extend("\t" + decl for decl in decls)
        body.append("\t}")
    body.append("}")
    return "\n".join(body) + "\n"


# --- tag captions ------------------------------------------------------------
def _is_user_tag(key: str) -> bool:
    # Skip tags Hamilton adds itself: the `module` tag and the reserved
    # `hamilton.*` namespace (data_saver internals, config resolution, ...).
    return key != "module" and not key.startswith("hamilton.")


def tag_caption(tags: Mapping) -> str | None:
    """Caption text for a node's user tags; None if there is nothing to show.

    Materializers (`@datasaver`) show only where the artifact lands; the git
    sha belongs in the graph title rather than cluttering the node.
    """
    shown = {k: v for k, v in tags.items() if _is_user_tag(k)}
    if tags.get("hamilton.data_saver") in (True, "True"):
        shown = {k: v for k, v in shown.items() if k == "destination"}
    if not shown:
        return None
    return "\\n".join(f"{k}={v}" for k, v in shown.items())


def node_captions(nodes: Iterable) -> dict[str, str]:
    """Map node name -> caption for every node carrying user tags.

    `nodes` is any iterable of objects with `.name` and `.tags`, e.g.
    `dr.list_available_variables()`.
    """
    return {
        node.name: caption
        for node in nodes
        if (caption := tag_caption(node.tags)) is not None
    }


def inject_captions(src: str, captions: Mapping[str, str]) -> str:
    """Add an xlabel to each named node's attribute line in digraph source.

    Use this when the render has no `custom_style_function` hook, e.g.
    `dr.cache.view_run()`.
    """
    for node_name, caption in captions.items():
        for marker in (f"\t{node_name} [", f'\t"{node_name}" ['):
            start = src.find(marker)
            if start != -1:
                end = src.index("]\n", start)
                src = src[:end] + f' xlabel="{caption}"' + src[end:]
                break
        else:
            raise ValueError(f"node {node_name!r} not found in digraph source")
    return src


# --- rendering ---------------------------------------------------------------
def render_png(src: str, path: str | Path) -> None:
    """Render DOT source to `<path>.png`, removing the intermediate DOT file."""
    Source(src).render(str(path), format="png", cleanup=True)


def render_focus_states(
    src: str, base: str | Path, states: Mapping[str, set[str]]
) -> None:
    """Render `<base>.png` plus one `<base>_focus_<name>.png` per focus state."""
    render_png(src, base)
    for name, focus in states.items():
        render_png(focus_digraph(src, focus), f"{base}_focus_{name}")


# --- provenance --------------------------------------------------------------
def git_sha() -> str | None:
    """The current commit of this repo, or None outside a git checkout."""
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).parent,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None

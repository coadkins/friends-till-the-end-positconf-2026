This repository contains the source code for slides that accompanied my Posit Conf 2026 talk "Friends Till the End (to End) Growing R and Python projects into pipelines with targets and Hamilton."

In addition, `examples/` contains several cut-for-time examples that leverage Hamilton for common workflows.

# Examples

| Example | Description | Slide Reference |
| :--- | :--- | :--- |
| `cache_r/` | Hamilton cacheing for nodes generated using [`rpy2`](https://rpy2.github.io)  | Supplementary |
| `complex_etl/` | Cautionary example for ETL workflow Hamilton does not handle well out of the box | "❌ Scheduling, retries, complex ETL" |
| `dynamic_quarto/` | Generate a quarto report for every group in a dataframe using `Parallelizable`/`Collect`; `--processes` runs branches on multiple cores | Supplementary |
| `model_evaluation/` | Evaluate several parameterizations of a model using the same code with `@subdag` | "Static branching with `@subdag`" |
| `penguin_features` | Test two simple models based on [`palmerpenguins`](https://pypi.org/project/palmerpenguins/) | "A directed adélie graph"|
| `simple_example` | Simple example  | "Another day at the office" |

# Layout

- `index.qmd`, `custom.scss`: slide source and theme
- `images/`: illustrations and slide-sized DAG images
- `examples/`: the Hamilton projects whose DAGs appear in the slides
- `src/posit_conf/`: helpers shared across examples (DAG render styling,
  focus/dim variants, git sha); `uv sync` installs it into the environment
- `filters/include-snippet.lua`: pulls slide code from `# start/end snippet`
  markers in `examples/`, so the slides can't drift from the code

# Rebuild

```sh
uv sync   # also installs src/posit_conf
# re-render a DAG, e.g.
uv run python examples/penguin_features/visualize_dag.py
uv run quarto render   # writes docs/
```

Some slide images were adjusted by hand after rendering to fit the slide
dimensions, so re-running a `visualize_*.py` script will not reproduce them
exactly. These are `images/dag_16x9.png` and `images/cache_run_16x9.png`.

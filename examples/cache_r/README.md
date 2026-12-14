# Cache an R result in a Hamilton DAG

This example runs an R aggregation through `rpy2` and makes its output available
to downstream Python nodes as a pandas DataFrame. Hamilton caches that DataFrame
on disk, so an unchanged R step is skipped on later runs.

The DAG is:

```text
penguin_df -> r_species_summary -> heaviest_species
   Python           R -> Python          Python
```

## Setup

Install the Python dependencies (including `rpy2-arrow`) and the R Arrow
package (`rpy2-arrow` requires R `arrow` >= 17.0.0):

```sh
uv sync
Rscript -e 'install.packages("arrow")'
```

Then run the example twice in the same process:

```sh
uv run python examples/cache_r/run.py
```

The first cache miss prints `Executing R species summary`. The second execution
reads the R result from `.hamilton_cache` and does not print that message. The
cache also persists across separate invocations. Remove
`examples/cache_r/.hamilton_cache` to start with an empty cache.

## Why rpy2-arrow?

Arrow provides a common, in-memory representation for tabular data in both
languages, and `rpy2-arrow` hands Arrow tables across the language boundary
through the Arrow C data interface. The node performs this conversion:

1. Convert the polars input to a PyArrow table.
2. Inside `rpy2_arrow.arrow.converter.context()`, pass it to an R function,
   which receives an `arrow::Table`.
3. Transform it in R and return `arrow::as_arrow_table(summary)`.
4. The same converter turns that R table back into a PyArrow table.
5. Convert it to a pandas DataFrame in Python.

The data isn't serialized and no temporary files are needed. More importantly,
the node returns a native Python object rather than an `rpy2` proxy backed by R
memory. Hamilton's `FileResultStore` can therefore save the result for reuse.

## Why feather instead of parquet?

`@cache(format="feather")` stores the cached result as an Arrow IPC file.
Parquet would be the more common choice, but it fails here. Once R's `arrow`
package is loaded in the Python process, each pyarrow Parquet write raises
`ArrowKeyError: Attempted to register factory for scheme 'file' but that
scheme is already registered`. That happens even when pyarrow and R arrow are
the same version. Feather writes don't touch that code path.

The R source is embedded directly in `r_species_summary`, rather than hidden in
a global R object, so changes to the R code participate in Hamilton's node code
version and invalidate the cached result. Changes to `penguin_df` likewise flow
through the cache key.

`rpy2` embeds an R interpreter in the Python process; it does not spawn an
`Rscript` subprocess. The Arrow raw-vector handoff copies serialized bytes, so
this example should not be interpreted as a zero-copy integration.

# Dynamic Quarto

This example discovers penguin species at runtime and renders one HTML report per
species into `output/<species>/`.

Hamilton 1.90 implements the two dynamic-DAG roles as **type annotations**, not
literal `@parallelizable` or `@collect` decorators:

- **Parallel expansion** (`@parallelizable` conceptually): `-> Parallelizable[str]`
  on `penguin_species` creates a downstream branch for every yielded species.
- **Branch collection** (`@collect` conceptually): `Collect[Path]` on
  `species_reports` joins those branches and returns all rendered report paths.

Run from this directory:

```sh
uv run python run.py              # branches on a thread pool
uv run python run.py --processes  # branches in worker processes
```

Dynamic execution is enabled in `run.py`, and each report renders in its own
working directory, so branches never collide. The pipeline is identical in both
modes; only the remote executor changes:

- **Threads** (default): `MultiThreadingExecutor` with four workers. Each branch
  spends most of its time waiting on the `quarto render` subprocess, so threads
  are enough here.
- **Processes** (`--processes`): `MultiProcessingExecutor` with one worker per
  available logical CPU. Use this when branches do CPU-bound Python work. The
  operating system schedules workers onto cores; Hamilton does not pin them to
  specific physical cores.

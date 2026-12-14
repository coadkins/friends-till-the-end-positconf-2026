"""Build and run the dynamic species-report DAG.

Branches run on a thread pool by default; pass --processes to run them in
worker processes instead (one per logical CPU).
"""

import argparse
import os

from hamilton import driver
from hamilton.execution import executors

import pipeline


def build_driver(processes: bool = False) -> driver.Driver:
    """The species-report driver; only the remote executor differs."""
    remote = (
        executors.MultiProcessingExecutor(max_tasks=os.cpu_count() or 1)
        if processes
        else executors.MultiThreadingExecutor(max_tasks=4)
    )
    return (
        driver.Builder()
        .with_modules(pipeline)
        .enable_dynamic_execution(allow_experimental_mode=True)
        .with_local_executor(executors.SynchronousLocalTaskExecutor())
        .with_remote_executor(remote)
        .build()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--processes",
        action="store_true",
        help="render branches in worker processes instead of threads",
    )
    args = parser.parse_args()

    results = build_driver(processes=args.processes).execute(["species_reports"])
    for report in results["species_reports"]:
        print(report)

"""Run the DAG twice; the second run reuses the cached R result."""

import os
from pathlib import Path

from hamilton import driver

import pipeline

CACHE_DIR = Path(
    os.environ.get("HAMILTON_CACHE_DIR", Path(__file__).parent / ".hamilton_cache")
)

dr = driver.Builder().with_modules(pipeline).with_cache(path=CACHE_DIR).build()

if __name__ == "__main__":
    for run_number in (1, 2):
        print(f"\n--- Run {run_number} ---")
        results = dr.execute(["r_species_summary", "heaviest_species"])
        print(results["r_species_summary"].round(2).to_string(index=False))
        print(results["heaviest_species"])

    print("\nThe R message appears only when r_species_summary is recomputed.")

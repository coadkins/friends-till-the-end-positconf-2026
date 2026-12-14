"""Build the DAG and execute the pipeline end-to-end, with on-disk caching."""

from pathlib import Path

from hamilton import driver

import pipeline

CACHE_DIR = Path(__file__).parent / ".hamilton_cache"

dr = (
    driver.Builder()
    .with_modules(pipeline)
    .with_config({"remove_outliers": True})
    .with_cache(path=CACHE_DIR)
    .build()
)

if __name__ == "__main__":
    dr.execute(["quarto_render_report"])

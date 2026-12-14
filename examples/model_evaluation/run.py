"""Build the DAG, fit all four models, and print the comparison.

Run as a script (`python run.py`): pystan's stan.build() calls asyncio.run(),
which fails inside a live event loop (Jupyter/IPython/Positron console)
without nest_asyncio. The first run compiles the two Stan programs
(binomial, ordinal); sampling itself is deliberately tiny.
"""

from hamilton import driver

import pipeline

dr = driver.Builder().with_modules(pipeline).build()

results = dr.execute(["model_comparison"])
print(results["model_comparison"])

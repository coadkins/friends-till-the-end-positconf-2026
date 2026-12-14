"""Build the DAG and execute the penguins pipeline end-to-end."""

from hamilton import driver

import pipeline

dr = driver.Builder().with_modules(pipeline).build()
results = dr.execute(["fit_comparison"])
print(results["fit_comparison"])

"""Execute the complex-ETL pipeline end-to-end."""

from hamilton import driver

import pipeline

# pipeline.SIMULATE_FAILURES = True  # uncomment to demo a no-retry failure

dr = driver.Builder().with_modules(pipeline).build()

if __name__ == "__main__":
    results = dr.execute(["notify_slack"])
    print(results["notify_slack"])

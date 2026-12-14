"""The model-fitting subroutine: shared steps replayed once per grid cell.

Hamilton never sees this module directly -- pipeline.py passes it to @subdag,
which stamps out a namespaced copy per cell of the 2x2 model grid. The
`family` config key (set per subdag) selects the Stan program.
"""

import numpy as np
import stan
from hamilton.function_modifiers import config

_BINOMIAL_STAN = """
data {
  int<lower=1> N;
  int<lower=1> K;
  matrix[N, K] X;
  array[N] int<lower=0, upper=10> y;
}
parameters {
  vector[K] beta;
}
model {
  beta ~ normal(0, 2);
  y ~ binomial_logit(10, X * beta);
}
"""

_ORDINAL_STAN = """
data {
  int<lower=1> N;
  int<lower=1> K;
  matrix[N, K] X;
  array[N] int<lower=1, upper=4> y;  // four ordered categories
}
parameters {
  vector[K] beta;
  ordered[3] cutpoints;
}
model {
  beta ~ normal(0, 2);
  cutpoints ~ normal(0, 5);
  for (n in 1:N) {
    y[n] ~ ordered_logistic(X[n] * beta, cutpoints);
  }
}
"""


@config.when(family="binomial")
def stan_code__binomial() -> str:
    """Stan program with a binomial likelihood (y = successes in 10 trials)."""
    return _BINOMIAL_STAN


@config.when(family="ordinal")
def stan_code__ordinal() -> str:
    """Stan program with an ordered-logistic likelihood."""
    return _ORDINAL_STAN


def stan_data(features: np.ndarray, outcome: np.ndarray) -> dict:
    """Data dict for stan.build -- same shape for both families."""
    return {
        "N": features.shape[0],
        "K": features.shape[1],
        "X": features.tolist(),
        "y": outcome.tolist(),
    }


def stan_fit(stan_code: str, stan_data: dict) -> stan.fit.Fit:
    """Compile and sample. Kept tiny on purpose -- this DAG is for show."""
    posterior = stan.build(stan_code, data=stan_data, random_seed=8617)
    return posterior.sample(num_chains=1, num_warmup=200, num_samples=200)


def fit_summary(stan_fit: stan.fit.Fit) -> dict:
    """Posterior means of the feature weights."""
    beta = stan_fit["beta"]  # shape (K, draws)
    return {"beta_mean": np.round(beta.mean(axis=1), 3).tolist()}

"""Minimal rfopt example on a synthetic process model."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from rfopt import ForestOptimizer

rng = np.random.default_rng(0)
X = pd.DataFrame(rng.uniform(0, 1, (500, 4)), columns=["speed", "feed", "depth", "angle"])
y = ((X - [0.3, 0.6, 0.5, 0.4]) ** 2).sum(axis=1) + 0.05 * rng.normal(size=500)
rf = RandomForestRegressor(500, random_state=0).fit(X, y)

opt = ForestOptimizer(
    rf, X, y,
    bounds={"speed": (0.1, 0.9)},              # other variables: training-data range
    A_ub=[[1.0, 1.0, 0.0, 0.0]], b_ub=[0.8],   # speed + feed <= 0.8
    fixed={"angle": 0.45},                     # variable kept at a given value
)
res = opt.solve(M=10)
print(res.summary())
print(res.x_dict)

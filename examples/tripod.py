"""Reproduce the academic Tripod example (Zenodo 10.5281/zenodo.13753598) with rfopt.

Download ``Data_Set.df`` and ``Tripod_RF_bundle.rf`` from the Zenodo record into
this folder. The bundle was pickled with scikit-learn 1.2.x: load it in an
environment with ``scikit-learn<1.3`` and ``numpy<2``.

    python tripod.py            # constrained (triangle) case
    python tripod.py --free     # bounds only
"""
import pickle
import sys
import warnings

import numpy as np
import pandas as pd

from rfopt import ForestOptimizer

warnings.filterwarnings("ignore", message=".*unpickle.*")
warnings.filterwarnings("ignore", message=".*feature names.*")

rfs = pickle.load(open("Tripod_RF_bundle.rf", "rb"))      # list of 100 RandomForestRegressor
df = pd.read_pickle("Data_Set.df")
X, y = df[["X1", "X2"]], df["Y"].values

# Triangle with vertices p1, p2, p3 written as A x <= b (same rows as the original script)
p1, p2, p3 = [0, -25], [-25, 25], [25, 25]
A = np.array([[p2[1] - p1[1], p2[0] - p1[0]],
              [p3[1] - p2[1], p3[0] - p2[0]],
              [p1[1] - p3[1], p1[0] - p3[0]]], float)
b = -np.array([p1[0] * p2[1] - p2[0] * p1[1],
               p2[0] * p3[1] - p3[0] * p2[1],
               p3[0] * p1[1] - p1[0] * p3[1]], float)

constrained = "--free" not in sys.argv
rows = []
for rf in rfs:
    opt = ForestOptimizer(rf, X, y, bounds={"X1": (-100, 100), "X2": (-100, 100)},
                          **(dict(A_ub=A, b_ub=b) if constrained else {}))
    res = opt.solve(M=4)
    rows.append([res.fun_heuristic, res.fun, res.lower_bound, res.n_evaluations])

out = pd.DataFrame(rows, columns=["heuristic", "refined", "lower_bound", "evaluations"])
print(out.describe().round(4))
print("\nLast forest:\n" + res.summary())

# rfopt

Scalable, approximate optimisation of **random-forest objectives** under
**polyhedral constraints**, with an a-posteriori **optimality certificate**.

rfopt generalises the method of

> M. Leonesio, L. Fagiano, *A scalable, approximate optimization approach for
> random forests under polytopic constraints*, Information Sciences 746 (2026) 123435.
> [doi:10.1016/j.ins.2026.123435](https://doi.org/10.1016/j.ins.2026.123435)

and replaces the academic mock-up released with the paper
([Zenodo 10.5281/zenodo.13753598](https://doi.org/10.5281/zenodo.13753598)).

Given a fitted forest `R(x)` and its training data, rfopt solves

    min (or max)  R(x)
    s.t.          lb <= x <= ub,   A_ub x <= b_ub,   A_eq x = b_eq,   x_i = v_i (fixed)

and returns the best point found, a **certified lower bound** on the true optimum
(upper bound when maximising) and the resulting **gap**. The point found is not
guaranteed to be the global optimum: the gap is the honest measure of its quality.

## Installation

```bash
pip install rfopt        # requires numpy, scipy, scikit-learn (>= 1.0)
```

Development install from a clone of the repository: `pip install -e ".[test]"`.

## Quick start

```python
from rfopt import ForestOptimizer

opt = ForestOptimizer(
    rf, X, y,                                   # fitted forest + its training data (same row order)
    bounds={"speed": (0.1, 0.9)},               # other variables: training-data range
    A_ub=[[1, 1, 0, 0]], b_ub=[0.8],            # speed + feed <= 0.8
    fixed={"angle": 0.45},                      # variables held at a given value
    sense="min",
)
res = opt.solve(M=10)
print(res.summary())
res.x, res.fun, res.lower_bound, res.gap, res.x_dict
```

One-liner: `optimize_forest(rf, X, y, A_ub=A, b_ub=b, M=10)`.

### Inputs

| argument | meaning |
|---|---|
| `model` | fitted `RandomForestRegressor`, `ExtraTreesRegressor`, or a list of fitted `DecisionTreeRegressor` |
| `X, y` | training data **in the order used for fitting** (needed to rebuild the bootstrap sets). `X` may be a DataFrame: then variables can be referred to by name. If `y` is `None` the forest prediction at the samples ranks them |
| `bounds` | `None` (data range), `(lb, ub)`, array `(d, 2)`, `scipy.optimize.Bounds`, or `{name: (lb, ub)}` |
| `A_ub, b_ub` / `A_eq, b_eq` | linear inequalities / equalities |
| `constraints` | `scipy.optimize.LinearConstraint` (or list), `lb <= A x <= ub` |
| `fixed` | `{name_or_index: value}` |
| `sense` | `"min"` or `"max"` |

### `solve()` options

| option | default | meaning |
|---|---|---|
| `M` | 10 | number of accepted anchor samples (paper: *M*). Theorem 1: the first *M* samples cover ≈ 1 − 0.37^M of the trees |
| `anchor` | `"leaf"` | `"leaf"`: each tree is represented by the best in-bag sample inside its optimal leaf meeting *F*; anchors visited by number of represented trees. `"sample"`: the paper's rule (best in-bag sample, anchors visited by target) |
| `n_proj` | 10 | max projections on *leaf ∩ F* per anchor (paper: *n_p*) |
| `eps` | paper rule | compatibility radius in the weighted metric; default `max(eps, min distance between samples)`; displacement on fixed variables is not counted |
| `center` | `"analytic"` | `"analytic"` or `"chebyshev"` centre of polytopes |
| `weights` | `"range"` | metric for projections/ε: 1/data-range (unit-free), `None` (Euclidean) or array |
| `polish` | `True` | refinement by exact line searches (below); `False` = heuristic only (with `anchor="sample"`: the paper's method) |
| `certify` | `True` | compute lower bound and gap |

### Output (`OptimizationResult`)

`x`, `fun`, `lower_bound`, `gap`, `rel_gap`, `trees_at_optimum` (fraction of trees
whose value at `x` equals their own constrained minimum), `x_heuristic`,
`fun_heuristic` (before refinement), all `candidates` with their values, type
(`candidate_kinds`) and anchor sample, `n_evaluations`, `timing`, `summary()`.

## Method

**Heuristic (paper, Algorithms 1–2, generalised).** Samples are scanned as anchors
(order set by `anchor`, see below). For sample *k*, the leaves containing *x_k* in the trees whose bootstrap
set contains *k* are intersected (X̂_k, which always contains *x_k*). The sample is
*compatible* if one of its leaves meets *F* and either X̂_k ∩ F ≠ ∅ or dist(x_k, F) ≤ ε.
For each compatible sample the candidates are: the analytic centre of X̂_k ∩ F,
*x_k* itself (if feasible) or its projection on *F*, the projections on
*leaf ∩ F* (≤ n_proj), and the centre of the intersection of the leaves of the trees
represented by *k* (Algorithm 1). All candidates are evaluated on the forest.

**Anchoring and leaf size.** The paper assumes unit leaves: then the optimal leaf of a
tree is the leaf of its best in-bag sample. With larger leaves (`min_samples_leaf > 1`,
limited depth, ...) a leaf is worth the mean of its samples, and the lowest leaf need
not contain the best sample. With `anchor="leaf"` (default) every tree is first
associated with its optimal leaf among those meeting *F* (the same leaves used by the
certificate), represented by the best in-bag sample inside it; trees sharing a
representative are grouped and their optimal leaves intersected. For unit leaves and no
constraints this is exactly Algorithm 1; it also uses the constraints when choosing the
leaves. Theorems 1–2 of the paper are proved for unit leaves only.

**Certificate.** For every tree, the smallest leaf value among the leaves whose
box meets *F* is found (box tests, LP only when needed). Their weighted mean is a
valid lower bound on min_F R(x); `gap = fun − lower_bound` costs a fraction of a second.
With `bootstrap=False` and unit leaves (ExtraTrees default) the bound is attained
at the best sample: the gap is zero and the solution is provably optimal.

**Refinement.** The refinement starts from the best candidates of the heuristic and
only accepts moves that lower the objective. Along any line the forest is piecewise
constant: rfopt computes the exact profile of the whole forest on the feasible segment
(all trees traversed at once, splitting the segment at the thresholds) and moves to the
best piece, i.e. each line search returns the global minimum *along that line*.
Directions: free coordinates, the same directions projected on the active constraints,
and a few random directions; repeated until no direction improves. Overall this is a
local search: the result is a local optimum with respect to those directions, not the
global optimum. Only when *F* is one-dimensional (e.g. d − 1 independent equalities or
fixed variables) is a single line search the exact global optimum.

### What changed with respect to the mock-up

* any number of features, any polytope, equalities and fixed variables (eliminated
  through a null-space parametrisation), maximisation, DataFrames and names;
* bootstrap sets read from scikit-learn (or rebuilt from the tree seeds for old
  versions) instead of comparing predictions with targets, with a consistency check;
  leaves with several samples, `max_samples`, ExtraTrees are supported;
* fully vectorised tree traversal and leaf boxes (no per-sample `decision_path`
  loops, no 4-D bound tensors); no hard-coded normalisation;
* Newton analytic centre and SLSQP projections instead of `trust-constr`;
* lower bound, gap, refinement by exact line searches and leaf-based anchoring (new).

## Validation

Tripod example of the paper (100 forests of 25 trees, `M = 4`), against a
1000 × 1000 grid:

| case | mean error, heuristic | mean error, refined | wrong basin (heur. / refined) | certified gap |
|---|---|---|---|---|
| bounds only | 4.1 % | 0.09 % | 20 / 4 of 100 | 20 % |
| triangle constraint | 0.0 % | 0.0 % | 0 / 0 of 100 | 1.0 % |

The lower bound never exceeded the grid optimum. Synthetic 12-D problem, 1000
trees, 1000 samples: rfopt 0.792 in 1.6 s vs differential evolution 0.793 in 35 s;
with three random linear constraints 0.906 in 4.9 s vs 0.909 in 33 s
(same 2-core machine).

Leaf size (8 synthetic multimodal functions, d = 6, N = 600, 300 trees; error of the
heuristic without refinement, in % of the target range, w.r.t. the best value found by any
method; `leaf` vs `sample` anchoring):

| `min_samples_leaf` | 1 | 3 | 5 | 10 |
|---|---|---|---|---|
| bounds only | 0.64 / 0.64 | 2.57 / 2.70 | 2.20 / 2.42 | 1.18 / 1.50 |
| 2 linear constraints | 7.9 / 10.2 | 4.9 / 7.3 | 4.1 / 6.8 | 3.1 / 5.6 |

With constraints, leaf anchoring also needs about 40 % fewer evaluations. After the
refinement the two modes are statistically similar (errors ≤ 2.4 %).

`pytest tests` runs the test-suite (predictions identical to scikit-learn,
exactness of the line profile, constraints, equalities, fixed variables,
maximisation, ExtraTrees optimality, multi-sample leaves).

## Limitations

* The heuristic has no a-priori guarantee; the reported gap is the honest measure
  of quality. The lower bound is often loose for bagged forests (it is attained only
  if all trees agree): use it as a certificate, not as an estimate of the error.
* Averaging ensembles only (RF, ExtraTrees); gradient boosting is not supported yet.
* Continuous variables; integer/categorical variables are not handled natively.
* `X, y` must be the training set in the original order; otherwise all samples are
  treated as in-bag (a warning is raised) and the heuristic degrades gracefully.

## Documentation

User manual in [English](https://github.com/stiima-dasm/rfopt/blob/main/docs/rfopt_manual.pdf) and
[Italian](https://github.com/stiima-dasm/rfopt/blob/main/docs/rfopt_manuale.pdf) (`docs/` folder).
To rebuild them after changing the tool:

```bash
pip install -e ".[docs]"
python docs/manual/figures_en.py && python docs/manual/manual_en.py
python docs/manual/figures_it.py && python docs/manual/manual_it.py
```

## Citation

Please cite the Information Sciences paper above when using rfopt.

## License

MIT License, © 2026 Consiglio Nazionale delle Ricerche (CNR-STIIMA). See [LICENSE](https://github.com/stiima-dasm/rfopt/blob/main/LICENSE).

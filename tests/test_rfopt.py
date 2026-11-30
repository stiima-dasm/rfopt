import numpy as np
import pandas as pd
import pytest
from scipy.optimize import LinearConstraint
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor

from rfopt import ForestOptimizer, TreeEnsemble, optimize_forest


@pytest.fixture(scope="module")
def data():
    rng = np.random.default_rng(0)
    X = rng.uniform(-1, 1, (250, 3))
    y = (X[:, 0] - 0.4) ** 2 + (X[:, 1] + 0.2) ** 2 + 0.5 * np.abs(X[:, 2]) + 0.02 * rng.normal(size=250)
    rf = RandomForestRegressor(80, random_state=0).fit(X, y)
    return X, y, rf


def _random_min(rf, F, n=100_000, seed=1):
    rng = np.random.default_rng(seed)
    Z = rng.uniform(F.lb, F.ub, (n, len(F.lb)))
    ok = np.array([F.contains(z) for z in Z]) if not F.box_only else np.ones(n, bool)
    return rf.predict(Z[ok]).min()


def test_prediction_matches_sklearn(data):
    X, y, rf = data
    Z = np.random.default_rng(2).uniform(-2, 2, (3000, 3))
    assert np.allclose(TreeEnsemble.from_model(rf).predict(Z), rf.predict(Z), atol=1e-12)


def test_line_profile_exact(data):
    X, y, rf = data
    ens = TreeEnsemble.from_model(rf)
    rng = np.random.default_rng(3)
    for _ in range(5):
        x, v = rng.uniform(-1, 1, 3), rng.normal(size=3)
        B, vals = ens.line_profile(x, v, -1.0, 1.0)
        mids = 0.5 * (B[:-1] + B[1:])
        assert np.allclose(vals, rf.predict(x + mids[:, None] * v), atol=1e-9)


def test_unconstrained_bound_and_quality(data):
    X, y, rf = data
    opt = ForestOptimizer(rf, X, y)
    r = opt.solve()
    assert opt.inbag_known
    assert r.lower_bound <= r.fun + 1e-12
    assert abs(rf.predict(r.x[None])[0] - r.fun) < 1e-12
    assert r.fun <= _random_min(rf, opt.F) + 1e-12


def test_polytope_constraints(data):
    X, y, rf = data
    A = np.array([[1.0, 1.0, 0.0], [-1.0, 0.0, 1.0]])
    b = np.array([0.0, 0.3])
    opt = ForestOptimizer(rf, X, y, A_ub=A, b_ub=b)
    r = opt.solve()
    assert np.all(A @ r.x <= b + 1e-7)
    assert r.lower_bound <= r.fun + 1e-12
    assert r.fun <= _random_min(rf, opt.F, 200_000) + 1e-12


def test_equality_fixed_and_linearconstraint(data):
    X, y, rf = data
    lc = LinearConstraint([[1.0, -1.0, 0.0]], 0.1, 0.1)       # x0 - x1 = 0.1
    r = optimize_forest(rf, X, y, constraints=lc, fixed={2: 0.25}, M=5)
    assert abs(r.x[0] - r.x[1] - 0.1) < 1e-7 and abs(r.x[2] - 0.25) < 1e-12
    assert r.lower_bound <= r.fun + 1e-12
    t = np.linspace(-1, 1, 4001)                               # exact check on the 1-D feasible line
    pts = np.c_[t, t - 0.1, np.full_like(t, 0.25)]
    pts = pts[(pts[:, 1] >= X[:, 1].min()) & (pts[:, 0] <= X[:, 0].max()) & (pts[:, 0] >= X[:, 0].min())]
    assert r.fun <= rf.predict(pts).min() + 1e-12


def test_maximisation(data):
    X, y, rf = data
    r = ForestOptimizer(rf, X, y, sense="max").solve()
    assert r.lower_bound >= r.fun - 1e-12            # an upper bound when maximising
    assert r.fun >= rf.predict(X).max() - 1e-12


def test_dataframe_names(data):
    X, y, rf_ = data
    Xd = pd.DataFrame(X, columns=["speed", "feed", "angle"])
    rf = RandomForestRegressor(50, random_state=0).fit(Xd, y)
    r = ForestOptimizer(rf, Xd, y, bounds={"speed": (-0.5, 0.5)}, fixed={"angle": 0.0}).solve()
    assert set(r.x_dict) == {"speed", "feed", "angle"}
    assert -0.5 - 1e-9 <= r.x_dict["speed"] <= 0.5 + 1e-9 and r.x_dict["angle"] == 0.0


def test_extratrees_is_exact(data):
    X, y, _ = data
    et = ExtraTreesRegressor(60, random_state=0).fit(X, y)   # bootstrap=False, unit leaves
    r = ForestOptimizer(et, X, y).solve(polish=False)
    assert r.gap <= 1e-12 and abs(r.fun - y.min()) < 1e-9


def test_multi_sample_leaves(data):
    X, y, _ = data
    rf = RandomForestRegressor(60, min_samples_leaf=5, max_samples=0.7, random_state=0).fit(X, y)
    opt = ForestOptimizer(rf, X, y)
    r = opt.solve()
    assert opt.inbag_known and r.lower_bound <= r.fun + 1e-12
    assert r.fun <= _random_min(rf, opt.F) + 1e-12


def test_wrong_training_set_warns(data):
    X, y, rf = data
    with pytest.warns(UserWarning):
        opt = ForestOptimizer(rf, X[::-1].copy(), y[::-1].copy())
    assert not opt.inbag_known
    assert opt.solve().lower_bound <= opt.solve().fun


def test_anchor_modes(data):
    X, y, _ = data
    rf = RandomForestRegressor(60, min_samples_leaf=4, random_state=0).fit(X, y)
    opt = ForestOptimizer(rf, X, y)
    for anchor in ("leaf", "sample"):
        r = opt.solve(anchor=anchor, polish=False)
        assert r.info["anchor"] == anchor and r.lower_bound <= r.fun + 1e-12
    with pytest.raises(ValueError):
        opt.solve(anchor="nope")

"""Approximate optimisation of random-forest objectives under polyhedral constraints.

Generalisation of the sample-anchored heuristic of

    M. Leonesio, L. Fagiano, "A scalable, approximate optimization approach for
    random forests under polytopic constraints", Information Sciences 746 (2026) 123435,

with an a-posteriori certificate (lower bound and optimality gap) and an optional
exact coordinate-wise refinement.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import LinearConstraint

from .ensemble import TreeEnsemble, inbag_matrix
from .geometry import FeasibleSet

__all__ = ["ForestOptimizer", "OptimizationResult", "optimize_forest"]

log = logging.getLogger("rfopt")

KINDS = {
    "sample": "training sample (feasible)",
    "center_inbag": "centre of the in-bag leaf intersection ∩ F",
    "center_group": "centre of the intersection of the optimal leaves of the trees represented by x_k",
    "proj_F": "projection of x_k on F",
    "proj_leaf": "projection of x_k on (leaf ∩ F)",
    "center_F": "analytic centre of F (fallback)",
    "polish": "exact coordinate-wise refinement",
}


@dataclass
class OptimizationResult:
    x: np.ndarray
    fun: float
    lower_bound: float
    gap: float
    rel_gap: float
    trees_at_optimum: float
    x_heuristic: np.ndarray
    fun_heuristic: float
    candidates: np.ndarray
    candidate_values: np.ndarray
    candidate_kinds: np.ndarray
    candidate_anchors: np.ndarray
    anchors: np.ndarray
    n_evaluations: int
    timing: dict
    sense: str
    feature_names: list | None = None
    message: str = ""
    info: dict = field(default_factory=dict)

    @property
    def x_dict(self):
        names = self.feature_names or [f"x{i}" for i in range(len(self.x))]
        return dict(zip(names, map(float, self.x)))

    def summary(self) -> str:
        bound = "upper" if self.sense == "max" else "lower"
        lines = [
            f"rfopt result ({'maximisation' if self.sense == 'max' else 'minimisation'})",
            f"  objective          : {self.fun:.6g}",
            f"  certified {bound} bound: {self.lower_bound:.6g}",
            f"  gap (abs / rel)    : {self.gap:.4g} / {100 * self.rel_gap:.3g} %",
            f"  trees at their own optimum: {100 * self.trees_at_optimum:.1f} %",
            f"  heuristic objective: {self.fun_heuristic:.6g}",
            f"  candidates / evals : {len(self.candidates)} / {self.n_evaluations}",
            f"  time [s]           : " + ", ".join(f"{k} {v:.3f}" for k, v in self.timing.items()),
            "  x* =",
        ]
        for k, v in self.x_dict.items():
            lines.append(f"     {k:>20s} = {v:.6g}")
        if self.message:
            lines.append("  note: " + self.message)
        return "\n".join(lines)

    def __repr__(self):
        return self.summary()


def _min_pairwise_distance(Z, block=2048):
    """Smallest non-zero Euclidean distance between rows of Z (blocked BLAS)."""
    sq = np.einsum("ij,ij->i", Z, Z)
    best = np.inf
    for s in range(0, len(Z), block):
        D = sq[s:s + block, None] + sq[None, :] - 2.0 * Z[s:s + block] @ Z.T
        r = np.arange(D.shape[0])
        D[r, s + r] = np.inf                                # self-pairs
        D[D <= 1e-12 * (1 + sq.max())] = np.inf             # duplicated samples
        best = min(best, float(D.min()))
    return float(np.sqrt(max(best, 0.0))) if np.isfinite(best) else 0.0


def _to_array_constraints(constraints, d):
    """Convert scipy LinearConstraint objects (lb <= A x <= ub) to A_ub/b_ub and A_eq/b_eq rows."""
    Aub, bub, Aeq, beq = [], [], [], []
    if constraints is None:
        return Aub, bub, Aeq, beq
    if isinstance(constraints, LinearConstraint):
        constraints = [constraints]
    for c in constraints:
        A = np.atleast_2d(np.asarray(c.A.toarray() if hasattr(c.A, "toarray") else c.A, float))
        lo = np.broadcast_to(np.asarray(c.lb, float), (A.shape[0],))
        hi = np.broadcast_to(np.asarray(c.ub, float), (A.shape[0],))
        for a, l, u in zip(A, lo, hi):
            if np.isfinite(l) and np.isfinite(u) and l == u:
                Aeq.append(a); beq.append(l)
                continue
            if np.isfinite(u):
                Aub.append(a); bub.append(u)
            if np.isfinite(l):
                Aub.append(-a); bub.append(-l)
    return Aub, bub, Aeq, beq


class ForestOptimizer:
    """Optimise the prediction of a fitted random forest over a polyhedron.

    Parameters
    ----------
    model : fitted ``RandomForestRegressor`` / ``ExtraTreesRegressor`` or list of
        fitted ``DecisionTreeRegressor``.
    X, y : training data of the model, in the same row order used for fitting
        (needed to recover the bootstrap sets). ``X`` may be a DataFrame; then
        bounds and fixed values may be given by column name. If ``y`` is None the
        forest prediction at the samples is used to rank them.
    bounds : None (training-data range), ``(lb, ub)`` arrays, array of shape (d, 2),
        or dict ``{name_or_index: (lb, ub)}`` (unspecified variables: data range).
    A_ub, b_ub : inequality constraints ``A_ub @ x <= b_ub``.
    A_eq, b_eq : equality constraints ``A_eq @ x == b_eq``.
    constraints : scipy ``LinearConstraint`` (or list) as an alternative form.
    fixed : dict ``{name_or_index: value}`` of variables kept fixed.
    sense : "min" or "max".
    """

    def __init__(self, model, X, y=None, *, bounds=None, A_ub=None, b_ub=None,
                 A_eq=None, b_eq=None, constraints=None, fixed=None, sense="min"):
        t0 = time.perf_counter()
        if sense not in ("min", "max"):
            raise ValueError("sense must be 'min' or 'max'")
        self.sense = sense
        self.sign = 1.0 if sense == "min" else -1.0
        self.feature_names = list(X.columns) if hasattr(X, "columns") else None
        self.X = np.asarray(X, dtype=float)
        n, d = self.X.shape
        self.model = model
        self.ens = TreeEnsemble.from_model(model, sign=self.sign)
        if self.ens.n_features != d:
            raise ValueError(f"X has {d} columns, the model expects {self.ens.n_features}.")
        self.y = (self.sign * np.asarray(y, float).ravel() if y is not None
                  else self.ens.predict(self.X))
        if self.y.size != n:
            raise ValueError("X and y have different lengths.")

        lb, ub = self._parse_bounds(bounds)
        Aub, bub, Aeq, beq = _to_array_constraints(constraints, d)
        if A_ub is not None:
            Aub += list(np.atleast_2d(np.asarray(A_ub, float)))
            bub += list(np.atleast_1d(np.asarray(b_ub, float)))
        if A_eq is not None:
            Aeq += list(np.atleast_2d(np.asarray(A_eq, float)))
            beq += list(np.atleast_1d(np.asarray(b_eq, float)))
        fixed_idx = {self._index(k): float(v) for k, v in (fixed or {}).items()}
        self.F = FeasibleSet(lb, ub,
                             np.array(Aub) if Aub else None, np.array(bub) if bub else None,
                             np.array(Aeq) if Aeq else None, np.array(beq) if beq else None,
                             fixed_idx)
        self.inbag, self.inbag_known = inbag_matrix(model, self.ens, self.X)
        rng_ = self.X.max(0) - self.X.min(0)
        self.scale = np.where(rng_ > 0, rng_, np.maximum(1.0, np.abs(self.X).max(0)))
        self._lb_cache = None
        self.setup_time = time.perf_counter() - t0

    # ------------------------------------------------------------ helpers
    def _index(self, key):
        if isinstance(key, (int, np.integer)):
            return int(key)
        if self.feature_names is None:
            raise KeyError(f"Unknown variable {key!r}: X has no column names.")
        return self.feature_names.index(key)

    def _parse_bounds(self, bounds):
        lb, ub = self.X.min(0).copy(), self.X.max(0).copy()
        if bounds is None:
            return lb, ub
        if isinstance(bounds, dict):
            for k, (l, u) in bounds.items():
                i = self._index(k)
                lb[i], ub[i] = l, u
            return lb, ub
        d = len(lb)
        if hasattr(bounds, "lb") and hasattr(bounds, "ub"):          # scipy.optimize.Bounds
            return (np.broadcast_to(np.asarray(bounds.lb, float), (d,)).copy(),
                    np.broadcast_to(np.asarray(bounds.ub, float), (d,)).copy())
        if isinstance(bounds, (tuple, list)) and len(bounds) == 2 and np.ndim(bounds[0]) == 1:
            return (np.asarray(bounds[0], float).copy(), np.asarray(bounds[1], float).copy())
        b = np.asarray(bounds, float)
        if b.shape == (d, 2):                                         # one (lb, ub) row per variable
            return b[:, 0].copy(), b[:, 1].copy()
        raise ValueError("Unrecognised bounds format: use (lb, ub), an array of shape (d, 2), "
                         "a dict or scipy.optimize.Bounds.")

    def _margin(self):
        return 1e-6 * np.maximum(self.scale, np.abs(self.X).max(0))

    def predict(self, X):
        """Forest prediction in the user's sign convention."""
        return self.sign * self.ens.predict(np.atleast_2d(X))

    # --------------------------------------------------------- lower bound
    def lower_bound(self):
        """Certified bound: min over F of R >= offset + sum_j w_j min_{leaf of j meeting F} value.

        Returns (bound, best_leaf_per_tree) in the internal (minimisation) convention."""
        if self._lb_cache is not None:
            return self._lb_cache
        ens, F = self.ens, self.F
        ids, ptr = ens.sorted_leaves_per_tree()
        T = ens.n_trees
        best = np.full(T, -1, dtype=np.int64)
        rank = np.zeros(T, dtype=np.int64)
        todo = np.arange(T)
        while todo.size:
            over = rank[todo] >= ptr[todo + 1] - ptr[todo]
            if np.any(over):
                raise RuntimeError("A tree has no leaf intersecting F (numerical issue).")
            leaves = ids[ptr[todo] + rank[todo]]
            lo, hi = ens.leaf_boxes(leaves, F.lb, F.ub)
            ok = F.boxes_intersect(lo, hi)
            best[todo[ok]] = leaves[ok]
            rank[todo[~ok]] += 1
            todo = todo[~ok]
        lbnd = ens.offset + ens.weights @ ens.value[best]
        self._lb_cache = (float(lbnd), best)
        return self._lb_cache

    # ------------------------------------------------------------- solve
    def solve(self, M=10, n_proj=10, eps=None, center="analytic", weights="range",
              anchor="leaf", polish=True, polish_starts=3, polish_sweeps=20,
              polish_random=None, certify=True, seed=0):
        """Run the heuristic, optionally refine it and certify it.

        M : number of accepted anchor samples (paper: M).
        anchor : how trees are associated with anchor samples.
              "leaf" (default): each tree is represented by the best in-bag sample
              lying in its optimal leaf among those meeting F; anchors are visited by
              decreasing number of represented trees, then by target.
              "sample": the paper's rule (best in-bag sample of each tree, anchors
              visited by target). The two coincide for unit leaves without constraints.
        n_proj : max number of projections on leaf ∩ F per anchor (paper: n_p).
        eps : compatibility radius (weighted metric); default = paper rule
              max(eps, min distance between training samples) with eps = 0.
        center : "analytic" or "chebyshev" centre of polytopes.
        weights : "range" (1 / data range, scale-free), None (Euclidean) or array.
        polish : exact line searches on the piecewise-constant forest (coordinate
                 directions, active-face directions and ``polish_random`` random
                 directions per sweep, default 2*d) from the best ``polish_starts`` candidates.
        certify : compute the lower bound and the optimality gap.
        """
        tt = {"setup": self.setup_time}
        t0 = time.perf_counter()
        ens, F, X, y = self.ens, self.F, self.X, self.y
        n, d = X.shape
        rng = np.random.default_rng(seed)
        if weights is None:
            w = np.ones(d)
        elif isinstance(weights, str) and weights == "range":
            w = 1.0 / self.scale
        else:
            w = np.asarray(weights, float)
        eps_user = 0.0 if eps is None else float(eps)
        eps_cache = {}

        def get_eps():   # paper rule, computed only if a projection test needs it
            if "v" not in eps_cache:
                eps_cache["v"] = max(eps_user, _min_pairwise_distance(X * w_free))
            return eps_cache["v"]
        margin = self._margin()
        w_free = w.copy()
        w_free[list(F.fixed)] = 0.0        # forced moves on fixed variables do not count

        if anchor not in ("leaf", "sample"):
            raise ValueError("anchor must be 'leaf' or 'sample'")
        rep = self._representatives(anchor)          # representative sample of each tree
        tau = np.bincount(rep[rep >= 0], minlength=n)
        if anchor == "leaf":
            reps = np.nonzero(tau)[0]
            first = reps[np.lexsort((y[reps], -tau[reps]))]
            rest = np.argsort(y, kind="stable")
            order = np.concatenate([first, rest[tau[rest] == 0]])
        else:
            order = np.argsort(y, kind="stable")

        cand, kinds, anchors_of, anchors = [], [], [], []

        def add(x, kind, k):
            if x is not None and F.contains(x):
                cand.append(np.asarray(x, float)); kinds.append(kind); anchors_of.append(k)

        accepted = 0
        for k in order:
            if accepted >= M:
                break
            trees_k = np.nonzero(self.inbag[k])[0]
            if trees_k.size == 0:
                continue
            leaves = ens.apply(X[k:k + 1])[0]
            lo, hi = ens.leaf_boxes(leaves, np.full(d, -np.inf), np.full(d, np.inf))
            lo_k, hi_k = lo[trees_k], hi[trees_k]
            # compatible leaves (closed boxes meeting F), scanned in random order
            perm = rng.permutation(trees_k.size)
            need = max(n_proj, 1)
            sure, maybe = F.boxes_intersect(lo_k, hi_k, lp=False)
            compat = list(perm[sure[perm]][:need])
            for p in perm[maybe[perm]]:
                if len(compat) >= need:
                    break
                if F.boxes_intersect(lo_k[p], hi_k[p])[0]:
                    compat.append(p)
            if not compat:
                continue
            reg_lo, reg_hi = lo_k.max(0), hi_k.min(0)      # contains x_k
            xk = X[k]
            xk_in_F = F.contains(xk)
            c_in = F.center(reg_lo, reg_hi, center, margin)
            use = False
            if c_in is not None:
                use = True
                add(c_in, "center_inbag", k)
            if xk_in_F:
                use = True
                add(xk, "sample", k)
            else:
                pr = F.project(xk, w)
                dist = None if pr is None else float(np.linalg.norm(w_free * (pr[0] - xk)))
                if pr is not None and (use or dist <= get_eps()):
                    use = True
                    add(pr[0], "proj_F", k)
                    for p in compat[:n_proj]:
                        pj = F.project(xk, w, lo_k[p], hi_k[p], margin)
                        if pj is not None:
                            add(pj[0], "proj_leaf", k)
            if not use and tau[k] == 0:
                continue
            grp = np.nonzero(rep == k)[0]
            if grp.size:
                c_g = F.center(lo[grp].max(0), hi[grp].min(0), center, margin)
                if c_g is not None:
                    use = True
                    add(c_g, "center_group", k)
            if not use:
                continue
            anchors.append(k)
            accepted += 1

        msg = ""
        if not cand:
            msg = "No compatible anchor found: fallback to the centre of F."
            add(F.center(F.lb, F.ub, center), "center_F", -1)
        C = np.array(cand)
        C, uidx = np.unique(np.round(C, 12), axis=0, return_index=True)
        kinds_a = np.array(kinds)[uidx]
        anch_a = np.array(anchors_of)[uidx]
        C = np.array(cand)[uidx]
        vals = ens.predict(C)
        n_eval = len(C)
        ib = int(np.argmin(vals))
        x_h, f_h = C[ib].copy(), float(vals[ib])
        tt["heuristic"] = time.perf_counter() - t0

        x_best, f_best = x_h, f_h
        if polish:
            t1 = time.perf_counter()
            starts = np.argsort(vals)[:polish_starts]
            for s in starts:
                nr = 2 * F.k if polish_random is None else polish_random
                xp, fp, ne = self._polish(C[s], float(vals[s]), polish_sweeps, nr, rng)
                n_eval += ne
                if fp < f_best - 1e-12:
                    x_best, f_best = xp, fp
            if f_best < f_h - 1e-12:
                C = np.vstack([C, x_best]); vals = np.append(vals, f_best)
                kinds_a = np.append(kinds_a, "polish"); anch_a = np.append(anch_a, -1)
            tt["polish"] = time.perf_counter() - t1

        lbnd, at_min = -np.inf, np.nan
        if certify:
            t2 = time.perf_counter()
            lbnd, best_leaf = self.lower_bound()
            leaves_x = ens.apply(x_best[None])[0]
            at_min = float(np.mean(np.isclose(ens.value[leaves_x], ens.value[best_leaf])))
            tt["certificate"] = time.perf_counter() - t2
        gap = f_best - lbnd
        rel = gap / max(abs(f_best), 1e-300) if np.isfinite(gap) else np.inf
        s = self.sign
        return OptimizationResult(
            x=x_best, fun=s * f_best, lower_bound=s * lbnd, gap=max(gap, 0.0), rel_gap=max(rel, 0.0),
            trees_at_optimum=at_min, x_heuristic=x_h, fun_heuristic=s * f_h,
            candidates=C, candidate_values=s * vals, candidate_kinds=kinds_a,
            candidate_anchors=anch_a, anchors=np.array(anchors), n_evaluations=n_eval,
            timing=tt, sense=self.sense, feature_names=self.feature_names, message=msg,
            info={"anchor": anchor, "eps": eps_cache.get("v"), "inbag_known": self.inbag_known, "M": M, "n_proj": n_proj},
        )

    def _representatives(self, anchor):
        """Representative sample of each tree (-1 if none).

        "sample": best in-bag sample of the tree (paper, Algorithm 1).
        "leaf": best in-bag sample inside the tree's optimal leaf among those meeting F
        (for unit leaves and no constraints it is the same sample)."""
        ens, X, y = self.ens, self.X, self.y
        T = ens.n_trees
        rep = np.full(T, -1, dtype=np.int64)
        if anchor == "sample":
            for s in range(0, T, 256):
                blk = self.inbag[:, s:s + 256]
                v = np.where(blk, y[:, None], np.inf)
                a = v.argmin(0)
                rep[s:s + 256] = np.where(np.isfinite(v[a, np.arange(v.shape[1])]), a, -1)
            return rep
        _, best_leaf = self.lower_bound()
        step = max(1, 4_000_000 // max(len(X), 1))
        for s in range(0, T, step):
            tr = np.arange(s, min(T, s + step))
            L = ens.apply(X, trees=tr)
            inleaf = (L == best_leaf[tr][None, :]) & self.inbag[:, tr]
            v = np.where(inleaf, y[:, None], np.inf)
            a = v.argmin(0)
            rep[tr] = np.where(np.isfinite(v[a, np.arange(len(tr))]), a, -1)
        return rep

    # ------------------------------------------------------------ polish
    def _polish(self, x, f, sweeps, n_random=0, rng=None):
        """Exact line minimisation along each free direction (columns of N).

        Along x + t v the forest is piecewise constant with breakpoints at the split
        thresholds, so testing one point per piece gives the exact 1-D minimum."""
        ens, F = self.ens, self.F
        n_eval = 0
        for _ in range(sweeps):
            improved = False
            dirs = self._polish_directions(x)
            if n_random:
                R = (rng or np.random.default_rng(0)).normal(size=(n_random, self.F.k))
                dirs += [self.F.N @ r / np.abs(self.F.N @ r).max() for r in R]
            for v in dirs:
                tmin, tmax = F.line_interval(x, v)
                if not tmax > tmin:
                    continue
                B, vals = ens.line_profile(x, v, tmin, tmax)
                # try pieces in increasing order of value; midpoint of the piece, checked
                # with an actual forest evaluation (float32 split semantics)
                for j in np.argsort(vals)[:3]:
                    if vals[j] >= f - 1e-12:
                        break
                    xt = x + 0.5 * (B[j] + B[j + 1]) * v
                    ft = float(ens.predict(xt[None])[0])
                    n_eval += 1
                    if ft < f - 1e-12 and F.contains(xt):
                        x, f, improved = xt, ft, True
                        break
            if not improved:
                break
        return x, f, n_eval

    def _polish_directions(self, x):
        """Free coordinate directions, plus the same directions projected on the
        face of the active general inequalities (to slide along oblique constraints)."""
        F = self.F
        dirs = [F.N[:, i] for i in range(F.k)]
        if len(F.A_ub):
            slack = F.b_ub - F.A_ub @ x
            act = slack <= 1e-6 * (1 + np.abs(F.b_ub))
            if act.any():
                Az = F.A_ub[act] @ F.N
                P = np.eye(F.k) - np.linalg.pinv(Az) @ Az
                for i in range(F.k):
                    vz = P[:, i]
                    if np.linalg.norm(vz) > 1e-8 and np.linalg.norm(vz - np.eye(F.k)[i]) > 1e-8:
                        v = F.N @ (vz / np.linalg.norm(vz))
                        dirs.append(v / np.abs(v).max())
        return dirs


def optimize_forest(model, X, y=None, **kwargs):
    """Functional shortcut: ``optimize_forest(model, X, y, bounds=..., A_ub=..., M=10, ...)``."""
    solve_keys = {"M", "n_proj", "eps", "center", "weights", "anchor", "polish", "polish_starts",
                  "polish_sweeps", "polish_random", "certify", "seed"}
    skw = {k: kwargs.pop(k) for k in list(kwargs) if k in solve_keys}
    return ForestOptimizer(model, X, y, **kwargs).solve(**skw)

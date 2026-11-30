"""Polyhedral feasible set and the geometric primitives used by the optimiser.

The feasible set is

    F = { x :  lb <= x <= ub,  A_ub x <= b_ub,  A_eq x = b_eq,  x_i = v_i (fixed) }.

Equalities (including fixed variables) are eliminated once with x = x0 + N z,
where the columns of N span their null space. Every polytope handled internally
is then written in the reduced coordinates z as G z <= h.
"""
from __future__ import annotations

import numpy as np
from scipy.linalg import null_space
from scipy.optimize import linprog, minimize

__all__ = ["FeasibleSet", "chebyshev_center", "analytic_center"]

_ROW_ZERO = 1e-12


def _clean_rows(G, h, tol):
    """Drop rows with (numerically) zero coefficients; return None if one of them is violated."""
    nrm = np.linalg.norm(G, axis=1) if G.size else np.zeros(len(h))
    const = nrm <= _ROW_ZERO
    if np.any(h[const] < -tol):
        return None
    return G[~const], h[~const]


def chebyshev_center(G, h):
    """Centre and radius of the largest ball in {G z <= h}; None if empty."""
    k = G.shape[1]
    if k == 0:
        return (np.zeros(0), 0.0) if np.all(h >= -1e-9) else None
    nrm = np.linalg.norm(G, axis=1)
    c = np.zeros(k + 1)
    c[-1] = -1.0
    A = np.hstack([G, nrm[:, None]])
    bounds = [(None, None)] * k + [(0, None)]
    res = linprog(c, A_ub=A, b_ub=h, bounds=bounds, method="highs")
    if res.status != 0:
        return None
    return res.x[:k], float(res.x[-1])


def analytic_center(G, h, z0=None, max_iter=60, tol=1e-10):
    """Analytic centre of {G z <= h} (damped Newton on the log-barrier).

    Falls back to the Chebyshev centre when the polytope has an empty interior."""
    k = G.shape[1]
    if k == 0:
        return np.zeros(0)
    if z0 is None:
        cc = chebyshev_center(G, h)
        if cc is None:
            return None
        z0, r = cc
        if r <= 1e-12:
            return z0
    z = np.asarray(z0, float).copy()
    s = h - G @ z
    if np.any(s <= 0):
        return z
    f = -np.sum(np.log(s))
    for _ in range(max_iter):
        inv = 1.0 / s
        g = G.T @ inv
        H = G.T @ (G * (inv ** 2)[:, None])
        try:
            dz = -np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            dz = -np.linalg.lstsq(H, g, rcond=None)[0]
        lam2 = -g @ dz
        if lam2 / 2 <= tol:
            break
        t = 1.0
        while True:
            s_new = h - G @ (z + t * dz)
            if np.all(s_new > 0):
                f_new = -np.sum(np.log(s_new))
                if f_new <= f - 0.25 * t * lam2:
                    break
            t *= 0.5
            if t < 1e-12:
                return z
        z, s, f = z + t * dz, s_new, f_new
    return z


class FeasibleSet:
    def __init__(self, lb, ub, A_ub=None, b_ub=None, A_eq=None, b_eq=None,
                 fixed=None, tol=1e-9):
        lb = np.asarray(lb, float)
        ub = np.asarray(ub, float)
        d = lb.size
        if not (np.all(np.isfinite(lb)) and np.all(np.isfinite(ub))):
            raise ValueError("Variable bounds must be finite.")
        if np.any(lb > ub):
            raise ValueError("Some lower bounds exceed the upper bounds.")
        self.d, self.tol = d, tol
        self.A_ub = np.zeros((0, d)) if A_ub is None else np.atleast_2d(np.asarray(A_ub, float))
        self.b_ub = np.zeros(0) if b_ub is None else np.atleast_1d(np.asarray(b_ub, float))
        Aeq = np.zeros((0, d)) if A_eq is None else np.atleast_2d(np.asarray(A_eq, float))
        beq = np.zeros(0) if b_eq is None else np.atleast_1d(np.asarray(b_eq, float))
        fixed = dict(fixed or {})
        # variables with lb == ub are fixed too
        for i in np.nonzero(lb == ub)[0]:
            fixed.setdefault(int(i), float(lb[i]))
        for i, v in fixed.items():
            if not (lb[i] - tol <= v <= ub[i] + tol):
                raise ValueError(f"Fixed value of variable {i} lies outside its bounds.")
            lb[i] = ub[i] = v
        self.lb, self.ub, self.fixed = lb, ub, fixed
        self.A_eq, self.b_eq = Aeq, beq
        E = np.vstack([np.eye(d)[list(fixed)]] + [Aeq]) if (fixed or len(Aeq)) else np.zeros((0, d))
        e = np.concatenate([np.array(list(fixed.values()), float), beq]) if len(E) else np.zeros(0)
        if len(E):
            x0 = np.linalg.lstsq(E, e, rcond=None)[0]
            if np.linalg.norm(E @ x0 - e) > 1e-7 * (1 + np.linalg.norm(e)):
                raise ValueError("The equality constraints are inconsistent.")
            if len(Aeq):
                N = null_space(E)
            else:  # only fixed variables: keep axis-aligned free directions
                free = [i for i in range(d) if i not in fixed]
                N = np.eye(d)[:, free]
        else:
            x0, N = np.zeros(d), np.eye(d)
        self.x0, self.N = x0, N
        self.k = N.shape[1]
        self.box_only = (len(self.A_ub) == 0 and len(Aeq) == 0)
        base = self._rows(lb, ub, with_ineq=True)
        if base is None or chebyshev_center(*base) is None:
            raise ValueError("The feasible set is empty.")
        self.G, self.h = base
        self._bbox = None

    # ---------------------------------------------------------- conversions
    def to_x(self, z):
        return self.x0 + self.N @ z

    def _rows(self, lo, hi, with_ineq=True, margin=None):
        """Rows (G, h) in z for {lo <= x <= hi} (and F's inequalities); None if trivially empty."""
        lo = np.asarray(lo, float)
        hi = np.asarray(hi, float)
        if margin is not None:
            wide = (hi - lo) > 4 * margin
            lo = np.where(wide, lo + margin, lo)
            hi = np.where(wide, hi - margin, hi)
        Ax = [self.N, -self.N]
        bx = [hi - self.x0, self.x0 - lo]
        if with_ineq and len(self.A_ub):
            Ax.append(self.A_ub @ self.N)
            bx.append(self.b_ub - self.A_ub @ self.x0)
        return _clean_rows(np.vstack(Ax), np.concatenate(bx), self.tol)

    def box_poly(self, lo, hi, margin=None):
        """Polytope {x in box [lo, hi]} ∩ F in reduced coordinates."""
        return self._rows(np.maximum(lo, self.lb), np.minimum(hi, self.ub), True, margin)

    # ------------------------------------------------------------ queries
    def contains(self, x, rtol=1e-7):
        x = np.asarray(x, float)
        scale = 1.0 + np.abs(x).max(initial=0.0)
        t = rtol * scale
        ok = np.all(x >= self.lb - t) and np.all(x <= self.ub + t)
        if ok and len(self.A_ub):
            ok = np.all(self.A_ub @ x <= self.b_ub + t * (1 + np.abs(self.b_ub)))
        if ok and len(self.A_eq):
            ok = np.all(np.abs(self.A_eq @ x - self.b_eq) <= t * (1 + np.abs(self.b_eq)))
        return bool(ok)

    def bbox(self):
        """Tight bounding box of F (2d LPs, computed once)."""
        if self._bbox is None:
            if self.box_only:
                self._bbox = (self.lb.copy(), self.ub.copy())
            else:
                lo, hi = self.lb.copy(), self.ub.copy()
                for i in range(self.d):
                    if self.lb[i] == self.ub[i]:
                        continue
                    for sgn in (1.0, -1.0):
                        r = linprog(sgn * self.N[i], A_ub=self.G, b_ub=self.h,
                                    bounds=[(None, None)] * self.k, method="highs")
                        if r.status == 0:
                            v = self.x0[i] + self.N[i] @ r.x
                            if sgn > 0:
                                lo[i] = max(lo[i], v)
                            else:
                                hi[i] = min(hi[i], v)
                self._bbox = (lo, hi)
        return self._bbox

    def boxes_intersect(self, lo, hi, lp=True):
        """Vectorised test: do the closed boxes [lo_i, hi_i] meet F?  lo, hi: (m, d).

        With lp=False only the cheap tests run and (sure, undecided) masks are returned."""
        lo = np.atleast_2d(lo)
        hi = np.atleast_2d(hi)
        blo, bhi = self.bbox()
        t = self.tol * (1 + np.maximum(np.abs(blo), np.abs(bhi)))
        ok = np.all((lo <= bhi + t) & (hi >= blo - t), axis=1)
        if self.box_only or not ok.any():
            return ok if lp else (ok, np.zeros_like(ok))
        lo_c = np.minimum(np.maximum(lo, blo), bhi)
        hi_c = np.maximum(np.minimum(hi, bhi), blo)
        need_lp = ok.copy()
        if len(self.A_ub):
            A, b = self.A_ub, self.b_ub
            tb = self.tol * (1 + np.abs(b))
            amin = np.where(A[None] > 0, A[None] * lo_c[:, None], A[None] * hi_c[:, None]).sum(2)
            ok &= np.all(amin <= b + tb, axis=1)            # necessary, row by row
            need_lp = ok.copy()
            if len(self.A_eq) == 0:
                if len(A) == 1:                            # a single half-space: exact
                    return ok if lp else (ok, np.zeros_like(ok))
                ctr = 0.5 * (lo_c + hi_c)                  # sufficient: feasible box centre
                need_lp &= ~np.all(ctr @ A.T <= b, axis=1)
        if not lp:
            return ok & ~need_lp, need_lp
        for i in np.nonzero(need_lp)[0]:
            rows = self.box_poly(lo[i], hi[i])
            if rows is None:
                ok[i] = False
                continue
            G, h = rows
            if self.k == 0:
                ok[i] = bool(np.all(h >= -self.tol))
                continue
            r = linprog(np.zeros(self.k), A_ub=G, b_ub=h + self.tol,
                        bounds=[(None, None)] * self.k, method="highs")
            ok[i] = r.status == 0
        return ok

    # -------------------------------------------------------- constructions
    def center(self, lo, hi, kind="analytic", margin=None):
        """Centre of box ∩ F (analytic or Chebyshev); None if empty."""
        lo = np.maximum(lo, self.lb)
        hi = np.minimum(hi, self.ub)
        if np.any(lo > hi + self.tol):
            return None
        if self.box_only:
            return 0.5 * (lo + hi)          # analytic = Chebyshev = midpoint for a box
        rows = self._rows(lo, hi, True, margin)
        if rows is None:
            return None
        G, h = rows
        cc = chebyshev_center(G, h)
        if cc is None:
            return None
        z = cc[0] if (kind == "chebyshev" or cc[1] <= 1e-12) else analytic_center(G, h, cc[0])
        return self.to_x(z)

    def project(self, target, w, lo=None, hi=None, margin=None):
        """Weighted projection argmin ||w*(x - target)|| over (box ∩) F. Returns (x, dist) or None."""
        target = np.asarray(target, float)
        lo = self.lb if lo is None else np.maximum(lo, self.lb)
        hi = self.ub if hi is None else np.minimum(hi, self.ub)
        if np.any(lo > hi + self.tol):
            return None
        if self.box_only:
            if margin is not None:
                wide = (hi - lo) > 4 * margin
                lo = np.where(wide, lo + margin, lo)
                hi = np.where(wide, hi - margin, hi)
            x = np.clip(target, lo, hi)
            return x, float(np.linalg.norm(w * (x - target)))
        rows = self._rows(lo, hi, True, margin)
        if rows is None:
            return None
        G, h = rows
        cc = chebyshev_center(G, h)
        if cc is None:
            return None
        if self.k == 0:
            x = self.to_x(np.zeros(0))
            return x, float(np.linalg.norm(w * (x - target)))
        WN = w[:, None] * self.N
        r0 = w * (self.x0 - target)
        Q = WN.T @ WN
        c = WN.T @ r0
        res = minimize(lambda z: 0.5 * z @ Q @ z + c @ z, cc[0], jac=lambda z: Q @ z + c,
                       method="SLSQP",
                       constraints=[{"type": "ineq", "fun": lambda z: h - G @ z,
                                     "jac": lambda z: -G}],
                       options={"ftol": 1e-14, "maxiter": 500})
        z = res.x
        viol = G @ z - h
        if np.any(viol > 1e-7 * (1 + np.abs(h))):   # pull back towards the centre if needed
            z0 = cc[0]
            a, b = 0.0, 1.0
            for _ in range(60):
                m = 0.5 * (a + b)
                if np.all(G @ (z0 + m * (z - z0)) <= h):
                    a = m
                else:
                    b = m
            z = z0 + a * (z - z0)
        x = self.to_x(z)
        return x, float(np.linalg.norm(w * (x - target)))

    def line_interval(self, x, v):
        """Feasible step interval [tmin, tmax] for x + t v (x must be feasible)."""
        tmin, tmax = -np.inf, np.inf
        A = [np.eye(self.d), -np.eye(self.d)]
        b = [self.ub, -self.lb]
        if len(self.A_ub):
            A.append(self.A_ub)
            b.append(self.b_ub)
        A = np.vstack(A)
        b = np.concatenate(b)
        av = A @ v
        slack = b - A @ x
        pos, neg = av > 1e-14, av < -1e-14
        if pos.any():
            tmax = np.min(slack[pos] / av[pos])
        if neg.any():
            tmin = np.max(slack[neg] / av[neg])
        return max(tmin, -1e300), min(tmax, 1e300)

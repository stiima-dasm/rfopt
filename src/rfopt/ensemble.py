"""Flat, vectorised representation of a tree ensemble.

All trees are concatenated into global node arrays so that traversal, leaf
boxes and leaf statistics can be computed with numpy for every tree at once.

The ensemble prediction is

    R(x) = offset + sum_j  w_j * value[leaf_j(x)]

(for a random forest: offset = 0, w_j = 1 / N_T).
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np

__all__ = ["TreeEnsemble"]


@dataclass
class TreeEnsemble:
    feature: np.ndarray      # (n_nodes,) split feature, -1 for leaves
    threshold: np.ndarray    # (n_nodes,) split threshold (go left if x <= t)
    left: np.ndarray         # (n_nodes,) global id of left child, -1 for leaves
    right: np.ndarray        # (n_nodes,) global id of right child, -1 for leaves
    parent: np.ndarray       # (n_nodes,) global id of parent, -1 for roots
    is_left: np.ndarray      # (n_nodes,) True if node is the left child of its parent
    value: np.ndarray        # (n_nodes,) node value (only meaningful at leaves)
    tree_of: np.ndarray      # (n_nodes,) index of the tree owning the node
    roots: np.ndarray        # (n_trees,) global id of each root
    weights: np.ndarray      # (n_trees,) weight of each tree in the prediction
    offset: float
    n_features: int
    max_depth: int

    # ------------------------------------------------------------------ build
    @classmethod
    def from_trees(cls, trees, weights=None, offset: float = 0.0, sign: float = 1.0):
        """Build from a list of fitted sklearn ``DecisionTreeRegressor`` (or raw ``tree_``)."""
        feats, thrs, lefts, rights, vals, owner, roots = [], [], [], [], [], [], []
        n_features, depth, base = None, 0, 0
        for j, t in enumerate(trees):
            tr = getattr(t, "tree_", t)
            if tr.n_outputs != 1:
                raise ValueError("Only single-output regression trees are supported.")
            n = tr.node_count
            f = tr.feature.astype(np.int64).copy()
            leaf = tr.children_left == -1
            f[leaf] = -1
            l = np.where(leaf, -1, tr.children_left + base).astype(np.int64)
            r = np.where(leaf, -1, tr.children_right + base).astype(np.int64)
            feats.append(f)
            thrs.append(tr.threshold.astype(np.float64))
            lefts.append(l)
            rights.append(r)
            vals.append(sign * tr.value[:, 0, 0].astype(np.float64))
            owner.append(np.full(n, j, dtype=np.int64))
            roots.append(base)
            n_features = tr.n_features if n_features is None else n_features
            depth = max(depth, tr.max_depth)
            base += n
        feature = np.concatenate(feats)
        left = np.concatenate(lefts)
        right = np.concatenate(rights)
        parent = np.full(base, -1, dtype=np.int64)
        is_left = np.zeros(base, dtype=bool)
        internal = left >= 0
        parent[left[internal]] = np.nonzero(internal)[0]
        parent[right[internal]] = np.nonzero(internal)[0]
        is_left[left[internal]] = True
        n_trees = len(trees)
        w = np.full(n_trees, 1.0 / n_trees) if weights is None else np.asarray(weights, float)
        return cls(feature, np.concatenate(thrs), left, right, parent, is_left,
                   np.concatenate(vals), np.concatenate(owner), np.asarray(roots, np.int64),
                   w, sign * float(offset), int(n_features), int(depth))

    @classmethod
    def from_model(cls, model, sign: float = 1.0):
        """Build from a fitted sklearn forest (RandomForestRegressor, ExtraTreesRegressor)
        or from a plain list of fitted regression trees (equal weights)."""
        if isinstance(model, (list, tuple)):
            return cls.from_trees(model, sign=sign)
        if hasattr(model, "estimators_") and hasattr(model, "n_estimators"):
            est = model.estimators_
            if isinstance(est, np.ndarray):   # gradient boosting stores a 2-D array
                raise TypeError("Gradient boosting is not supported yet: the sample-anchored "
                                "heuristic requires averaging ensembles (RF / ExtraTrees).")
            if getattr(model, "n_outputs_", 1) != 1:
                raise ValueError("Only single-output forests are supported.")
            return cls.from_trees(est, sign=sign)
        raise TypeError(f"Unsupported model type: {type(model).__name__}")

    # ------------------------------------------------------------ properties
    @property
    def n_trees(self) -> int:
        return len(self.roots)

    @property
    def leaf_ids(self) -> np.ndarray:
        return np.nonzero(self.feature < 0)[0]

    # ------------------------------------------------------------- traversal
    @staticmethod
    def _as_sklearn_input(X):
        # sklearn trees compare float32(x) with float64 thresholds: replicate it exactly.
        return np.asarray(X, dtype=np.float32).astype(np.float64)

    def apply(self, X, trees=None, chunk_elems: int = 4_000_000) -> np.ndarray:
        """Global leaf id reached by every sample in every tree (or in the given
        subset of trees), shape (n_samples, n_trees)."""
        X = np.atleast_2d(self._as_sklearn_input(X))
        roots = self.roots if trees is None else self.roots[np.atleast_1d(trees)]
        n, T = X.shape[0], len(roots)
        out = np.empty((n, T), dtype=np.int64)
        step = max(1, chunk_elems // max(T, 1))
        for s in range(0, n, step):
            Xc = X[s:s + step]
            rows = np.arange(Xc.shape[0])[:, None]
            node = np.broadcast_to(roots, (Xc.shape[0], T)).copy()
            for _ in range(self.max_depth + 1):
                f = self.feature[node]
                internal = f >= 0
                if not internal.any():
                    break
                fx = Xc[rows, np.where(internal, f, 0)]
                go_left = fx <= self.threshold[node]
                nxt = np.where(go_left, self.left[node], self.right[node])
                node = np.where(internal, nxt, node)
            out[s:s + step] = node
        return out

    def predict(self, X) -> np.ndarray:
        """Ensemble prediction (in the internal sign convention)."""
        leaves = self.apply(X)
        return self.offset + self.value[leaves] @ self.weights

    def line_profile(self, x, v, tmin, tmax):
        """Exact restriction of the ensemble to the segment x + t v, t in [tmin, tmax].

        Returns (breaks, values): the forest equals values[i] on (breaks[i], breaks[i+1]).
        All trees are traversed simultaneously, splitting the t-interval at every
        node whose split feature varies along v."""
        x = np.asarray(x, float)
        v = np.asarray(v, float)
        T = self.n_trees
        node = self.roots.copy()
        lo = np.full(T, float(tmin))
        hi = np.full(T, float(tmax))
        tree = np.arange(T)
        seg_lo, seg_hi, seg_c = [], [], []
        while node.size:
            f = self.feature[node]
            leaf = f < 0
            if leaf.any():
                seg_lo.append(lo[leaf]); seg_hi.append(hi[leaf])
                seg_c.append(self.weights[tree[leaf]] * self.value[node[leaf]])
                keep = ~leaf
                node, lo, hi, tree, f = node[keep], lo[keep], hi[keep], tree[keep], f[keep]
                if not node.size:
                    break
            vf = v[f]
            xf = x[f]
            th = self.threshold[node]
            flat = np.abs(vf) <= 1e-14
            nxt_flat = np.where(xf[flat] <= th[flat], self.left[node[flat]], self.right[node[flat]])
            s = ~flat
            tc = (th[s] - xf[s]) / vf[s]
            pos = vf[s] > 0
            l_lo = np.where(pos, lo[s], np.maximum(lo[s], tc))
            l_hi = np.where(pos, np.minimum(hi[s], tc), hi[s])
            r_lo = np.where(pos, np.maximum(lo[s], tc), lo[s])
            r_hi = np.where(pos, hi[s], np.minimum(hi[s], tc))
            nl, nr = self.left[node[s]], self.right[node[s]]
            kl, kr = l_lo < l_hi, r_lo < r_hi
            node = np.concatenate([nxt_flat, nl[kl], nr[kr]])
            new_lo = np.concatenate([lo[flat], l_lo[kl], r_lo[kr]])
            new_hi = np.concatenate([hi[flat], l_hi[kl], r_hi[kr]])
            tree = np.concatenate([tree[flat], tree[s][kl], tree[s][kr]])
            lo, hi = new_lo, new_hi
        lo = np.concatenate(seg_lo); hi = np.concatenate(seg_hi); c = np.concatenate(seg_c)
        B = np.unique(np.concatenate([lo, hi]))
        diff = np.zeros(B.size + 1)
        np.add.at(diff, np.searchsorted(B, lo), c)
        np.add.at(diff, np.searchsorted(B, hi), -c)
        vals = self.offset + np.cumsum(diff)[:-1]
        return B, vals[:-1]

    # ----------------------------------------------------------- leaf boxes
    def leaf_boxes(self, nodes, lo0, hi0):
        """Axis-aligned box of each node (closed form of {lo < x <= hi}), intersected
        with the box [lo0, hi0]. Returns (lo, hi), each of shape (len(nodes), n_features)."""
        nodes = np.asarray(nodes, dtype=np.int64)
        m = nodes.size
        lo = np.tile(np.asarray(lo0, float), (m, 1))
        hi = np.tile(np.asarray(hi0, float), (m, 1))
        child = nodes.copy()
        par = self.parent[child]
        act = np.nonzero(par >= 0)[0]
        while act.size:
            p = par[act]
            f = self.feature[p]
            t = self.threshold[p]
            lft = self.is_left[child[act]]
            a, fa, ta = act[lft], f[lft], t[lft]
            hi[a, fa] = np.minimum(hi[a, fa], ta)
            a, fa, ta = act[~lft], f[~lft], t[~lft]
            lo[a, fa] = np.maximum(lo[a, fa], ta)
            child[act] = p
            par[act] = self.parent[p]
            act = act[par[act] >= 0]
        return lo, hi

    def sorted_leaves_per_tree(self):
        """For every tree, its leaf ids sorted by increasing value. Returns (ids, ptr)."""
        leaves = self.leaf_ids
        order = np.lexsort((self.value[leaves], self.tree_of[leaves]))
        ids = leaves[order]
        counts = np.bincount(self.tree_of[ids], minlength=self.n_trees)
        ptr = np.concatenate(([0], np.cumsum(counts)))
        return ids, ptr


def inbag_matrix(model, ens: TreeEnsemble, X, check_trees: int = 5) -> tuple[np.ndarray, bool]:
    """Boolean matrix (n_samples, n_trees): True if the sample is in the training
    (bootstrap) set of the tree. Returns (matrix, known)."""
    n, T = len(X), ens.n_trees
    full = np.ones((n, T), dtype=bool)
    if getattr(model, "bootstrap", False) is False and hasattr(model, "estimators_"):
        return full, True                      # e.g. ExtraTrees default: every tree sees all data
    n_fit = getattr(model, "_n_samples", n)
    if n_fit != n:
        warnings.warn(f"X has {n} rows but the model was fitted on {n_fit}: "
                      "bootstrap membership ignored (all samples treated as in-bag).")
        return full, False
    try:
        if hasattr(model, "estimators_samples_"):
            samples = model.estimators_samples_
        else:   # older scikit-learn: rebuild the bootstrap draws from each tree's seed
            from sklearn.ensemble._forest import _generate_sample_indices, _get_n_samples_bootstrap
            nb = _get_n_samples_bootstrap(n, getattr(model, "max_samples", None))
            samples = [_generate_sample_indices(t.random_state, n, nb) for t in model.estimators_]
    except Exception:   # noqa: BLE001
        warnings.warn("Bootstrap membership unknown: all samples are treated as in-bag.")
        return full, False
    M = np.zeros((n, T), dtype=bool)
    for j, idx in enumerate(samples):
        M[idx, j] = True
    # consistency check: every leaf of a tree must be reached by one of its in-bag samples
    ids, ptr = ens.sorted_leaves_per_tree()
    for j in range(min(check_trees, T)):
        reached = np.unique(ens.apply(X[M[:, j]], trees=[j])) if M[:, j].any() else np.array([])
        if reached.size != ptr[j + 1] - ptr[j]:
            warnings.warn("X does not look like the training set of the forest (or rows were "
                          "reordered): bootstrap membership ignored.")
            return full, False
    return M, True

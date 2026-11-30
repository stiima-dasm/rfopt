"""Figures of the rfopt manual. Run from any folder:  python docs/manual/figures_it.py
Requires rfopt (pip install -e .) and matplotlib."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "fig")
os.makedirs(FIG, exist_ok=True)
import sys, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, FancyBboxPatch
from sklearn.ensemble import RandomForestRegressor
from rfopt import ForestOptimizer, TreeEnsemble
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
INK, MUTED, ACC, ACC2, ACC3 = "#1f2933", "#7b8794", "#2563eb", "#dc2626", "#059669"

# ---- Fig 1: step functions and lower bound (1-D)
rng = np.random.default_rng(3)
X = np.sort(rng.uniform(0, 10, 40))[:, None]
y = np.sin(X[:, 0]) + 0.08 * X[:, 0] + 0.15 * rng.normal(size=40)
rf = RandomForestRegressor(4, random_state=2).fit(X, y)
xs = np.linspace(0, 10, 3000)[:, None]
fig, ax = plt.subplots(figsize=(6.6, 2.9))
for j, t in enumerate(rf.estimators_):
    ax.plot(xs, t.predict(xs), color=MUTED, lw=0.8, alpha=0.8, label="singoli alberi" if j == 0 else None)
pf = rf.predict(xs)
ax.plot(xs, pf, color=ACC, lw=2.2, label="foresta (media)")
ax.scatter(X[:, 0], y, s=10, color=INK, zorder=3, label="campioni di training")
lb = np.mean([t.tree_.value[:, 0, 0][t.tree_.children_left == -1].min() for t in rf.estimators_])
ax.axhline(lb, color=ACC2, ls="--", lw=1.2, label="lower bound = media dei minimi degli alberi")
i = pf.argmin(); ax.plot(xs[i], pf[i], "o", color=ACC, ms=7, mec="white", zorder=4)
ax.annotate("minimo della foresta", (xs[i, 0], pf[i]), xytext=(xs[i, 0] + 0.6, pf[i] - 0.35), fontsize=8, color=ACC,
            arrowprops=dict(arrowstyle="-", color=ACC, lw=0.8))
ax.set_xlabel("variabile di progetto x"); ax.set_ylabel("predizione")
ax.legend(fontsize=7.5, frameon=False, loc="upper left", ncol=2)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_steps.png"), dpi=220); plt.close(fig)

# ---- Fig 2: 2-D example with region, constraint, candidates
rng = np.random.default_rng(7)
X = rng.uniform(-1, 1, (150, 2))
f = lambda Z: (Z[:, 0] - 0.55) ** 2 + 0.6 * (Z[:, 1] - 0.5) ** 2 + 0.25 * np.sin(4 * Z[:, 0])
y = f(X) + 0.03 * rng.normal(size=150)
rf = RandomForestRegressor(60, random_state=0).fit(X, y)
A = np.array([[1.0, 1.0]]); b = np.array([0.4])
opt = ForestOptimizer(rf, X, y, A_ub=A, b_ub=b)
res = opt.solve(M=1)
g = np.linspace(-1, 1, 400); G = np.array(np.meshgrid(g, g)).reshape(2, -1).T
Z = rf.predict(G).reshape(400, 400)
fig, ax = plt.subplots(figsize=(5.6, 4.6))
cs = ax.contourf(g, g, Z, levels=18, cmap="YlGnBu_r", alpha=0.9)
fig.colorbar(cs, ax=ax, shrink=0.8, label="predizione della foresta")
xx = np.array([-0.6, 1.0]); ax.plot(xx, 0.4 - xx, color=INK, lw=1.6)
ax.fill_between([-0.6, 1.0], [1.0, 1.0], 0.4 - xx, color="white", alpha=0.55, lw=0)
ax.fill_between([-1, -0.6], [1, 1], [1, 1], color="white")
ax.text(0.45, 0.62, "non ammissibile", fontsize=8, color=INK, rotation=0)
ax.text(-0.95, -0.92, "F: x₁ + x₂ ≤ 0,4", color=INK, fontsize=8.5, weight="bold")
ax.scatter(X[:, 0], X[:, 1], s=6, color="white", ec=INK, lw=0.3, zorder=2)
k = res.anchors[0]
rep = opt._representatives("leaf"); grp = np.nonzero(rep == k)[0]
ens = opt.ens
lo, hi = ens.leaf_boxes(ens.apply(X[k:k + 1])[0][grp], opt.F.lb, opt.F.ub)
rlo, rhi = lo.max(0), hi.min(0)
ax.add_patch(Rectangle(rlo, *(rhi - rlo), fill=False, ec=ACC2, lw=1.8, ls="--", zorder=3))
ax.plot(*X[k], "*", color=ACC2, ms=13, mec="white", zorder=4, ls="none", label="campione ancora")
mk = {"center_inbag": ("o", "centro analitico (foglie in-bag) ∩ F"), "center_group": ("s", "centro analitico (foglie ottime) ∩ F"),
      "proj_F": ("^", "proiezione su F"), "proj_leaf": ("v", "proiezioni su foglia ∩ F"), "sample": ("D", "campione ammissibile")}
seen = set()
for c, kd in zip(res.candidates, res.candidate_kinds):
    if kd in mk:
        m, lab = mk[kd]
        ax.plot(*c, m, color="#7c3aed", ms=5.5, mec="white", mew=0.6, zorder=5, ls="none", label=None if kd in seen else lab); seen.add(kd)
ax.plot(*res.x, "P", color="#f59e0b", ms=11, mec=INK, mew=0.6, zorder=6, ls="none", label="soluzione finale")
ax.plot([], [], color=ACC2, ls="--", label="intersezione delle foglie ottime")
ax.set_xlim(-1, 1); ax.set_ylim(-1, 1); ax.set_aspect("equal"); ax.set_xlabel("x₁"); ax.set_ylabel("x₂")
ax.legend(fontsize=6.6, loc="lower right", frameon=True, framealpha=0.92)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_2d.png"), dpi=220); plt.close(fig)
print("2D:", res.fun_heuristic, res.fun, res.lower_bound, len(res.candidates), res.anchors, set(res.candidate_kinds), len(grp), rlo, rhi)

# ---- Fig 3: pipeline
fig, ax = plt.subplots(figsize=(6.8, 1.9)); ax.axis("off"); ax.set_xlim(0, 10); ax.set_ylim(0, 2)
boxes = [("Modello + dati\n+ vincoli", "foresta, X, y,\nbound, A x ≤ b"), ("1. Euristica", "campioni ancora →\ncandidati"),
         ("2. Raffinamento", "ricerche di linea\nesatte"), ("3. Certificato", "lower bound\ne gap")]
for i, (t, s) in enumerate(boxes):
    x0 = 0.1 + i * 2.5
    ax.add_patch(FancyBboxPatch((x0, 0.35), 2.0, 1.3, boxstyle="round,pad=0.04,rounding_size=0.12",
                                fc="#eef2ff" if i else "#f3f4f6", ec=ACC if i else MUTED, lw=1.2))
    ax.text(x0 + 1.0, 1.25, t, ha="center", va="center", fontsize=8.2, weight="bold", color=INK)
    ax.text(x0 + 1.0, 0.7, s, ha="center", va="center", fontsize=7.2, color=INK)
    if i < 3:
        ax.annotate("", (x0 + 2.45, 1.0), (x0 + 2.08, 1.0), arrowprops=dict(arrowstyle="->", color=INK, lw=1.2))
fig.savefig(os.path.join(FIG, "fig_flow.png"), dpi=220, bbox_inches="tight", pad_inches=0.02); plt.close(fig)

# ---- Fig 4: line profile
rng = np.random.default_rng(1)
X = rng.uniform(0, 1, (300, 3)); y = ((X - 0.5) ** 2).sum(1) + 0.1 * np.sin(9 * X[:, 0]) + 0.02 * rng.normal(size=300)
rf = RandomForestRegressor(100, random_state=0).fit(X, y)
ens = TreeEnsemble.from_model(rf)
x0 = np.array([0.15, 0.62, 0.45]); v = np.array([1.0, -0.4, 0.2])
B, vals = ens.line_profile(x0, v, 0.0, 0.85)
fig, ax = plt.subplots(figsize=(6.6, 2.4))
ax.step(B[:-1], vals, where="post", color=ACC, lw=1.5)
ax.hlines(vals, B[:-1], B[1:], color=ACC, lw=1.5)
j = vals.argmin(); tm = 0.5 * (B[j] + B[j + 1])
ax.plot(tm, vals[j], "o", color=ACC2, ms=8, mec="white", zorder=4, label="tratto migliore: minimo esatto lungo la retta")
ax.annotate(f"{len(vals)} tratti costanti", (0.44, 0.24), fontsize=8, color=MUTED)
ax.plot(0, rf.predict(x0[None])[0], "o", color=INK, label="punto di partenza")
ax.set_xlabel("passo t lungo la retta x + t·v"); ax.set_ylabel("predizione")
ax.legend(fontsize=7.5, frameon=False); fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_line.png"), dpi=220); plt.close(fig)
print("line pieces:", len(vals))

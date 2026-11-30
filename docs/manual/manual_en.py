"""Builds docs/rfopt_manual.pdf. Run figures_en.py first. Requires reportlab and matplotlib."""
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate,
                                Paragraph, Preformatted, Spacer, Table, TableStyle, NextPageTemplate)
from reportlab.platypus.tableofcontents import TableOfContents

import os
import matplotlib
D = os.path.join(matplotlib.get_data_path(), "fonts", "ttf") + os.sep
HERE = os.path.dirname(os.path.abspath(__file__))
FIGDIR = os.path.join(HERE, "fig")
pdfmetrics.registerFont(TTFont("Sans", D + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-B", D + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Sans-I", D + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("Sans-BI", D + "DejaVuSans-BoldOblique.ttf"))
pdfmetrics.registerFont(TTFont("Mono", D + "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-B", italic="Sans-I", boldItalic="Sans-BI")

INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#616e7c")
ACC = colors.HexColor("#1d4ed8")
CODEBG = colors.HexColor("#f3f4f6")
RULE = colors.HexColor("#d2d6dc")
NOTEBG = colors.HexColor("#eef2ff")

body = ParagraphStyle("body", fontName="Sans", fontSize=10, leading=14.5, textColor=INK, alignment=TA_JUSTIFY, spaceAfter=6, allowWidows=0, allowOrphans=0)
small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11.5, textColor=MUTED, alignment=TA_CENTER, spaceAfter=10)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=3)
h1 = ParagraphStyle("h1", fontName="Sans-B", fontSize=16, leading=20, textColor=ACC, spaceBefore=6, spaceAfter=10, keepWithNext=1)
h2 = ParagraphStyle("h2", fontName="Sans-B", fontSize=12, leading=15, textColor=INK, spaceBefore=10, spaceAfter=5, keepWithNext=1)
lead = ParagraphStyle("lead", parent=body, keepWithNext=1)
cell = ParagraphStyle("cell", fontName="Sans", fontSize=8.6, leading=11, textColor=INK)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Sans-B")
code = ParagraphStyle("code", fontName="Mono", fontSize=8.2, leading=10.6, textColor=INK)
note = ParagraphStyle("note", parent=body, fontSize=9.3, leading=13, spaceAfter=0)


class Doc(BaseDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            lvl = 0 if f.style.name == "h1" else 1
            key = "h%d" % id(f)
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(f.getPlainText(), key, level=lvl, closed=lvl > 0)
            self.notify("TOCEntry", (lvl, f.getPlainText(), self.page, key))


def footer(c, d):
    c.saveState()
    c.setFont("Sans", 8)
    c.setFillColor(MUTED)
    c.drawString(20 * mm, 12 * mm, "rfopt 0.1.0 — User manual")
    c.drawRightString(190 * mm, 12 * mm, str(d.page))
    c.setStrokeColor(RULE)
    c.line(20 * mm, 16 * mm, 190 * mm, 16 * mm)
    c.restoreState()


def P(t, s=body):
    return Paragraph(t, s)


def L(t):
    return Paragraph(t, lead)


def B(items):
    return [Paragraph(t, bullet, bulletText="•") for t in items]


def C(text):
    t = Table([[Preformatted(text.strip("\n"), code)]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CODEBG), ("BOX", (0, 0), (-1, -1), 0.4, RULE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return KeepTogether([t, Spacer(1, 8)])


def NOTE(t):
    tb = Table([[Paragraph(t, note)]], colWidths=[170 * mm])
    tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NOTEBG), ("LINEBEFORE", (0, 0), (0, -1), 2.5, ACC),
                            ("LEFTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 6),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return KeepTogether([tb, Spacer(1, 8)])


def T(rows, widths, header=True):
    data = [[Paragraph(str(c), cellb if (header and i == 0) else cell) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), CODEBG))
    t.setStyle(TableStyle(st))
    return KeepTogether([t, Spacer(1, 9)])


def FIG(path, w_mm, caption):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(path).getSize()
    img = Image(path, width=w_mm * mm, height=w_mm * mm * ih / iw)
    return KeepTogether([img, Spacer(1, 3), Paragraph(caption, small)])


S = []
# ------------------------------------------------------------------ cover
S += [Spacer(1, 55 * mm),
      Paragraph("rfopt", ParagraphStyle("t", fontName="Sans-B", fontSize=38, leading=44, textColor=ACC)),
      Paragraph("User manual", ParagraphStyle("t2", fontName="Sans", fontSize=20, leading=26, textColor=INK)),
      Spacer(1, 8 * mm),
      Paragraph("Optimisation of random forests under linear constraints, with an optimality certificate",
                ParagraphStyle("t3", fontName="Sans", fontSize=12.5, leading=17, textColor=MUTED)),
      Spacer(1, 60 * mm),
      Paragraph("Version 0.1.0 · November 2026<br/>Marco Leonesio — CNR-STIIMA",
                ParagraphStyle("t4", fontName="Sans", fontSize=10, leading=15, textColor=INK)),
      Spacer(1, 6 * mm),
      Paragraph("The method is described in M. Leonesio, L. Fagiano, <i>A scalable, approximate optimization approach "
                "for random forests under polytopic constraints</i>, Information Sciences 746 (2026) 123435. "
                "This manual summarises its ideas in practical form and describes the extensions introduced in the tool.",
                ParagraphStyle("t5", fontName="Sans", fontSize=8.8, leading=12.5, textColor=MUTED)),
      NextPageTemplate("main"), PageBreak()]

toc = TableOfContents()
toc.levelStyles = [ParagraphStyle("toc1", fontName="Sans-B", fontSize=10, leading=16, leftIndent=0),
                   ParagraphStyle("toc2", fontName="Sans", fontSize=9.3, leading=13.5, leftIndent=14, textColor=INK)]
S += [Paragraph("Contents", ParagraphStyle("ti", parent=h1)), toc, PageBreak()]

# ------------------------------------------------------------------ 1
S += [P("1. What it is for", h1),
      P("Industrial processes are often modelled with a <b>random forest</b> (RF) trained on experimental data: for "
        "instance, the surface roughness of a part as a function of the machining parameters. Once the model is "
        "trained, the natural question is: <i>which parameters give the best result while respecting the machine "
        "limits and the process constraints?</i>"),
      P("Answering is not trivial. The prediction of an RF is a <b>piecewise-constant</b> function: its gradient is "
        "zero almost everywhere, so derivative-based methods do not work. Black-box optimisers (differential "
        "evolution, MADS, CMA-ES) do work, but they need thousands of evaluations and do not tell how far they are "
        "from the optimum. Exact mixed-integer formulations (MILP) grow with the number of leaves and become "
        "intractable for forests of hundreds of trees."),
      P("<b>rfopt</b> exploits the structure of the forest and the data it was trained on. In three steps:"),
      *B(["<b>Heuristic</b>: finds the regions where many trees are at their minimum at the same time and generates "
          "a few dozen candidate points;",
          "<b>Refinement</b>: improves the best candidates with exact searches along lines;",
          "<b>Certificate</b>: computes a guaranteed lower bound on the true optimum, and therefore the <i>gap</i> "
          "between the solution found and the best possible value."]),
      Spacer(1, 6),
      FIG(os.path.join(FIGDIR, "fig_flow_en.png"), 165, "Figure 1 – The rfopt workflow."),
      L("The problem solved is"),
      C("min (or max)   R(x)\n"
        "subject to     lb ≤ x ≤ ub,   A_ub·x ≤ b_ub,   A_eq·x = b_eq,   x_i = v_i (fixed variables)"),
      P("where R(x) is the forest prediction. The result is the best point found, its value, the certified lower "
        "bound (upper bound when maximising) and the gap. The point found is not guaranteed to be the global "
        "optimum: the gap is the honest measure of its quality."),
      ]

# ------------------------------------------------------------------ 2
S += [P("2. Installation", h1),
      L("Python 3.10 or later is required, with numpy, scipy and scikit-learn (1.0 or later); pandas is optional but "
        "convenient. From the project folder:"),
      C('pip install -e ".[test]"      # editable install, with pytest and pandas\n'
        "pytest tests                  # must end with: 11 passed"),
      P("With the <font name='Mono'>-e</font> option, changes to the sources in "
        "<font name='Mono'>src/rfopt</font> take effect immediately, without reinstalling. The tool does not depend "
        "on the scikit-learn version used to train the model: models saved with old versions only need to be "
        "loaded in the environment they were saved with (see section 9)."),
      ]

# ------------------------------------------------------------------ 3
S += [P("3. A first example", h1),
      L("A process model with four parameters: we look for the minimum with the speed limited to [0.1, 0.9], a linear "
        "constraint between speed and feed, and the angle fixed at 0.45."),
      C('''import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
from rfopt import ForestOptimizer

rng = np.random.default_rng(0)
X = pd.DataFrame(rng.uniform(0, 1, (500, 4)), columns=["speed", "feed", "depth", "angle"])
y = ((X - [0.3, 0.6, 0.5, 0.4]) ** 2).sum(axis=1) + 0.05 * rng.normal(size=500)
rf = RandomForestRegressor(500, random_state=0).fit(X, y)

opt = ForestOptimizer(
    rf, X, y,
    bounds={"speed": (0.1, 0.9)},             # other variables: training-data range
    A_ub=[[1.0, 1.0, 0.0, 0.0]], b_ub=[0.8],  # speed + feed <= 0.8
    fixed={"angle": 0.45},                    # variable held fixed
)
res = opt.solve(M=10)
print(res.summary())'''),
      L("The output is:"),
      C('''rfopt result (minimisation)
  objective          : 0.0263913
  certified lower bound: -0.0078564
  gap (abs / rel)    : 0.03425 / 130 %
  trees at their own optimum: 46.2 %
  heuristic objective: 0.0376402
  candidates / evals : 88 / 99
  time [s]           : setup 0.175, heuristic 0.373, polish 0.149, certificate 0.000
  x* =
                    speed = 0.172911
                     feed = 0.626616
                    depth = 0.497406
                    angle = 0.45'''),
      P("It reads as follows: the point found is worth 0.026; no feasible point can be worth less than −0.008; the "
        "distance from the true optimum is therefore at most 0.034. The heuristic alone gave 0.038, and the "
        "refinement brought it to 0.026. In total 99 forest evaluations and less than a second were needed. The "
        "relative gap (130 %) is misleading here because the objective is close to zero: in such cases the "
        "absolute gap is what matters, to be compared with the error of the model (section 6)."),
      ]

# ------------------------------------------------------------------ 4
S += [P("4. Defining the problem", h1),
      P("4.1 Model and data", h2),
      P("The model can be a <font name='Mono'>RandomForestRegressor</font>, an "
        "<font name='Mono'>ExtraTreesRegressor</font> or a list of fitted <font name='Mono'>DecisionTreeRegressor</font>, "
        "with a single output. Together with the model you must pass <b>the training data, in the same row order "
        "used for fitting</b>. The method needs to know which samples each tree has seen (its bootstrap sample), "
        "and scikit-learn rebuilds this information from row indices. rfopt checks consistency: if X is not the "
        "training set, or its rows have been reordered, it issues a warning and treats all samples as seen by all "
        "trees. The result remains valid, but the heuristic loses effectiveness. In practice: if you used "
        "<font name='Mono'>train_test_split</font>, pass exactly <font name='Mono'>X_train, y_train</font>."),
      P("If <font name='Mono'>X</font> is a DataFrame, variables can be referred to by name in "
        "<font name='Mono'>bounds</font> and <font name='Mono'>fixed</font>, and the result reports them by name "
        "(<font name='Mono'>res.x_dict</font>). If <font name='Mono'>y</font> is not available you can pass "
        "<font name='Mono'>None</font>: samples are then ranked by the forest prediction."),
      P("4.2 Variable bounds", h2),
      L("If nothing is specified, each variable is limited to the range of the training data. This is a prudent "
        "choice: outside that range the forest has no information and its prediction stays constant. Bounds can be "
        "given in four equivalent forms:"),
      C('''bounds=(lb, ub)                         # two vectors
bounds=[[0, 1], [2, 5], [10, 20]]       # one (lb, ub) row per variable, array (d, 2)
bounds={"speed": (0.1, 0.9)}            # by name or index; others: data range
bounds=scipy.optimize.Bounds(lb, ub)'''),
      P("4.3 Linear constraints", h2),
      L("Inequalities are written as <font name='Mono'>A_ub·x ≤ b_ub</font>, equalities as "
        "<font name='Mono'>A_eq·x = b_eq</font>; alternatively a <font name='Mono'>scipy.optimize.LinearConstraint</font> "
        "(or a list of them) can be passed in the form lb ≤ A·x ≤ ub. Many process constraints become linear with a "
        "small trick: a ratio x<sub>1</sub>/x<sub>2</sub> ≤ 2, with x<sub>2</sub> &gt; 0, is equivalent to "
        "x<sub>1</sub> − 2·x<sub>2</sub> ≤ 0."),
      C('''# feed <= 2 * depth   ->   feed - 2*depth <= 0
opt = ForestOptimizer(rf, X, y, A_ub=[[0, 1, -2, 0]], b_ub=[0])

# fixed sum of two parameters
from scipy.optimize import LinearConstraint
opt = ForestOptimizer(rf, X, y, constraints=LinearConstraint([[1, 1, 0, 0]], 0.8, 0.8))'''),
      P("4.4 Fixed variables and maximisation", h2),
      P("Variables to be held fixed (a material, a tool, a parameter you do not want to touch) are passed with "
        "<font name='Mono'>fixed={name: value}</font>; a variable with lb = ub is also treated as fixed. "
        "Internally, equalities and fixed variables are eliminated by reducing the dimension of the problem. To "
        "maximise, use <font name='Mono'>sense=\"max\"</font>: values and bounds are reported in the user's "
        "convention (the bound becomes an upper bound)."),
      ]

# ------------------------------------------------------------------ 5
S += [P("5. How it works", h1),
      P("5.1 A forest is a piecewise-constant function", h2),
      P("Each tree splits the variable space into axis-aligned boxes, the <b>leaves</b>; inside a leaf the tree "
        "prediction is constant. The forest averages the trees, so it is piecewise constant too, with very many "
        "small steps. Two consequences drive the whole method: the minimum is not an isolated point but a whole "
        "region (an intersection of leaves), and each tree has its own minimum, which in general is not where "
        "the forest is minimal."),
      FIG(os.path.join(FIGDIR, "fig_steps_en.png"), 160,
          "Figure 2 – A forest of 4 trees in one dimension. Each tree (grey) is a step function, the forest (blue) "
          "is their average. The red line is the lower bound of section 5.6."),
      P("5.2 The idea: look where the trees are at their minimum", h2),
      P("In the classical case (leaves with a single sample, i.e. fully grown trees) each leaf is worth exactly the "
        "target of the sample it contains. The minimum of a tree is therefore the leaf of the <b>best sample that "
        "the tree has seen</b>. This is where bootstrapping comes in: each tree sees about 63 % of the samples. The "
        "best sample of the whole dataset is thus seen by about 63 % of the trees, and is the minimum for all of "
        "them. The second sample is the minimum for about 63 % of the remaining trees (about 23 % of the total), "
        "and so on. After M samples the fraction of covered trees is about 1 − 0.37<super>M</super>: 98 % with "
        "M = 4, more than 99.99 % with M = 10. This is the content of Theorem 1 of the paper, and the reason why "
        "a few samples are enough."),
      P("For each of these <b>anchor samples</b> the leaves containing it are intersected: inside the intersection "
        "all the trees involved take their minimum value. The candidate is the <b>analytic centre</b> of the "
        "region, i.e. the point that maximises the sum of the logarithms of the distances from the boundaries: "
        "it is the most \"interior\" point, far from the tree thresholds and therefore robust. All candidates are "
        "evaluated on the forest and the best one is kept."),
      P("5.3 With constraints", h2),
      P("With constraints, the intersection of the leaves can fall outside the feasible region F. A sample is "
        "considered <b>compatible</b> if at least one of its leaves meets F and, in addition, the intersection "
        "meets F or the sample is closer to F than ε. For each compatible sample the candidates are: the analytic "
        "centre of intersection ∩ F, the sample itself (if feasible) or its projection on F, and up to "
        "<font name='Mono'>n_proj</font> projections on the single leaves ∩ F."),
      P("Distances are computed in a normalised metric (each variable divided by its range in the data), so that "
        "variables with different units are comparable. By default ε is the minimum distance between two "
        "training samples (the rule of the paper); forced moves on fixed variables do not count in the distance."),
      FIG(os.path.join(FIGDIR, "fig_2d_en.png"), 125,
          "Figure 3 – Two-variable example with the constraint x<sub>1</sub> + x<sub>2</sub> ≤ 0.4 and a single anchor "
          "sample (star), which lies outside F. The dashed box is the intersection of the optimal leaves of the trees "
          "represented by the sample; its analytic centre restricted to F is the candidate (square). The refinement "
          "leads to the final solution (cross)."),
      P("5.4 Leaves with several samples: leaf anchoring", h2),
      P("If the trees are not fully grown (e.g. <font name='Mono'>min_samples_leaf</font> &gt; 1 or limited depth) "
        "a leaf is worth the mean of the samples it contains, and the lowest leaf of a tree need not contain its "
        "best sample. For this reason, by default (<font name='Mono'>anchor=\"leaf\"</font>) rfopt starts from the "
        "optimal leaf of each tree among those meeting F, takes the best sample inside it as representative, "
        "groups the trees with the same representative and intersects their optimal leaves. Samples are visited "
        "by number of represented trees."),
      P("With unit leaves and no constraints this rule coincides with the one in the paper, which is still "
        "available with <font name='Mono'>anchor=\"sample\"</font>. With constraints the advantage is clear, "
        "because the constraints already enter the choice of the leaves (section 8). Theorems 1 and 2 of the paper, "
        "however, hold only for unit leaves: with larger leaves the method remains correct, but its justification "
        "is empirical."),
      P("5.5 Refinement by exact line searches", h2),
      P("Along a line x + t·v the forest is a step function of the single variable t. rfopt computes its "
        "<b>exact</b> profile: it traverses all trees at once, splits the feasible segment at every threshold the "
        "line crosses and sums the contributions. It thus finds the global minimum along that line without "
        "sampling, and moves to the best piece."),
      FIG(os.path.join(FIGDIR, "fig_line_en.png"), 155,
          "Figure 4 – Exact profile of a forest of 100 trees along a line in three dimensions."),
      P("The directions tried are the free variables, the same directions projected on the active constraints (to "
        "slide along an oblique constraint) and a few random directions; the process is repeated until no "
        "direction improves, starting from the best candidates of the heuristic. Each single search is exact, but "
        "overall the refinement is a local search: it may stop at a point from which no single direction "
        "improves. Only when F is one-dimensional (for instance with d − 1 fixed variables) does one search give "
        "the global optimum. The refinement does not replace the heuristic: it needs it to start from the right "
        "region."),
      P("5.6 The certificate: lower bound and gap", h2),
      P("For each tree, rfopt finds the lowest-valued leaf among those meeting F (with box tests and, only when "
        "needed, a small linear program). The weighted mean of these minima is a <b>guaranteed lower bound</b>: "
        "no point of F can make every tree worth less than its own minimum. The gap = R(x*) − LB therefore tells "
        "by how much, at most, the solution found is away from the true optimum."),
      P("The bound is exact only if there is a point where all trees are at their minimum. With bootstrapping "
        "this usually does not happen (figure 2: the minima of the individual trees lie in different places), so "
        "the bound is often loose and the gap overestimates the true error. It becomes tight when the trees are "
        "smoother (large leaves) or agree with each other. A notable case: with ExtraTrees in its default "
        "configuration (no bootstrap, unit leaves) every tree has its minimum at the best sample, the gap is zero "
        "and the optimum is proven. Such a model, however, never proposes new combinations: its optimum is always "
        "the best observed point."),
      ]

# ------------------------------------------------------------------ 6
S += [P("6. Reading the results", h1),
      L("<font name='Mono'>solve()</font> returns an <font name='Mono'>OptimizationResult</font> object with these "
        "main fields:"),
      T([["Field", "Meaning"],
         ["x, x_dict", "solution (vector, or dictionary name → value)"],
         ["fun", "forest value at the solution"],
         ["lower_bound", "certified bound on the true optimum (upper bound if sense=\"max\")"],
         ["gap, rel_gap", "maximum distance from the true optimum, absolute and relative"],
         ["trees_at_optimum", "fraction of trees that, at the solution, take their minimum feasible value"],
         ["x_heuristic, fun_heuristic", "solution and value before the refinement"],
         ["candidates, candidate_values, candidate_kinds", "all evaluated candidates, with value and type "
          "(center_inbag, center_group, sample, proj_F, proj_leaf, polish)"],
         ["anchors", "indices of the anchor samples used"],
         ["n_evaluations, timing", "forest evaluations and time of each phase in seconds"],
         ["summary()", "text summary"]], [52, 118]),
      L("Some practical criteria to interpret the result:"),
      *B(["<b>Small gap</b> with respect to the precision of interest: the solution is in fact optimal, nothing "
          "more is needed.",
          "<b>Large gap</b>: it does not mean that the solution is poor, because the bound can be loose. The useful "
          "comparison is with the <b>error of the model</b> (out-of-bag or cross-validation error): if the "
          "differences at stake are much smaller than the prediction error, further optimisation has no practical "
          "meaning, and an experimental check is the better next step.",
          "<b>Objective close to zero</b>: the relative gap blows up (as in the example of section 3); look at the "
          "absolute one.",
          "<b>trees_at_optimum</b> high (above 90 %) means that almost all trees agree: the bound is tight and the "
          "solution reliable.",
          "For comparisons with published results use <font name='Mono'>fun_heuristic</font> with the settings of "
          "section 7."]),
      ]

# ------------------------------------------------------------------ 7
S += [P("7. Options of solve()", h1),
      T([["Option", "Default", "Meaning and when to change it"],
         ["M", "10", "number of accepted anchor samples. 10 is almost always enough; increase it (20–40) with many "
          "constraints"],
         ["n_proj", "10", "maximum number of projections on leaf ∩ F per sample"],
         ["eps", "paper rule", "compatibility radius in the normalised metric; a larger value accepts samples "
          "farther from F"],
         ["anchor", "\"leaf\"", "\"leaf\": optimal leaf per tree (section 5.4); \"sample\": the rule of the paper"],
         ["center", "\"analytic\"", "centre of the regions: analytic or \"chebyshev\" (largest inscribed ball)"],
         ["weights", "\"range\"", "metric: 1/data range; None for the Euclidean metric of the paper; or a weight "
          "vector"],
         ["polish", "True", "enables the refinement; False keeps the heuristic only"],
         ["polish_starts", "3", "how many of the best candidates to refine"],
         ["polish_sweeps", "20", "maximum number of passes over the directions"],
         ["polish_random", "2·d", "random directions per pass"],
         ["certify", "True", "computes lower bound and gap"],
         ["seed", "0", "random seed (order of the leaves and random directions): results are reproducible"]],
        [30, 30, 110]),
      L("To reproduce the method of the paper:"),
      C('res = opt.solve(anchor="sample", polish=False, weights=None, M=4)'),
      P("There is also the compact form "
        "<font name='Mono'>optimize_forest(rf, X, y, A_ub=A, b_ub=b, M=10)</font>, which accepts both the "
        "constructor options and those of <font name='Mono'>solve()</font>."),
      ]

# ------------------------------------------------------------------ 8
S += [P("8. Performance", h1),
      L("<b>Tripod example of the paper</b> (100 forests of 25 trees, M = 4), compared with a 1000 × 1000 grid. In "
        "all 100 cases the lower bound did not exceed the grid optimum."),
      T([["Case", "Heuristic only: mean error, wrong basins", "With refinement", "Mean certified gap"],
         ["Bounds only, anchor=\"sample\"", "4.1 %, 20 of 100 (paper: 5.5 %, 22 of 100)", "0.09 %, 4 of 100", "20 %"],
         ["Bounds only, anchor=\"leaf\"", "3.7 %, 18 of 100", "0.09 %, 5 of 100", "20 %"],
         ["Triangle constraint", "0 %, 0 of 100", "0 %, 0 of 100", "1 %"]], [42, 58, 36, 34]),
      L("<b>Synthetic problem with 12 variables</b> (1000 trees, 1000 samples), compared with differential evolution "
        "on the same 2-core machine:"),
      T([["Case", "rfopt", "Differential evolution"],
         ["No constraints", "0.792 in 1.6 s", "0.793 in 35 s"],
         ["3 linear constraints", "0.906 in 4.9 s", "0.909 in 33 s"]], [56, 57, 57]),
      L("<b>Effect of leaf size</b> (8 multimodal functions, 6 variables, 300 trees): error of the heuristic without "
        "refinement, in % of the target range, with respect to the best value found by any method; each cell "
        "shows anchor=\"leaf\" / anchor=\"sample\"."),
      T([["min_samples_leaf", "1", "3", "5", "10"],
         ["Bounds only", "0.64 / 0.64", "2.57 / 2.70", "2.20 / 2.42", "1.18 / 1.50"],
         ["2 linear constraints", "7.9 / 10.2", "4.9 / 7.3", "4.1 / 6.8", "3.1 / 5.6"]], [38, 33, 33, 33, 33]),
      P("With constraints, leaf anchoring also needs about 40 % fewer evaluations. After the refinement the two "
        "variants are equivalent. The certified gap shrinks as the leaves grow: about 16 % with unit leaves, 1.5 % "
        "with 10 samples per leaf (no constraints)."),
      ]

# ------------------------------------------------------------------ 9
S += [P("9. Limitations and good practice", h1),
      *B(["<b>No a-priori guarantee of global optimality.</b> The gap is the only certain measure of quality; with "
          "bootstrap forests it is often pessimistic.",
          "<b>The optimum of a model is not the optimum of the process.</b> The forest is accurate only where there "
          "are data: the solution should be checked experimentally, and solutions in sparsely sampled regions "
          "treated with caution.",
          "<b>Supported models:</b> RandomForestRegressor, ExtraTreesRegressor, lists of regression trees, with a "
          "single output. Gradient boosting is not supported yet.",
          "<b>Continuous variables.</b> For integer variables the solution can be rounded and evaluated with "
          "<font name='Mono'>opt.predict(x)</font>; native support is not available yet.",
          "<b>Training data in the original order</b>, otherwise the heuristic degrades (with a warning).",
          "<b>Models saved with old scikit-learn versions</b> (e.g. the Tripod bundle, saved with 1.2) must be loaded "
          "in an environment with that version; rfopt rebuilds the bootstrap samples from the tree seeds anyway.",
          "<b>Numerical precision.</b> scikit-learn compares the variables in single precision with the thresholds: "
          "rfopt replicates the same comparison, so the reported values match "
          "<font name='Mono'>model.predict</font>."]),
      ]

# ------------------------------------------------------------------ 10
S += [P("10. References", h1),
      *B(["M. Leonesio, L. Fagiano, <i>A scalable, approximate optimization approach for random forests under "
          "polytopic constraints</i>, Information Sciences 746 (2026) 123435, doi:10.1016/j.ins.2026.123435.",
          "Code of the academic example: Zenodo, doi:10.5281/zenodo.13753598.",
          "L. Breiman, <i>Random forests</i>, Machine Learning 45 (2001) 5–32.",
          "P. Geurts, D. Ernst, L. Wehenkel, <i>Extremely randomized trees</i>, Machine Learning 63 (2006) 3–42.",
          "V. V. Mišić, <i>Optimization of tree ensembles</i>, Operations Research 68 (2020) 1605–1624.",
          "S. Boyd, L. Vandenberghe, <i>Convex Optimization</i>, Cambridge University Press, 2004 (analytic centre, "
          "Chebyshev centre)."]),
      ]

def glue(story):
    from reportlab.platypus import CondPageBreak
    W = 170 * mm

    def H(f):
        if isinstance(f, KeepTogether):
            return sum(H(c) for c in f._content)
        return f.wrap(W, 1e6)[1]
    out = []
    for i, f in enumerate(story):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2", "lead") and i + 1 < len(story):
            need = 0.0
            j = i
            while j < len(story) and isinstance(story[j], Paragraph) and story[j].style.name in ("h1", "h2", "lead"):
                need += H(story[j]) + 14; j += 1
            if f.style.name == "lead" or (j < len(story) and not isinstance(story[j], Paragraph)):
                if j < len(story):
                    need += min(H(story[j]), 110 * mm)
            else:
                need += 30 * mm
            if j == i + 1 or f.style.name != "h2" or not (i > 0 and isinstance(story[i - 1], Paragraph) and story[i - 1].style.name == "h1"):
                out.append(CondPageBreak(need))
        out.append(f)
    return out


S = glue(S)
doc = Doc(os.path.join(HERE, "..", "rfopt_manual.pdf"), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
          topMargin=20 * mm, bottomMargin=22 * mm, title="rfopt – User manual", author="Marco Leonesio",
          subject="Optimisation of random forests under linear constraints")
fr = Frame(20 * mm, 22 * mm, 170 * mm, 255 * mm, id="f")
doc.addPageTemplates([PageTemplate("cover", [fr]), PageTemplate("main", [fr], onPage=footer)])
doc.multiBuild(S)
print("ok")

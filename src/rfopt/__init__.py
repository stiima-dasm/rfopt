"""rfopt — scalable approximate optimisation of random forests under polyhedral constraints."""
from .ensemble import TreeEnsemble
from .geometry import FeasibleSet
from .optimizer import ForestOptimizer, OptimizationResult, optimize_forest

__all__ = ["ForestOptimizer", "OptimizationResult", "optimize_forest", "TreeEnsemble", "FeasibleSet"]
__version__ = "0.1.0"

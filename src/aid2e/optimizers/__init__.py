# SPDX-FileCopyrightText: 2026 AID(2)E
# SPDX-License-Identifier: MIT

from aid2e import __MAIN_VERSION__
from .base import BaseOptimizer, SearchSpace, Trial, compute_pareto_front

__version__ = __MAIN_VERSION__
__all__ = [
    "AxOptimizer",
    "AxOptimizerConfig",
    "AID2EProblem",
    "BaseOptimizer",
    "compute_pareto_front",
    "PyMOOOptimizer",
    "PyMOOOptimizerConfig",
    "PyMOOProblem",
    "SearchSpace",
    "Trial",
]

# Lazy import: do not use Ax if only executing workflow for Trial
def __getattr__(name):
    if name in ("AxOptimizer", "AxOptimizerConfig"):
        from .ax import AxOptimizer, AxOptimizerConfig
        return {
            "AxOptimizer": AxOptimizer,
            "AxOptimizerConfig": AxOptimizerConfig,
        }[name]

    if name in (
        "PyMOOProblem",
        "PyMOOOptimizer",
        "PyMOOOptimizerConfig",
        "AID2EProblem",
    ):
        from .pymoo import (
            AID2EProblem,
            PyMOOOptimizer,
            PyMOOOptimizerConfig,
            PyMOOProblem,
        )
        return {
            "PyMOOProblem": PyMOOProblem,
            "PyMOOOptimizer": PyMOOOptimizer,
            "PyMOOOptimizerConfig": PyMOOOptimizerConfig,
            "AID2EProblem": AID2EProblem,
        }[name]

    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )

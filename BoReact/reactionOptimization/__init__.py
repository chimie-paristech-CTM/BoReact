"""
reactionOptimization subpackage
==============================

Compute conversion/selectivity from GC-FID peaks and recommend next experiments via
Bayesian optimization.

Main API
--------

- BayesianOptimizer: build a campaign, ingest past data, and recommend next batch.

Usage
-----
from plasmAI.reactionOptimization import (
    BayesianOptimizer
)
"""

from .BayesianOptimizer import BayesianOptimizer

__all__ = [
    "BayesianOptimizer",
]
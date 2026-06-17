# reactionOptimization

`reactionOptimization` provides a Bayesian Optimization framework for
reaction parameter tuning inside plasmAI.

The module builds optimization campaigns, recommends new experiments,
and generates datasets used by the UI (convergence curves, acquisition
plots, parameter importance, and coverage projections).

------------------------------------------------------------------------

## Overview

### BayesianOptimizer

Core optimization engine built on **BayBE**.

Features:
- Discrete, categorical and molecular parameter support
- Gaussian Process surrogate model
- Single and multi-target optimization
- Multiple encoders for chemical species:
  - CHEMBERTA
  - T5
  - CHEMPROP
  - MORDRED
- Multiple recommenders:
  - Bayesian Optimization
  - Latin Hypercube Sampling (LHS)
  - Random sampling

Key capabilities:
- Next experiment recommendation
- Posterior statistics
- Acquisition function slices
- Parameter importance (Spearman or SHAP)
- PCA-based coverage projection

------------------------------------------------------------------------

### optimizer_main

High-level entry point used by the UI layer.

It:
1. Initializes the optimizer
2. Loads existing experimental data
3. Computes datasets for visualization:
    - convergence curves
    - acquisition and posterior slices
    - importance metrics
    - coverage projection
    - next recommendations

------------------------------------------------------------------------

### dataclasses

Defines optimization configuration objects:

-   `OptimizationParameter`
-   `ParameterType`
-   `recommenderBO`

------------------------------------------------------------------------

## Usage

``` python
from plasmAI.reactionOptimization.optimizer_main import main

results = main(
    experimental_data="data.xlsx",
    parameter_optimization=params,
    target_name="Conversion",
    batch_size=1,
)
```

The returned dictionary contains all datasets required for plotting and
UI visualization.

------------------------------------------------------------------------

## Notes

-   Initial exploration can be performed using LHS sampling.
-   Bayesian recommendations require at least a few observed
    experiments.
-   All optimization parameters must be discrete, categorical or molecular.

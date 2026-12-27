<p align="center">
  <img src="BoReact/ui/icons/BoReact.png" width="550">
</p>

<p align="center">
  <a href="https://github.com/chimie-paristech-CTM/BoReact/releases/latest/download/BoReact.exe"><img src=".github/download-windows.svg" alt="Download BoReact for Windows x64 (.exe)"></a>
  &nbsp;
  <a href="https://github.com/chimie-paristech-CTM/BoReact/releases/latest/download/BoReact.dmg"><img src=".github/download-macos.svg" alt="Download BoReact for macOS on Apple Silicon (.dmg)"></a>
</p>
<p align="center">
  <sub>The macOS app is not notarized. Gatekeeper may block it on first launch.</sub>
</p>

BoReact is a user-friendly desktop UI for **Bayesian optimization in chemistry workflows**. It is designed for researchers who want practical experiment recommendations without having to build a BO stack from scratch.

The optimization engine is based on the **[BayBE](https://emdgroup.github.io/baybe/)** library and wrapped so the UI can directly generate recommendations, convergence tracking, parameter importance, and coverage projections.

## What BoReact does

- Loads experimental data from Excel.
- Defines discrete and categorical reaction parameters.
- Optimizes a selected target (maximize or minimize).
- Supports recommendation modes:
  - Bayesian (BayBE GP + qLogEI)
  - Random
  - LHS (Latin Hypercube for exploration)
- Displays optimization outputs in a structured dashboard:
  - Convergence
  - Acquisition/posterior views
  - Variable importance
  - 2D coverage projection
  - Next experiment recommendations

## Installation (with `uv`)

Requirements:
- Python **3.13+**
- [`uv`](https://docs.astral.sh/uv/)

From the project root:

```powershell
# 1) Create environment and install dependencies from lockfile
uv sync

# 2) Run the application
uv run python BoReact/ui/main_window.py
```

Optional (if you prefer explicit activation):

```powershell
uv venv
.\.venv\Scripts\Activate.ps1
uv pip install -e .
python BoReact/ui/main_window.py
```

## End-to-end tests

Run the five optimization cases and five focused cache tests from the repository root on Windows after `uv sync`.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v -b
```

Alternatively, run `uv run --locked python -m unittest discover -s tests -v -b`.
For the [fast cache tests](tests/test_cache.py) alone, append `-p test_cache.py`.
For the full optimization and reopen case alone, append `-k reopen`.

[The suite](tests/test_e2e.py) opens the Qt window offscreen, supplies the file
picker result, configures the widgets and runs the real Bayesian optimizer.
Each test gets a temporary settings directory. The two Production cases verify
that rows 33 and 34 lack Temp and Production before removing those rows from a
temporary copy of `fabian_opt45.xlsx`.

| Case | Objectives in order | Batch |
| --- | --- | --- |
| production | Maximize Production | 1 |
| energy | Minimize Energy | 1 |
| pareto | Maximize Production, minimize Energy | 3 |
| synthetic | Maximize Objective_1 and Objective_2 | 5 |
| reopen | Maximize Production, reopen in a fresh window and repeat without remapping | 3 |

Each row in [expected](tests/expected/) contains four recommended inputs in
workbook order, then predicted means and then standard deviations in objective
order. Inputs and batch order must match exactly for every reference row.
The Pareto case compares the first two points to references. Its third point
varies across runners and must be distinct, on the grid, and have finite
predictions with nonnegative standard deviations. Predictions for reference rows use relative
tolerance `5e-5` (0.005%) and absolute tolerance `1e-6` for both means and
standard deviations. Tests never rewrite references.
Review changes against repeated runs with seed 42 before updating them.
The coarse test grids keep runs short. BayBE can match a historical row to
multiple grid points and use the first match, so these results are regression
fixtures only.

## Backend module (`BoReact/reactionOptimization`)

This package contains the optimization logic used by the UI.

- `BayesianOptimizer.py`
  - Core optimization engine wrapping BayBE.
  - Builds search space from `OptimizationParameter` definitions.
  - Handles recommenders (Bayesian, Random, LHS).
  - Produces data for UI plots/cards:
    - convergence
    - acquisition (1D)
    - posterior (1D mean/std)
    - importance (SHAP or Spearman)
    - PCA-based coverage projection
    - next recommendations

- `optimizer_main.py`
  - Main orchestration entrypoint used by the UI.
  - Instantiates `BayesianOptimizer`, computes all result datasets, and returns a single result dictionary consumed by the output panels.

- `dataclasses.py`
  - Shared config models/enums:
    - `OptimizationParameter`
    - `ParameterType` (`DISCRETE`, `CATEGORICAL`, `MOLECULAR`, `TASK`)
    - `recommenderBO` (`RANDOM`, `BAYESIAN`, `LHS`)
    - `EncoderType`   (`MORDRED`, `T5_BASE_CHEM`, `CHEMBERTA`, `CHAMELEON`)
    - `TransferLearning` (`NONE`, `NAIVE`, `TWO_PHASE`)

## UI structure (`BoReact/ui`)

The UI is built with **PySide6 (Qt for Python)** and follows a modular panel architecture.

- `main_window.py`
  - Application window entrypoint.
  - Loads `BayesianOptPanel` into a stacked central layout.
  - Applies global style/palette and app icon.

- `qt.py`
  - Centralized Qt imports and aliases used across UI modules.

- `utils.py`
  - UI helper components:
    - `Spinner` loading indicator
    - `Worker` class for running long BO tasks in a `QThread`
    - shared Matplotlib toolbar/style helpers

- `optimization_panel/bayesian_panel.py`
  - Main BO screen layout:
    - left column: inputs and run/reset actions
    - right column: outputs
  - Converts UI inputs into backend dataclasses.
  - Calls `reactionOptimization.optimizer_main.main` asynchronously.

- `optimization_panel/input_panels/`
  - `excel_input_panel.py`: Excel import, preview, and target/parameter selection.
  - `param_panel.py`: parameter space definition (discrete/categorical).
  - `advanced_panel.py`: batch size, objective, recommender strategy.
  - `main_input_panel.py`: composes all input sections and persists settings cache.

- `optimization_panel/output_panels/`
  - `output_panel.py`: orchestrates all result widgets.
  - `convergence.py`: convergence view.
  - `acquistion.py`: acquisition/posterior visualization.
  - `var_importance.py`: parameter importance display.
  - `projection.py`: 2D projection/coverage plot.
  - `recommendation.py`: recommended next experiments.

## High-level flow

1. User loads an experiment table and defines optimization space in the UI.
2. UI converts settings to `OptimizationParameter` objects.
3. `optimizer_main.main(...)` runs BayBE-based optimization.
4. Returned result dict is distributed to output panels for visualization.
5. User receives recommended next experiments to run in the lab.

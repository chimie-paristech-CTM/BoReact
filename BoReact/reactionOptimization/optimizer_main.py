from typing import Dict, Tuple, Optional, List
from BoReact.reactionOptimization.BayesianOptimizer import BayesianOptimizer
from BoReact.reactionOptimization.dataclasses import OptimizationParameter, recommenderBO


def main(
    experimental_data: str,
    parameter_optimization: List[OptimizationParameter],
    target_name: str = "Conversion",
    batch_size: int = 1,
    objective: str = "maximize",
    recommender_type = recommenderBO.BAYESIAN
) -> Dict[str, object]:
    """
    Build BO campaign from inputs and compute all datasets needed by the UI graphics.

    Returns a dict with keys:
      - 'convergence'         → optimizer.get_convergence()
      - 'acquisition_1d'      → {param: optimizer.get_acquisition_1d(param)}
      - 'posterior_1d'        → {param: optimizer.get_posterior_1d(param)}
      - 'acquisition_2d'      → optimizer.get_acquisition_2d(p1, p2)   (if ≥2 params)
      - 'importance'          → optimizer.get_importance()
      - 'coverage'            → optimizer.get_coverage_projection()
      - 'next_recommendation' → optimizer.get_next_recommendation(batch_size)
      - 'meta'                → {'params': [...], 'target': str}

    Notes:
      - 1D/2D acquisition/posterior slices fix the *other* parameters internally
        at the best observed setting (or mid-grid if none observed yet).
      - Keep this function simple; extend later if you need custom fixed points.
    """

    # 1) Init optimizer and ingest existing data (if any)
    optimizer = BayesianOptimizer(
        parameters=parameter_optimization,
        target_name=target_name,
        experimental_data=experimental_data,
        objective=objective,
        recommender=recommender_type
    )

    print(f"Loaded {len(optimizer.experimental_opt_df)} existing experiments.")

    # List of parameters in this optimization
    params = list(optimizer.opt_params)
    num_params = list(optimizer._numeric_params)
    cat_params = list(optimizer._categorical_params)

    # 2) Convergence (best-so-far curve + observed y)
    convergence = optimizer.get_convergence()

    print(f"Convergence data: {convergence}")

    # 3) Acquisition (1D) + Posterior (1D)
    acquisition_1d_params = num_params  # do all by default

    print(recommender_type)

    # First four observations we do not make use of Bayesian recommender
    if len(optimizer.experimental_opt_df.index) > 4:
      acquisition_1d = {}
      posterior_1d = {}
      for p in acquisition_1d_params:
        if p in num_params:
          acquisition_1d[p] = optimizer.get_acquisition_1d(p)
          print(f"Computed 1D acquisition for param: {p}")
          posterior_1d[p] = optimizer.get_posterior_1d(p)

      print(f"Got 1D acquisition/posterior for params: {list(acquisition_1d.keys())}")

      importance = optimizer.get_importance(method="SHAP")
      print(f"Got importance for params: {list(importance.keys())}")
    else:
      acquisition_1d = None
      posterior_1d = None
      importance = None

    # 7) Next recommendation card(s)
    next_recommendation = optimizer.get_next_recommendation(batch_size=batch_size)

    # 6) Get coverage with next points (2D projection of tried points)
    if len(optimizer.experimental_opt_df.index) > 4:
      coverage = optimizer.get_coverage_projection(next_recommendation)
      print(f"Got coverage for param pair: {coverage['x']}, {coverage['y']}")
    else:
      coverage = None

    print(f"Got stats: acquisition_1d={acquisition_1d is not None}, importance={importance is not None}, coverage={coverage is not None}")


    print(f"Next recommendation: {next_recommendation}")

    historical_data_df = optimizer.experimental_opt_df

    # 8) Bundle for the UI layer
    return {
        "convergence": convergence,
        "acquisition_1d": acquisition_1d,
        "posterior_1d": posterior_1d,
        "importance": importance,
        "coverage": coverage,
        "next_recommendation": next_recommendation,
        "objective": objective,
        "meta": {"params": params, "num_params": num_params, "cat_params": cat_params, "target": target_name, "historical_data": historical_data_df},
    }
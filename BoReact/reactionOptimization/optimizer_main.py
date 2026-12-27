from typing import Dict, Tuple, Optional, List
from BoReact.reactionOptimization.BayesianOptimizer import BayesianOptimizer
from BoReact.reactionOptimization.dataclasses import OptimizationParameter, recommenderBO


def main(
    experimental_data: str,
    parameter_optimization: List[OptimizationParameter],
    batch_size: int = 1,
    recommender_type = recommenderBO.BAYESIAN,
    target_objectives: Dict[str, str] = {},
    acquisition_function = None,
    transfer_learning = None,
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
        experimental_data=experimental_data,
        recommender=recommender_type,
        target_objectives=target_objectives,
        acquisition_function=acquisition_function,
        transfer_learning = transfer_learning
    )

    print(f"Loaded {len(optimizer.experimental_opt_df)} existing experiments.")

    # List of parameters in this optimization
    params = list(optimizer.opt_params)
    num_params = list(optimizer.numeric_params)
    cat_params = list(optimizer.categorical_params)
    mol_params = list(optimizer.molecular_params)
    target_names = list(optimizer.target_objectives.keys())

    # 2) Convergence (best-so-far curve + observed y)
    if optimizer.multi_BO:
      convergence = optimizer.get_pareto_front()
    else:
      convergence = optimizer.get_convergence_1D()

    print(f"Convergence data: {convergence}")
  
    # 3) Acquisition (1D) + Posterior (1D)
    acquisition_1d_params = num_params  # do all by default

    print(recommender_type)

    acquisition_message = None
    if optimizer.has_model_data:
      if acquisition_function.name == "qLogNEHVI" and not convergence.get("iter"):
        acquisition_message = "The qLogNEHVI heatmap needs one\nfully measured experiment."
      acquisition_1d = {}
      posterior_1d = {}
      for p in acquisition_1d_params:
        if not acquisition_message:
          acquisition_1d[p] = optimizer.get_acquisition_1d(p)
          print(f"Computed 1D acquisition for param: {p}")
        posterior_1d[p] = optimizer.get_posterior_1d(p)

      print(f"Got 1D acquisition/posterior for params: {list(acquisition_1d.keys())}")
    else:
      acquisition_1d = None
      posterior_1d = None
      
    # 7) Next recommendation card(s)
    next_recommendation = optimizer.get_next_recommendation(batch_size=batch_size)
    print(f"Next recommendation: {next_recommendation}")

    # 6) Get coverage with next points (2D projection of tried points) 
    if len(optimizer.experimental_opt_df.index) > 4:
      coverage = {}
      importance = {} if optimizer.has_model_data else None
      for i, target in enumerate(target_names):
        coverage[target] = optimizer.get_coverage_projection(next_recommendation, target)
        print(f"Got coverage for param pair: {coverage[target]['x']}, {coverage[target]['y']}")
        if importance is not None:
          importance[target] = optimizer.get_importance(method="SHAP", target_name=target, index=i)
    else:
      coverage = None
      importance = None

    print(f"Got stats: acquisition_1d={acquisition_1d is not None}, importance={importance is not None}, coverage={coverage is not None}")

    historical_data_df = optimizer.experimental_opt_df

    # 8) Bundle for the UI layer
    return {
        "convergence": convergence,
        "acquisition_1d": acquisition_1d,
        "acquisition_message": acquisition_message,
        "posterior_1d": posterior_1d,
        "importance": importance,
        "coverage": coverage, 
        "next_recommendation": next_recommendation,
        "objective": target_objectives,
        "tl_mode": transfer_learning.name,
        "meta": {"params": params, "num_params": num_params, "cat_params": cat_params, "mol_params": mol_params, "target": optimizer.target_names, "historical_data": historical_data_df},
    }
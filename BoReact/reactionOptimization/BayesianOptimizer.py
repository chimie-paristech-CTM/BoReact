from baybe import targets
from baybe.parameters import NumericalDiscreteParameter, CategoricalParameter, CategoricalEncoding
from baybe.searchspace import SearchSpace
from baybe.objectives import SingleTargetObjective, ParetoObjective
from baybe.targets import NumericalTarget
from baybe.acquisition import qLogExpectedImprovement, qLogNParEGO
from baybe.surrogates import GaussianProcessSurrogate
from baybe.recommenders import (
    BotorchRecommender,
    RandomRecommender,
    TwoPhaseMetaRecommender,
)
from baybe.insights.shap import SHAPInsight
from baybe.kernels import ScaleKernel, MaternKernel
from baybe.priors.basic import GammaPrior


import os
import operator
from typing import Dict, List, Optional, Tuple
from scipy.stats import qmc

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import MinMaxScaler, StandardScaler
from baybe import Campaign
from BoReact.reactionOptimization.dataclasses import OptimizationParameter, ParameterType, recommenderBO
import logging
import math


logger = logging.getLogger(__name__)

class BayesianOptimizer:

    def __init__(self, parameters: List[OptimizationParameter], experimental_data: Path = None, \
                 recommender: recommenderBO = recommenderBO.BAYESIAN, target_objectives: Dict[str, str] = {}):
        
        """Initalize bayesian optimizer for target optimization.

        Args:
            parameters (dict): Dictionary of numerical parameter optimization bounds / search space
            target_name (str): Name of target to optimize
            experimental_data (Path, optional): Path of .xlsx file containing experimental data 
        """
        
        self._recommender_type = recommender
        self._parameters: List[OptimizationParameter] = parameters
        self.target_objectives: Dict[str, str] = target_objectives
        self.target_names = list(target_objectives.keys())
        self.multi_BO = len(self.target_names) > 1


        # 1) Build discrete parameter objects and remember their grids
        self.opt_params: List[str] = []
        self._param_vars: List = []
        self._param_values: Dict[str, np.ndarray] = {}

        
        for opt_param in self._parameters:
            if not opt_param.values:
                continue
                
            if opt_param.param_type == ParameterType.CATEGORICAL:
                vals_raw = opt_param.values
                ative_vals = opt_param.active

                # Try to convert to float
                try:
                    vals_num = [float(v) for v in vals_raw]
                    numeric = True
                except Exception:
                    numeric = False

                if numeric:
                    # numeric categorical → treat as discrete numeric grid
                    vals = np.array(vals_num, dtype=float)
                    param_obj = NumericalDiscreteParameter(
                        opt_param.param_name,
                        values=list(vals)
                    )
                else:
                    # real categorical
                    vals = np.array(vals_raw,   dtype=object)
                    param_obj = CategoricalParameter(
                        opt_param.param_name,
                        values=list(vals),
                        encoding=CategoricalEncoding.OHE,
                        active_values=ative_vals
                    )

            elif opt_param.param_type == ParameterType.DISCRETE:
                pmin, pmax, step = tuple(opt_param.values)
                vals = np.arange(pmin, pmax + 1e-12, step)  # include upper bound numerically
                vals = np.unique(np.round(vals.astype(float), 12))
                param_obj = NumericalDiscreteParameter(
                    opt_param.param_name, values=list(vals), tolerance=float(step) / 10.0
                )

            self._param_vars.append(param_obj)
            self._param_values[opt_param.param_name] = vals
            self.opt_params.append(opt_param.param_name)

        
        # Categorical String parameters
        self._categorical_params = {
            p.param_name
            for p, var in zip(self._parameters, self._param_vars)
            if isinstance(var, CategoricalParameter)
        }

        # Numerical Discrete parameters
        self._numeric_params = set(self.opt_params) - self._categorical_params


        # Keep list with target appended (handy for slicing)
        self.opt_params_with_target = list(self.opt_params) + self.target_names

        # Construct Search Space of optimization model
        self.searchspace = SearchSpace.from_product(parameters=self._param_vars)

        print("THE SEARCH SPACE OBJECT:")
        print(self.searchspace)
        print(f"Length of target objectives: {len(self.target_objectives.keys())}")

        if not self.multi_BO: 
            objective_opt = self.target_objectives[self.target_names[0]]
            # Define objective
            if objective_opt.lower() == "minimize":
                self.objective = SingleTargetObjective(target=NumericalTarget(name=self.target_names[0], mode="MIN"))
            else:
                self.objective = SingleTargetObjective(target=NumericalTarget(name=self.target_names[0], mode="MAX"))
        else:   
            targets = [] 
            for target in self.target_objectives.keys():
                    if self.target_objectives[target].lower() == "minimize":
                        targets.append(NumericalTarget(name=target, minimize=True))
                    else:
                        targets.append(NumericalTarget(name=target, minimize=False))
            self.objective = ParetoObjective(targets=targets)
            
        
        # Set up kernel with adaptive hyperprior
        feat_dim = len(self.searchspace.comp_rep_columns)
        print(f"Dimensionality of the search space: {feat_dim}")
        x = math.sqrt(feat_dim)
        l_mean = 0.4 * x + 4.0

        lengthscale_prior = GammaPrior(2.0*l_mean, 2.0)
        lengthscale_initial_value = l_mean
        outputscale_prior = GammaPrior(1.0*l_mean, 1.0)
        outputscale_initial_value = l_mean

        kernel_adaptive =  ScaleKernel(
            MaternKernel(
                nu=2.5,
                lengthscale_prior=lengthscale_prior,
                lengthscale_initial_value=lengthscale_initial_value,
            ),
            outputscale_prior=outputscale_prior,
            outputscale_initial_value=outputscale_initial_value,
        )

        # Set up your surrogate and acquisition
        self.surrogate  = GaussianProcessSurrogate(kernel_or_factory=kernel_adaptive)

        if self.multi_BO:
            self.acquisition = qLogNParEGO()
        else:
            self.acquisition = qLogExpectedImprovement()

        # Initialize Bayesian Optimization recommender
        self.recommender = BotorchRecommender(surrogate_model=self.surrogate, acquisition_function=self.acquisition)

        # Create campaign with optimization variables
        self.campaign = Campaign(
        searchspace=self.searchspace,
        recommender=self.recommender,
        objective=self.objective,
        )

        # 6) Measurement history we’ll use for plots (copy kept locally for convenience)
        self.experimental_opt_df: pd.DataFrame = pd.DataFrame(columns=self.opt_params_with_target)

        # 7) Optionally ingest existing data
        if experimental_data and Path(experimental_data).exists():
            try:
                df_in = pd.read_excel(experimental_data)
                cols = [c for c in self.opt_params_with_target if c in df_in.columns]
                df_in = df_in[cols].dropna(how="any")
                if not df_in.empty:
                    self.experimental_opt_df = df_in.reset_index(drop=True).copy()
                    # Feed to BayBE
                    self.campaign.add_measurements(
                        self.experimental_opt_df, numerical_measurements_must_be_within_tolerance=False
                    )
            except Exception as e:
                logger.warning("Failed to read initial experimental data: %s", e)


    def recommend_next_batch(self, batch_size=1) -> pd.DataFrame:
        """Recommends the next batch of experiments to run, based on the current campaign state and the chosen recommender type.

        Args:
            batch_size (int, optional): Number of recommendations. Defaults to 1.

        Returns:
            pd.DataFrame: recommended batch of experiments
        """

        # Add recommendation
        if self._recommender_type == recommenderBO.RANDOM:
            print('RANDOM RECOMMENDATION')
            # Set-up random recommender just for recommendations
            self.recommender_random = RandomRecommender()
            # Set-up campaign
            self.campaign_random = Campaign(
            searchspace=self.searchspace,
            recommender=self.recommender_random
            )
            # Give random recommendation
            recommendation = self.campaign_random.recommend(batch_size=batch_size)
        elif self._recommender_type == recommenderBO.LHS:
            print('LHS RECOMMENDATION')
            recommendation = self.get_initial_lhs_samples(n_samples=batch_size)
        else:
            print('BAYESIAN RECOMMENDATION')
            recommendation = self.campaign.recommend(batch_size=batch_size)

        return recommendation

    def get_initial_lhs_samples(self, n_samples: int = 5) -> pd.DataFrame:
        """Acquire LHS samples from the discrete search space. Good for initial exploration before we have data to fit a surrogate.
        Uses the Scipy LHS implementation, which is designed for continuous spaces, but we will map the samples to our discrete grids.

        This method creates space-filling samples across the normalized
        parameter domain [0,1]^d, then maps each sample onto the nearest
        discrete parameter grid defined in the search space.

        Args
            n_samples (int, optional): Number of samples necessary. Defaults to 5.

        Returns:
            pd.DataFrame: DataFrame of LHS samples mapped to the discrete search space, with columns corresponding to optimization parameters.
        """

        dims = len(self._param_values.keys())
        # LHS sampler
        sampler = qmc.LatinHypercube(d=dims)
        lhs = sampler.random(n=n_samples)

        # Map each column to discrete grid
        samples = []
        for row in lhs:
            point = {}
            for i, (p, vals) in enumerate(self._param_values.items()):
                # scale row[i] ∈ [0,1] into index of vals
                idx = int(np.floor(row[i] * len(vals)))
                if idx == len(vals):  # edge case: row[i] == 1.0
                    idx -= 1
                point[p] = vals[idx]
            samples.append(point)

        return pd.DataFrame(samples)



    # ==== HELPER FUNCTIONS TO EXTRACT DATA FOR UI PLOTS / CARDS ====

    def get_convergence_1D(self) -> Dict[str, List[float]]:
        """
        Returns raw target per iteration and best-so-far series.
        Adapted for both maximization and minimization objectives.
        """
        df = self.experimental_opt_df
        if df.empty or self.target_names[0] not in df.columns:
            return {"iter": [], "y": [], "best_so_far": []}

        y = df[self.target_names[0]].astype(float).to_numpy()

        objective_opt = self.target_objectives[self.target_names[0]]
        if objective_opt.lower() == "minimize":
            best = np.minimum.accumulate(y)
        else:
            best = np.maximum.accumulate(y)

        it = np.arange(1, len(y) + 1)
        return {
            "iter": it.tolist(),
            "y": y.round(4).tolist(),
            "best_so_far": best.round(4).tolist(),
        }

    def get_best_observed_1D(self) -> Optional[Dict[str, float]]:
        """
        Returns the best observed target and the corresponding parameter setting,
        depending on the optimization objective (maximize/minimize).
        """
        df = self.experimental_opt_df
        if df.empty:
            return None

        objective_opt = self.target_objectives[self.target_names[0]]
        if objective_opt.lower() == "minimize":
            i = df[self.target_names[0]].astype(float).idxmin()
        else:
            i = df[self.target_names[0]].astype(float).idxmax()

        row = df.loc[i]
        params = {p: row[p] for p in self.opt_params if p in row}

        return {"target": float(row[self.target_names[0]]), "params": params}

    def get_pareto_front(self) -> dict:
        df = self.experimental_opt_df
        if df.empty or any(t not in df.columns for t in self.target_names):
            return {t: [] for t in self.target_names}

        targets = df[self.target_names].copy()

        # Normalize: convert everything to minimization
        # Multiply maximize targets by -1 so we can always use "lower is better"
        signs = []
        for t in self.target_names:
            if self.target_objectives[t].lower() == "maximize":
                signs.append(-1)
            else:
                signs.append(1)

        normed = targets.copy()
        for t, s in zip(self.target_names, signs):
            normed[t] = normed[t] * s

        ifront = []
        indices = targets.index.values

        for i in indices:
            is_dominant = True
            for j in indices:
                if i == j:
                    continue
                # j dominates i if j is better-or-equal in all objectives
                # and strictly better in at least one
                better_or_equal = all(
                    normed[t][j] <= normed[t][i] for t in self.target_names
                )
                strictly_better = any(
                    normed[t][j] < normed[t][i] for t in self.target_names
                )
                if better_or_equal and strictly_better:
                    is_dominant = False
                    break  # No need to check further — i is already dominated

            if is_dominant:
                ifront.append(i)

        it = np.arange(1, len(targets) + 1)
        return {
            "iter": it.tolist(),
            "target_values": targets,
            "target_1": targets[self.target_names[0]][ifront].round(4).tolist(),
            "target_2": targets[self.target_names[1]][ifront].round(4).tolist(),
        }
    
        
    # ───────────────────── DATA FOR UI: ACQUISITION (1D/2D) ─────────────────────
    def _default_fix_setting(self) -> Dict[str, float]:
        """
        Pick a single fixed setting for all params (used when slicing acquisition/posterior):
        - If we have data: use best observed params
        - Else: use middle value of each discrete grid
        """
        best = self.get_best_observed_1D()
        if best:
            return best["params"]
        fixed = {}
        for p, vals in self._param_values.items():     
            if p in self._categorical_params:
                fixed[p] = vals[0]        # pick first category
            else:
                fixed[p] = float(vals[len(vals) // 2])
        return fixed


    def _pool_from_slice_1d(self, param: str, fixed_at: Optional[Dict[str, float]] = None) -> pd.DataFrame:

        if param in self._categorical_params:
            # no numeric slice possible → return empty df
            return pd.DataFrame()
                
        fixed = fixed_at or self._default_fix_setting()
       
        xs = self._param_values[param]
        rows = []
        for v in xs:
            r = {**fixed, param: float(v)}
            rows.append(r)
        return pd.DataFrame(rows)


    def get_acquisition_1d(self, param: str, fixed_at: Optional[Dict[str, float]] = None) -> Dict[str, List[float]]:
        """
        Evaluate the current acquisition function along a 1D slice (other params fixed).
        Returns {x: list, acq: list}. Uses BayBE's convenience API.
        """
        pool = self._pool_from_slice_1d(param, fixed_at)
        if pool.empty:
            return {"x": [], "acq": []}
        if param in self._categorical_params:
            return {"x": [], "acq": []}   # cannot do 1D slice

        # Campaign.acquisition_values was added in v0.13.0
        acq_vals = self.campaign.acquisition_values(pool)
        return {"x": pool[param].astype(float).tolist(), "acq": np.asarray(acq_vals, dtype=float).round(6).tolist()}


    # ───────────────────── DATA FOR UI: POSTERIOR (for curves / CI) ─────────────────────
    def get_posterior_1d(self, param: str, fixed_at: Optional[Dict[str, float]] = None) -> Dict[str, List[float]]:
        """
        Posterior mean ± std along 1D slice. Good for 'acquisition curve overlay' or 'mean±std' plotting.
        """


        pool = self._pool_from_slice_1d(param, fixed_at)
        if pool.empty:
            return {"x": [], "mean": [], "std": []}
        if param in self._categorical_params:
            return {"x": [], "mean": [], "std": []}

        stats = self.campaign.posterior_stats(pool)
        
        # Acquire stats
        mean = np.asarray(stats[f"{self.target_names[0]}_mean"], dtype=float)
        std = np.asarray(stats[f"{self.target_names[0]}_std"], dtype=float)

        return {
            "x": pool[param].astype(float).tolist(),
            "mean": mean.round(6).tolist(),
            "std": std.round(6).tolist(),
        }

    # ───────────────────── DATA FOR UI: IMPORTANCE (1D) ─────────────────────
    def get_importance(self, method: str = "SHAP", target_name: str = "Target", index: int = 0) -> Dict[str, float]:
        """
        Lightweight importance proxy. Default: Spearman |rho| between each parameter and target.
        (If BayBE SHAP extras are installed and you want SHAP, we can extend this later.)
        """
        df = self.experimental_opt_df
        if df.empty:
            return {}
        
        if method.lower() == "spearman":

            y = df[target_name].astype(float)
            out: Dict[str, float] = {}

            for p in self.opt_params:
                if p not in df.columns:
                    continue
                x = df[p].astype(float)
                # rank based correlation (robust monotonic effect)
                rank_x = x.rank(method="average").to_numpy()
                rank_y = y.rank(method="average").to_numpy()
                rx = (rank_x - rank_x.mean()) / (rank_x.std() + 1e-12)
                ry = (rank_y - rank_y.mean()) / (rank_y.std() + 1e-12)
                rho = float(np.clip((rx * ry).mean(), -1.0, 1.0))
                out[p] = abs(rho)

                return out

        insight = SHAPInsight.from_campaign(self.campaign)

        # Explain the same rows/columns you use for importance
        X = df[[c for c in self.opt_params if c in df.columns]]
        
        exp = insight.explain_target(index)  # single target -> index 0

        # Aggregate to global importances: mean absolute shap per feature
        shap_vals = exp.values
        names = list(X.columns.tolist())

        # Global importance: mean absolute SHAP
        vals = np.nanmean(np.abs(shap_vals), axis=0)            # (n_features,)
        importance = dict(zip(names[:len(vals)], map(float, vals)))

        # Normalize to [0,1] for plotting
        if importance:
            mx = max(importance.values())
            if mx > 0:
                importance = {k: v / mx for k, v in importance.items()}

        out = dict(zip(names, map(float, vals)))

        return out


    # ───────────────────── DATA FOR UI: COVERAGE (2D PROJECTION) ─────────────────────
    def get_coverage_projection(self, next_re=None, target_name : str = None) -> Dict[str, object]:
        """
        2D PCA projection with:
            - categorical parameters target-encoded via mean yield
            - numeric parameters scaled to [0,1] using known bounds
        """

        df = self.experimental_opt_df

        searchspace_values_df = self.searchspace.discrete.exp_rep

        if df.empty and not next_re:
            return {"x": [], "y": [], "c": []}
        
        # Build a combined dataframe: real experiments + recommendation rows
        if next_re:
            rec_rows = []
            for rec in next_re:
                params = rec.get("params", {})
                row = {p: params.get(p, None) for p in self.opt_params}
                row[target_name] = None    # no target for recommendation
                rec_rows.append(row)
            df_all = pd.concat([df, pd.DataFrame(rec_rows)], ignore_index=True)
        else:
            df_all = df.copy()
        

        # Indices of real data vs. recommendations
        n_real = len(df)
        n_total = len(df_all)
        n_exp =  len(searchspace_values_df)

        X_list_exp = []
        X_list = []
        numeric_cols = []
        categorical_cols = []

        # 1. Encode parameters for PCA reduction
        for param_obj in self._parameters:
            name = param_obj.param_name
            if name not in df_all.columns:
                continue

            col = df_all[name]
            col_exp = searchspace_values_df[name]

            if name in self._categorical_params:
                # Target encoding: mean yield of category (using real-data only!)
                if n_real > 0:
                    enc_map = df.groupby(name)[target_name].transform("mean").to_dict()
                    encoded_all = col.map(enc_map)
                    encoded_exp = col_exp.map(enc_map)
                else:
                    encoded_all = pd.Series([0.0] * n_total)
                    encoded_exp = pd.Series([0.0] * n_exp)

                # Fill possible missing catgeories
                encoded_all = encoded_all.fillna(0.0)
                encoded_exp = encoded_exp.fillna(0.0)

                # normalize by max to avoid dominating PCA
                enc_max = encoded_all.max()
                if enc_max and enc_max > 0:
                    encoded_all = encoded_all / enc_max
                    encoded_exp = encoded_exp / enc_max
                else:
                    encoded_all = encoded_all * 0.0

                X_list_exp.append(encoded_exp.to_numpy().reshape(-1, 1))
                X_list.append(encoded_all.to_numpy().reshape(-1, 1))
            else:
                # numeric → raw values stored for now
                numeric_vals = col.astype(float).to_numpy().reshape(-1, 1)
                numeric_exp = col_exp.astype(float).to_numpy().reshape(-1, 1)
                # Add numeric values
                X_list_exp.append(numeric_exp)
                X_list.append(numeric_vals)
                numeric_cols.append(name)

        # Concatenate everything before scaling numeric
        X_enc = np.hstack(X_list)
        X_exp_enc = np.hstack(X_list_exp)

        # 2. Scaled numeric using true bounds
        if numeric_cols:

            # apply scaling to the correct numeric columns
            # find numeric column indices inside X_enc
            col_idx = []
            j = 0

            pmins = []
            pmaxs = []

            for param_obj in self._parameters:
                name = param_obj.param_name
                if name not in df.columns:
                    continue
                if name in self._categorical_params:
                    j += 1
                    continue
                # Bounds
                if param_obj.param_type == ParameterType.DISCRETE:
                    pmin, pmax, step = tuple(param_obj.values)
                else:
                    pmin, pmax = min(param_obj.values), max(param_obj.values)
                
                pmins.append(pmin)
                pmaxs.append(pmax)
                # Col index
                col_idx.append(j)
                j += 1

            scaler = MinMaxScaler()
            scaler.fit(np.vstack([pmins, pmaxs]))  # ensures [0,1] scaling over TRUE domain

            # apply scaled values
            X_scaled_enc = X_exp_enc.copy()
            X_scaled = X_enc.copy()
            X_scaled[:, col_idx] = scaler.transform(X_enc[:, col_idx])
            X_scaled_enc[:, col_idx] = scaler.transform(X_exp_enc[:, col_idx])
        else:
            X_scaled = X_enc.copy()
            X_scaled_enc = X_exp_enc.copy()

        # 3. PCA Projection
        X_real = X_scaled[:n_real]
        X_extra = X_scaled[n_real:]  # may be empty if no recommendations
                                
        pca = PCA(n_components=2, random_state=42)

        comp_real = pca.fit_transform(X_real)
        comp_extra = pca.transform(X_extra) if len(X_extra) > 0 else np.zeros((0, 2))
        comp_exp = pca.transform(X_scaled_enc)

        # Concatenate
        comp = np.vstack([comp_real, comp_extra])
        xmin, xmax = comp_real.min(axis=0), comp_real.max(axis=0)

        comp = (comp - xmin) / (xmax - xmin)
        comp = 2*comp - 1

        comp_exp = (comp_exp - xmin) / (xmax - xmin)
        comp_exp = 2*comp_exp - 1

        # ───────────────────── STEP 4 — Colors (target variable) ─────────────────────
        c_real = df[target_name].astype(float).to_numpy()
        c_extra = [None] * (n_total - n_real)
        c_out = list(c_real) + c_extra

        # Experimental representation with their transformed value in each dimension
        # --> later useful to map 2D projection back to parameter setting
        comp_exp_df = pd.DataFrame(comp_exp, columns=['PC1', 'PC2'])
        projected_exp = pd.concat([searchspace_values_df, comp_exp_df], axis=1)

        # ───────────────────── STEP 5 — Output ─────────────────────
        return {
            "x": comp[:, 0].round(6).tolist(),
            "y": comp[:, 1].round(6).tolist(),
            "c": c_out,
            "experimental": projected_exp,
        }

    # ───────────────────── DATA FOR UI: NEXT RECOMMENDATION CARD ─────────────────────
    def get_next_recommendation(self, batch_size: int = 1) -> List[Dict[str, object]]:
        """
        Returns a list of dicts, each with:
           { 'params': {...}, 'pred_mean': float, 'pred_std': float, 'ci95': (lo, hi) }
        Uses BayBE posterior on the *proposed* points for a sensible interval display.
        """
    
        # Otherwise use BayBE recommender
        rec = self.recommend_next_batch(batch_size=batch_size)

        if rec is None or len(rec) == 0:
            return []
        
        if self.experimental_opt_df.shape[0] > 4:
            stats = self.campaign.posterior_stats(rec)
        else:
            stats = None

        out: List[Dict[str, object]] = []
        for i in range(len(rec)):
            row = rec.iloc[i]
            params = {p: row[p] for p in self.opt_params if p in row}
            if stats is not None:
                m = []
                s = []
                ci  = []
                for j, target in enumerate(self.target_names):
                    m.append(float(stats.iloc[i][f"{target}_mean"]))
                    s.append(float(stats.iloc[i][f"{target}_std"]))
                    ci.append((m[j] - 1.96 * s[j], m[j] + 1.96 * s[j]))
                out.append({"params": params, "pred_mean": m, "pred_std": s, "ci95": ci, "target": self.target_names})
            else:
                out.append({"params": params})

        return out
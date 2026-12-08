import math
from typing import Dict, Optional, List, Set
import numpy as np

from baybe.surrogates.gaussian_process.kernel_factory import KernelFactory
from baybe.kernels import ScaleKernel, MaternKernel, RBFKernel
from baybe.priors.basic import GammaPrior
from baybe.objectives import SingleTargetObjective, ParetoObjective
from baybe.targets import NumericalTarget
from baybe.acquisition import qLogExpectedImprovement, qLogNoisyExpectedHypervolumeImprovement, qLogNParEGO, UpperConfidenceBound
from baybe.parameters import NumericalDiscreteParameter, CategoricalParameter, CategoricalEncoding, CustomDiscreteParameter, SubstanceParameter, TaskParameter

from BoReact.reactionOptimization.dataclasses import OptimizationParameter, ParameterType
from BoReact.reactionOptimization.molecular_encodings.implementations import get_encoding
from BoReact.utils import canonicalize

# Empirically fitted linear model: l_mean = SLOPE * sqrt(n_dim) + INTERCEPT
_LENGTHSCALE_SLOPE     = 0.4
_LENGTHSCALE_INTERCEPT = 4.0

def _build_matern(lp, lv):
    return MaternKernel(nu=2.5, lengthscale_prior=lp, lengthscale_initial_value=lv)

def _build_rbf(lp, lv):
    return RBFKernel(lengthscale_prior=lp, lengthscale_initial_value=lv)

_KERNEL_MAP = {
    "matern": _build_matern,
    "rbf":    _build_rbf,
}

_ACQ_FUNCTION_MAP = {
    "qLogNParEGO": qLogNParEGO,
    "qLogNEHVI": qLogNoisyExpectedHypervolumeImprovement,
    "qLogEI": qLogExpectedImprovement,
    "UCB": UpperConfidenceBound
}

class AdaptiveKernelFactory(KernelFactory):
    """
    Builds a ScaleKernel wrapping a base kernel (Matern or RBF) whose
    lengthscale prior is calibrated to the search-space dimensionality.

    The prior mean follows a linear fit over sqrt(n_dim), derived empirically
    so each parameter group has roughly equal influence without full ARD.
    """

    def __init__(self, kernel_name_user='matern'):
        self.n_dim = None
        self.kernel_name_user = kernel_name_user
    
    def __call__(self, searchspace, train_x, train_y):

        if self.n_dim is None:
            self.n_dim = len(searchspace.comp_rep_columns)
        
        x = math.sqrt(self.n_dim)
        l_mean = _LENGTHSCALE_SLOPE * x + _LENGTHSCALE_INTERCEPT 
        lengthscale_prior = GammaPrior(2.0*l_mean, 2.0)
        lengthscale_initial_value = l_mean
        outputscale_prior = GammaPrior(1.0*l_mean, 1.0) # can use a smaller rate for larger variance.
        outputscale_initial_value = l_mean

        base_kernel = _KERNEL_MAP[self.kernel_name_user](lengthscale_prior, lengthscale_initial_value)

        return ScaleKernel(
            base_kernel,
            outputscale_prior=outputscale_prior,
            outputscale_initial_value=outputscale_initial_value,
        )

class ObjectiveFactory:

    """
    Returns the BayBE objective and acquisition function matching the
    user-specified optimization directions.

    Parameters
    ----------
    target_objectives:
        Maps target name → "minimize" | "maximize".
    """

    def __init__(
            self, 
            target_objectives: Optional[Dict[str, str]] = None
            ) -> None:
        self.target_objectives: Dict[str, str] = target_objectives or {}
        self._is_multi: bool = len(self.target_objectives) > 1

        self.target_names = list(target_objectives.keys())

    def return_objective(self):
        return self._multi_objective() if self._is_multi else self._single_objective()
    
    def return_acquisition_function(self, acq_function):
        acq_cls = _ACQ_FUNCTION_MAP[acq_function.name]
        return acq_cls(**acq_function.param)
        

    def _single_objective(self) -> SingleTargetObjective:
        name, direction = next(iter(self.target_objectives.items()))
        return SingleTargetObjective(
            target=NumericalTarget(name=name, minimize=self._to_minimize(direction))
        )

    def _multi_objective(self) -> ParetoObjective:
        targets = [
            NumericalTarget(name=name, minimize=self._to_minimize(direction))
            for name, direction in self.target_objectives.items()
        ]
        return ParetoObjective(targets=targets)
    
    @staticmethod
    def _to_minimize(direction: str) -> bool:
        return direction.lower() == "minimize"
    
class ParameterFactory:
    """
    Builds and categorises BayBE parameter objects from raw OptParam descriptors.

    Attributes
    ----------
    opt_params : List[str]
        Ordered list of active parameter names.
    opt_params_with_target : List[str]
        ``opt_params`` extended with the target column names.
    """

    def __init__(self, parameters: List, transfer_learning) -> None:
        self._parameters: List       = parameters

        self._param_vars:   List                  = []
        self._param_values: Dict[str, np.ndarray] = {}
        self._opt_params:    List[str]              = []

        for opt_param in self._parameters:
            param_obj, vals = self._build_parameter(opt_param)
            if param_obj is None:
                continue

            self._param_vars.append(param_obj)
            self._param_values[opt_param.param_name] = vals
            self._opt_params.append(opt_param.param_name)

        self._categorical_params: Set[str] = self._collect_categorical()
        self._molecular_params: Set[str] = self._collect_molecular()
        self._numeric_params:     Set[str] = set(self._opt_params) - self._categorical_params - self._molecular_params

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    @property
    def param_vars(self) -> List:
        """BayBE parameter objects in insertion order."""
        return self._param_vars

    @property
    def param_values(self) -> Dict[str, np.ndarray]:
        """Mapping from parameter name → discrete value grid."""
        return self._param_values

    @property
    def categorical_params(self) -> Set[str]:
        """Names of parameters encoded as CategoricalParameter."""
        return self._categorical_params
    
    @property
    def molecular_params(self) -> Set[str]:
        """Names of parameters encoded as SubstanceParameter."""
        return self._molecular_params

    @property
    def numeric_params(self) -> Set[str]:
        """Names of parameters treated as numerical discrete grids."""
        return self._numeric_params

    @property
    def task_params(self) -> Set[str]:
        """Names of parameters treated as TaskParameters."""
        return self._task_params
    
    @property
    def opt_params(self) -> List[str]:
        """Ordered list of active parameter names."""
        return self._opt_params   

    # ------------------------------------------------------------------
    # Private builders
    # ------------------------------------------------------------------

    def _build_parameter(self, opt_param) -> tuple:
        """
        Dispatch to the correct builder based on ``opt_param.param_type``.

        Returns
        -------
        (param_obj, vals) or (None, None) if the parameter should be skipped.
        """
        if not opt_param.values:
            return None, None

        builders = {
            ParameterType.MOLECULAR:   self._build_molecular,
            ParameterType.CATEGORICAL: self._build_categorical,
            ParameterType.DISCRETE:    self._build_discrete,
            ParameterType.TASK:        self._build_task,
        }

        builder = builders.get(opt_param.param_type)
        if builder is None:
            raise ValueError(
                f"Unsupported parameter type '{opt_param.param_type}' "
                f"for parameter '{opt_param.param_name}'."
            )

        return builder(opt_param)

    def _build_molecular(self, opt_param) -> tuple:
        vals = np.array(opt_param.values, dtype=object)
        vals = canonicalize(vals)
        
        # Get the appropriate encoding (simple, no if-else)
        encoding = get_encoding(
            opt_param.encoder,
            **(opt_param.encoder_kwargs or {})
        )
    
        # Build parameter using the encoding
        param_obj = encoding.build_parameter(opt_param.param_name, vals, active_values=opt_param.active)
        return param_obj, vals

    def _build_categorical(self, opt_param) -> tuple:
        vals_raw = opt_param.values
        try:
            vals_num = [float(v) for v in vals_raw]
            numeric = True
        except (ValueError, TypeError):
            numeric = False

        if numeric:
            vals = np.array(vals_num, dtype=float)
            param_obj = NumericalDiscreteParameter(
                opt_param.param_name,
                values=list(vals),
            )
        else:
            vals = np.array(vals_raw, dtype=object)
            param_obj = CategoricalParameter(
                opt_param.param_name,
                values=list(vals),
                encoding=CategoricalEncoding.OHE,
                active_values=opt_param.active,
            )

        return param_obj, vals

    def _build_discrete(self, opt_param) -> tuple:
        pmin, pmax, step = tuple(opt_param.values)
        vals = np.arange(pmin, pmax + 1e-12, step)
        vals = np.unique(np.round(vals.astype(float), 12))
        param_obj = NumericalDiscreteParameter(
            opt_param.param_name,
            values=list(vals),
            tolerance=float(step) / 10.0,
        )
        return param_obj, vals

    def _build_task(self, opt_param) -> tuple:
        vals_raw = opt_param.values
        vals = np.array(vals_raw, dtype=object)
        param_obj = TaskParameter(
            name=opt_param.param_name,
            values=["source", "target"],
            active_values=["target"],
        )

        return param_obj, vals

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _collect_categorical(self) -> Set[str]:
        return {
            opt_param.param_name
            for opt_param, var in zip(self._parameters, self._param_vars)
            if isinstance(var, CategoricalParameter)
        }
    
    def _collect_molecular(self) -> Set[str]:
        return {
            opt_param.param_name
            for opt_param, var in zip(self._parameters, self._param_vars)
            if isinstance(var, (SubstanceParameter, CustomDiscreteParameter))
        }



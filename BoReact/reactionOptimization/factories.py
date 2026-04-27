import math
from typing import Dict, Optional

from baybe.surrogates.gaussian_process.kernel_factory import KernelFactory
from baybe.kernels import ScaleKernel, MaternKernel, RBFKernel
from baybe.priors.basic import GammaPrior
from baybe.objectives import SingleTargetObjective, ParetoObjective
from baybe.targets import NumericalTarget
from baybe.acquisition import qLogExpectedImprovement, qLogNParEGO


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

class AdaptiveKernelFactory(KernelFactory):
    """
    Builds a ScaleKernel wrapping a base kernel (Matern or RBF) whose
    lengthscale prior is calibrated to the search-space dimensionality.

    The prior mean follows a linear fit over sqrt(n_dim), derived empirically
    so each parameter group has roughly equal influence without full ARD.
    """

    def __init__(self, n_dim=None, kernel_name_user='matern'):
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
    
    def return_acquisition_function(self):
        return qLogNParEGO() if self._is_multi else qLogExpectedImprovement()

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
    
    


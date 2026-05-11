from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum

class ParameterType(Enum):
    DISCRETE = 0
    CATEGORICAL = 1
    MOLECULAR = 2

@dataclass
class OptimizationParameter:
    param_name: str
    param_type: ParameterType
    # Optional list of values
    values: Optional[List] = field(default=None)

    # Optional active values (only used for categorical params)
    active: Optional[List] = field(default=None)


class recommenderBO(Enum):
    RANDOM = 0
    BAYESIAN = 1
    LHS = 2

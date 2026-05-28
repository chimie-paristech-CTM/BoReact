from dataclasses import dataclass, field
from typing import List, Optional, Dict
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

    encoder: str = field(default="T5")
    encoder_kwargs: Optional[Dict] = field(default=None)


class recommenderBO(Enum):
    RANDOM = 0
    BAYESIAN = 1
    LHS = 2

class EncoderType(Enum):
    MORDRED = 0
    T5 = 1
    CHEMBERTA = 2
    CHAMELEON = 3

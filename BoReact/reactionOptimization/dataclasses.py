from dataclasses import dataclass, field
from typing import List, Optional, Dict
from enum import Enum

class ParameterType(Enum):
    DISCRETE = 0
    CATEGORICAL = 1
    MOLECULAR = 2
    FEATURE = 3
    TASK = 4

@dataclass
class OptimizationParameter:
    param_name: str
    param_type: ParameterType
    # Optional list of values
    values: Optional[List] = field(default=None)

    # Optional active values (only used for categorical and molecular params)
    active: Optional[List] = field(default=None)

    # Optional canonical dict (only used for molecular params)
    canon_dict: Optional[dict] = field(default=None)

    encoder: str = field(default=None)
    encoder_kwargs: Optional[Dict] = field(default=None)

    task_parameter: bool = False


class recommenderBO(Enum):
    RANDOM = 0
    BAYESIAN = 1
    LHS = 2

class EncoderType(Enum):
    MORDRED = 0
    T5_BASE_CHEM = 1
    CHEMBERTA = 2
    CHAMELEON = 3

class TransferLearning(Enum):
    NONE = 0
    NAIVE = 1
    TWO_PHASE = 2
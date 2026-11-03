from abc import ABC, abstractmethod
from typing import List
from baybe.parameters import SubstanceParameter, CustomDiscreteParameter

class MolecularEncoding(ABC):
    """Abstract base class for molecular encodings."""
    
    @abstractmethod
    def build_parameter(self, param_name: str, values: List, active_values: List) -> SubstanceParameter | CustomDiscreteParameter:
        """Build a BayBE Parameter for this encoding type."""
        pass
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Return the encoding identifier (used for registry lookup)."""
        pass
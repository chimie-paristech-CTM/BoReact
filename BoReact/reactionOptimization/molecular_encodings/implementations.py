from BoReact.reactionOptimization.molecular_encodings.base import MolecularEncoding
from BoReact.reactionOptimization.molecular_encodings.utils import custom_PCA_fingerprinter, custom_fingerprinter
from BoReact.reactionOptimization.molecular_encodings.pretrained_repr import PretrainedWrapper, ChemBERTa_Fingerprint, CheMeleonFingerprint, LLM_Fingerprint

from baybe.parameters import SubstanceParameter, CustomDiscreteParameter

from typing import Dict, List

class MordredEncoding(MolecularEncoding):
    def __init__(self, decorrelate: float = 0.7):
        self.decorrelate = decorrelate
    
    def build_parameter(self, param_name: str, values: List, active_values: List) -> SubstanceParameter:
        data = {val: val for val in values}
        return SubstanceParameter(
            param_name,
            data=data,
            encoding="MORDRED",
            decorrelate=self.decorrelate,
            active_values=active_values
        )
    
    @property
    def name(self) -> str:
        return "MORDRED"

class T5Encoding(MolecularEncoding):
    def __init__(self, target_variance: float = 0.98, norm: str = "global"):
        self.target_variance = target_variance
        self.norm = norm
    
    def build_parameter(self, param_name: str, values: List, active_values: List, decorrelate_threshold: float = 0.7) -> CustomDiscreteParameter:
        data = {val: val for val in values}
        fingerprinter = PretrainedWrapper(LLM_Fingerprint, model_name='GT4SD/multitask-text-and-chemistry-t5-base-augm', pooling_method='average', normalize_embeddings=False)
        return CustomDiscreteParameter(
            name=param_name,
            data=custom_fingerprinter(data, fingerprinter, norm=self.norm),
            decorrelate=decorrelate_threshold,
            active_values=active_values
        )
    
    @property
    def name(self) -> str:
        return "T5CHEM"

class ChemBertaEncoding(MolecularEncoding):
    def __init__(self, target_variance: float = 0.98, norm: str = "global"):
        self.target_variance = target_variance
        self.norm = norm
    
    def build_parameter(self, param_name: str, values: List, active_values: List, decorrelate_threshold: float = 0.7) -> CustomDiscreteParameter:
        data = {val: val for val in values}
        fingerprinter = PretrainedWrapper(ChemBERTa_Fingerprint, variant='deepchem-100M-MLM')
        return CustomDiscreteParameter(
            name=param_name,
            data=custom_fingerprinter(data, fingerprinter, norm=self.norm),
            decorrelate=decorrelate_threshold,
            active_values=active_values
        )
    
    @property
    def name(self) -> str:
        return "ChemBerta"

class ChemeleonEncoding(MolecularEncoding):
    def __init__(self, target_variance: float = 0.98, norm: str = "global"):
        self.target_variance = target_variance
        self.norm = norm
    
    def build_parameter(self, param_name: str, values: List, active_values: List, decorrelate_threshold: float = 0.7) -> CustomDiscreteParameter:
        data = {val: val for val in values}
        fingerprinter = PretrainedWrapper(CheMeleonFingerprint)
        return CustomDiscreteParameter(
            name=param_name,
            data=custom_fingerprinter(data, fingerprinter, norm=self.norm),
            decorrelate=decorrelate_threshold,
            active_values=active_values
        )
    
    @property
    def name(self) -> str:
        return "ChemBerta"

# Registry: maps encoding names to their classes
_REGISTRY: Dict[str, type] = {
    "MORDRED": MordredEncoding,
    "T5CHEM": T5Encoding,
    "CHEMBERTA": ChemBertaEncoding,
    "CHEMELEON": ChemeleonEncoding,
}

def get_encoding(name: str, **kwargs) -> MolecularEncoding:
    """Factory function to get encoding by name."""
    cls = _REGISTRY.get(name.upper())
    if cls is None:
        raise ValueError(f"Unknown encoding: {name}. Available: {list(_REGISTRY.keys())}")
    return cls(**kwargs)

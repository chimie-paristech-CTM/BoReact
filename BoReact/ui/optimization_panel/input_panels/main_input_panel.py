from __future__ import annotations

from BoReact.ui.qt import Signal
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QFrame,
)

from typing import Optional, Dict, List

from BoReact.ui.optimization_panel.input_panels.excel_input_panel import ExcelInputPanel
from BoReact.ui.optimization_panel.input_panels.param_panel import BayesianParamPanel
from BoReact.ui.optimization_panel.input_panels.target_panel import TargetParamPanel
from BoReact.ui.optimization_panel.input_panels.advanced_panel import AdvancedPanel
from BoReact.utils import file_key
from BoReact.ui.optimization_panel.input_panels import utils


class MainInputPanel(QWidget):
    """
    Composite left-side input panel for Bayesian Optimization.

    Sections:
      1) ExcelInputPanel (load + preview + select columns)
      2) Parameters & Bounds (placeholder for future BayesianParamPanel)
      3) Objective & Strategy (placeholder)
      4) Target settings (Objective per each target)

    Signals:
      - excelConfigured(dict): relays ExcelInputPanel.selectionConfirmed payload.
    """
    excelConfigured = Signal(dict)
    spaceEdited = Signal(dict)
    inputsReadyChanged = Signal(bool)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._excel: Optional[ExcelInputPanel] = None
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # 1) Excel input
        self._excel = ExcelInputPanel(self)
        self._excel.selectionConfirmed.connect(self._on_excel_configured)
        root.addWidget(self._excel)

        # Fine separator
        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.HLine)
        sep1.setFrameShadow(QFrame.Shadow.Sunken)
        root.addWidget(sep1)

        # 2) Parameters & Bounds (dynamic)
        self._params = BayesianParamPanel(self)
        self._params.spaceEdited.connect(self.spaceEdited.emit)
        self._params.validityChanged.connect(self._emit_inputs_ready)
        root.addWidget(self._params)

        # 3) Advanced settings
        self._advanced = AdvancedPanel(self)
        root.addWidget(self._advanced)

        # 4) Target setting (dynamic)
        self._targets = TargetParamPanel(self)
        self._targets.spaceEdited.connect(self.spaceEdited.emit)
        self._targets.validityChanged.connect(self._emit_inputs_ready)
        root.addWidget(self._targets)

        root.addStretch(1)

    def _on_excel_configured(self, payload: Dict):
        """Called when the user confirms parameter/target mapping in the preview."""
        self.excelConfigured.emit(payload)

        # Build rows from selected parameter names; suggest bounds from the DF
        param_names: List[str] = payload.get("param_columns", []) or []
        target_names: List[str] = payload.get("target_columns", []) or []
        param_types: Dict[str, str] = payload.get("param_types_config") or {
            name: "discrete" for name in param_names
        }
        df = self._excel.selected_config().get("dataframe") if self._excel else None

        settings = utils.load_cache().get(file_key(payload.get("file_path", "")), None)

        print('LOADED SETTINGS', settings)
        if settings:
            cached_targets = list(settings.get("targets_objectives", {}).keys())
            print(f'Params={param_names}, loaded={settings.get("param_columns", [])}')
            print(f'param_types={param_types}, loaded={settings.get("parameter_types", {})}')
            print(f'targets={target_names}, loaded={cached_targets}')

        if settings and settings.get("param_columns", []) == param_names and settings.get("parameter_types", {}) == param_types and cached_targets == target_names:
            print('LOAD SETTINGS')
            # apply cached param space if available
            self._params.load_settings(settings)
            self._advanced.load_settings(settings)
            self._targets.load_settings(settings)   
        else:
            # pass param_types for fresh configuration
            self._params.set_parameters(param_names, df=df, param_types=param_types)
            self._targets.set_targets(target_names)
            self._advanced.set_options(param_types, target_names)

        self._emit_inputs_ready()

    def _emit_inputs_ready(self, *_):
        ready = self.has_valid_excel_selection() and self._params.has_valid_space()
        self.inputsReadyChanged.emit(ready)
   
    # ── convenience getters ────────────────────────────────
    def has_valid_excel_selection(self) -> bool:
        return self._excel.has_valid_selection() if self._excel else False

    def selected_excel_config(self) -> Dict[str, object]:
        return self._excel.selected_config() if self._excel else {}

    def selected_param_space(self) -> Dict[str, Dict[str, float]]:
        return self._params.get_space() if self._params else {}
    
    def selected_advanced(self) -> Dict[str, object]:
        return self._advanced.get_settings() if self._advanced else {}
    
    def selected_targets_objectives(self) -> Dict[str, object]:
        return self._targets.get_objectives() if self._targets else {}

    def save_current_settings(self, filepath: str):
        print(f"SAVE SETTINGS F={filepath}, DICT={self.selected_param_space()}")
        
        advanced_settings = self.selected_advanced()
        
        # Safely get acq_func dict to avoid AttributeError if it's somehow None
        acq_func_obj = advanced_settings.get("acq_func")
        acq_func_dict = acq_func_obj.__dict__ if acq_func_obj else {}

        transfer_learning_obj = advanced_settings.get("transfer_learning")
        transfer_learning_dict = transfer_learning_obj.__dict__ if transfer_learning_obj else {}

        cfg = {
            "param_columns": self.selected_excel_config().get("param_columns"),
            "parameter_types": self.selected_excel_config().get("param_types_config"),
            "param_space": self.selected_param_space(),
            "batch_size": advanced_settings.get("batch_size"),
            "recommender": advanced_settings.get("recommender"),
            "targets_objectives": self.selected_targets_objectives(),
            "encoder_types": advanced_settings.get("enc_types"),
            "acq_func": acq_func_dict,
            "transfer_learning": transfer_learning_dict,
        }        
        
        print("Saving settings file to cache:", filepath)
        print("key:", file_key(filepath))
        print("cache file:", utils.get_cache_path())
        utils.update_cache(filepath, cfg)
from __future__ import annotations

from BoReact.ui.qt  import Signal
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QFrame,
)


from typing import Optional, Dict, List

from BoReact.ui.optimization_panel.input_panels.excel_input_panel import ExcelInputPanel  # uses your existing widget  :contentReference[oaicite:0]{index=0}
from BoReact.ui.optimization_panel.input_panels.param_panel import BayesianParamPanel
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

        root.addStretch(1)

    def _on_excel_configured(self, payload: Dict):
        """Called when the user confirms parameter/target mapping in the preview."""
        self.excelConfigured.emit(payload)

        # Build rows from selected parameter names; suggest bounds from the DF
        param_names: List[str] = payload.get("param_columns", []) or []
        param_types: Dict[str, str] = payload.get("param_types_config") or {
            name: "discrete" for name in param_names
        }
        df = self._excel.selected_config().get("dataframe") if self._excel else None

        settings = utils.load_cache().get(file_key(payload.get("file_path", "")), None)


        print('LOADED SETTINGS', settings)
        if settings:
            print(f'Params={param_names}, loaded={settings.get("param_columns", [])}')
            print(f'param_types={param_types}, loaded={settings.get("parameter_types", {})}')


        if settings and settings.get("param_columns", []) == param_names and settings.get("parameter_types", {}) == param_types:
            print('LOAD SETTINGS')
            # apply cached param space if available
            self._params.load_settings(settings)
            self._advanced.load_settings(settings)
        else:
            # pass param_types for fresh configuration
            self._params.set_parameters(param_names, df=df, param_types=param_types)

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

    def save_current_settings(self, filepath: str):
        print(f"SAVE SETTINGS F={filepath}, DICT={self.selected_param_space()}")
        cfg = {
            "param_columns": self.selected_excel_config().get("param_columns"),
            "parameter_types": self.selected_excel_config().get("param_types_config"),
            "target_column": self.selected_excel_config().get("target_column"),
            "param_space": self.selected_param_space(),
            "batch_size": self.selected_advanced().get("batch_size"),
            "objective": self.selected_advanced().get("objective"),
            "recommender": self.selected_advanced().get("recommender"),
        }
        print("Saving settings file to cache:", filepath)
        print("key:", file_key(filepath))
        print("cache file:", utils.get_cache_path())
        utils.update_cache(filepath, cfg) 
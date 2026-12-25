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

        self._restoring = False
        self.spaceEdited.connect(self._save_edits)
        self._advanced.settingsChanged.connect(self._save_edits)
        self._advanced.selectionConfirmed.connect(self._save_edits)

    def _on_excel_configured(self, payload: Dict):
        self._restoring = True
        try:
            types = payload["param_types_config"]
            targets = payload["target_columns"]
            if "settings" in payload:
                settings = payload["settings"]
                self._advanced.load_settings(settings)
            else:
                # Remapping the open file should preserve edits made in this window.
                settings = {"param_space": self.selected_param_space(),
                            "removed_values": self._params.removed_values,
                            "targets_objectives": self.selected_targets_objectives()}
            self._advanced.set_options(types, targets)
            self._params.set_parameters(payload["param_columns"],
                                        self.selected_excel_config()["dataframe"], types,
                                        settings.get("param_space", {}),
                                        settings.get("removed_values", {}))
            objectives = settings.get("targets_objectives", {})
            self._targets.set_targets(targets, objectives)
        finally:
            self._restoring = False

        self.excelConfigured.emit(payload)
        self._emit_inputs_ready()
        if "settings" not in payload:
            self._save_edits()

    def _save_edits(self, *_):
        if not self._restoring and self.has_valid_excel_selection():
            self.save_current_settings(self.selected_excel_config()["file_path"])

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
        excel = self.selected_excel_config()
        advanced_settings = self.selected_advanced()
        cfg = {
            "param_columns": excel["param_columns"],
            "target_columns": excel["target_columns"],
            "parameter_types": excel["param_types_config"],
            "param_space": self.selected_param_space(),
            "batch_size": advanced_settings.get("batch_size"),
            "recommender": advanced_settings.get("recommender"),
            "targets_objectives": self.selected_targets_objectives(),
            "encoder_types": advanced_settings.get("enc_types"),
            "acq_func": vars(advanced_settings["acq_func"]),
            "transfer_learning": vars(advanced_settings["transfer_learning"]),
        }
        if self._params.removed_values:
            cfg["removed_values"] = self._params.removed_values
        utils.update_cache(filepath, cfg)

from __future__ import annotations

from typing import Dict, List, Optional, Tuple
import math

import pandas as pd
from BoReact.ui.qt import Qt, Signal
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QGroupBox, QLabel, QGridLayout, QComboBox,
    QSizePolicy, QHBoxLayout, QLineEdit, QToolButton, QPushButton, QCheckBox, QListView
)

# Palette (primary: deep violet/blue, secondary: teal) + subtle variants
PRIMARY = "#342CA0"          # main violet/blue
PRIMARY_DARK = "#2A2386"     # slightly deeper shade
PRIMARY_LIGHT = "#4B43D3"    # optional lighter accent
PRIMARY_BEST = "#FF97D7"     # pink highlight for top bar
PRIMARY_LIGHT = "#FFE2F4"    # pink highlight for top bar
PRIMARY_DARK_BEST = "#E36AB7"
SECONDARY = "#00F9CC"        # teal
SECONDARY_LIGHT = "#EDFFFA"
SECONDARY_DARK = "#00CAA1"
GRID_COLOR = "#CBD5E1"       # soft slate-300
SPINE_COLOR = "#E5E7EB"      # slate-200
DARK_GRAY = "#666666"        # for secondary text
GRAY = "#E3E3E3"             # for disabled text


class TargetParamPanel(QWidget):
    """
    Dynamic 'Target settings' editor.

    Call set_parameters(param_names, df) to (re)build rows.

    Discrete parameters: grid with [Parameter] [Min] [Max] [Step]
    Categorical parameters: collapsible sections with value rows.

    Public:
      - has_valid_space() -> bool
      - get_space() -> Dict[str, Dict]
      - validityChanged(bool)
      - spaceEdited(dict)
    """

    validityChanged = Signal(bool)
    spaceEdited = Signal(dict)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._rows: Dict[str, QComboBox] = {}
        self._user_values: Dict[str, str] = {}
       
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        self.box = QGroupBox("Target settings")
        self.box.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.box.setMaximumWidth(340)

        v = QVBoxLayout(self.box)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(6)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(4)
        self.grid.setVerticalSpacing(3)

        hdr_css = "font-size:10px; color:#444; font-weight:600;"  # modest, modern

        hdr_param = QLabel("Target");    hdr_param.setStyleSheet(hdr_css)
        hdr_obj   = QLabel("Objective"); hdr_obj.setStyleSheet(hdr_css)

        hdr_obj.setAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
        
        self.grid.addWidget(hdr_param, 0, 0)
        self.grid.addWidget(hdr_obj,   0, 1)

        v.addLayout(self.grid)

        root.addWidget(self.box)
        root.addStretch(1)

    # ── dynamic build ──────────────────────────────────────
    def clear(self):
        # clear numeric grid (rows 1+)
        for r in range(1, self.grid.rowCount()):
            for c in range(self.grid.columnCount()):
                item = self.grid.itemAtPosition(r, c)
                if item:
                    w = item.widget()
                    if w:
                        w.setParent(None)
        self._rows.clear()

    def set_targets(
        self,
        targets: List[str],
    ):
        
        self.clear()

        for i, p in enumerate(targets, start=1):
            name_lbl = QLabel(p)
            name_lbl.setToolTip(p)
            name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            name_lbl.setStyleSheet("font-size:11px; color:#333;")

            self.grid.addWidget(name_lbl, i, 0)

            cb = self._make_box()
            self.grid.addWidget(cb, i, 1)

            self._rows[p] = (cb)

       
    # ── helpers ────────────────────────────────────────────
    def _make_box(self) -> QComboBox:
        cb = QComboBox()
        view = QListView()
        view.setMouseTracking(True)     # enable hover tracking
        cb.setView(view)
        cb.addItems(["Maximize", "Minimize"])
        cb.currentIndexChanged.connect(self._emit_settings)

        cb.setStyleSheet(f"""
            QComboBox {{
                border: 1px solid {GRID_COLOR};
                border-radius: 4px;
                padding: 4px 6px;
                background: #FFFFFF;
                font-size: 12px;
            }}
            QComboBox::drop-down {{
                border: none;
                width: 18px;
                background: {SECONDARY};
            }}
            QComboBox::down-arrow {{
                image: url(down_arrow_icon.png);  /* optional custom arrow */
                width: 10px;
                height: 10px;
            }}
            QComboBox QAbstractItemView {{
                border: 1px solid {GRID_COLOR};
                background: #FFFFFF;
                selection-background-color: {SECONDARY};
            }}
        """)

        return cb

    def load_settings(self, settings: dict):
        """
        Restore panel state from saved settings.
        """
        self.clear()
        target_names = settings.get("target_columns", [])
        
        row_index = 1
        for name in target_names:
            
            name_lbl = QLabel(name)
            name_lbl.setToolTip(name)
            name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            name_lbl.setStyleSheet("font-size:11px; color:#333;")
            self.grid.addWidget(name_lbl, row_index, 0)

            cb = self._make_box()
            self.grid.addWidget(cb, row_index, 1)
            row_index += 1

            self._rows[name] = (cb)

    def _emit_settings(self):
        settings = {
            "targets": {
                p: {"objective": cb.currentText().lower()}
                for p, cb in self._rows.items()
            }
        }
        self.spaceEdited.emit(settings)
    
    def get_objectives(self):
        settings = {
                p: cb.currentText().lower()
                for p, cb in self._rows.items()
        }
        return settings

    def _emit_settings(self):
        settings = {
            "targets": {
                p: {"objective": cb.currentText().lower()}
                for p, cb in self._rows.items()
            }
        }
        self.spaceEdited.emit(settings)
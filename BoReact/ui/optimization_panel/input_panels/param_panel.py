from __future__ import annotations

from typing import Dict, List, Optional, Tuple
import math

import pandas as pd
from rdkit import Chem
from BoReact.ui.qt import Qt, Signal
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QGroupBox, QLabel, QGridLayout, QDoubleSpinBox,
    QSizePolicy, QHBoxLayout, QLineEdit, QToolButton, QPushButton, QCheckBox,
    QMessageBox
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


class BayesianParamPanel(QWidget):
    """
    Dynamic 'Parameters & Bounds' editor.

    Call set_parameters(param_names, df) to (re)build rows.

    Discrete parameters: grid with [Parameter] [Min] [Max] [Step]
    Categorical parameters: collapsible sections with value rows.
    Molecular parameters: collapsible sections with value rows.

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
        self._rows: Dict[str, Tuple[QDoubleSpinBox, QDoubleSpinBox, QDoubleSpinBox]] = {}
        self._user_values: Dict[str, Tuple[float, float, float]] = {}
        # For categorical params: name -> struct with content layout, add row, etc.
        self._cat_rows: Dict[str, Dict[str, object]] = {}
        self._mol_rows: Dict[str, Dict[str, object]] = {}
        self._param_types: Dict[str, str] = {}
        
        # Flag to prevent spamming the large space warning on every spinbox tick
        self._warned_large_space = False 
        
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        self.box = QGroupBox("Parameter search space")
        self.box.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.box.setMaximumWidth(340)

        v = QVBoxLayout(self.box)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(6)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(4)
        self.grid.setVerticalSpacing(3)

        hdr_css = "font-size:10px; color:#444; font-weight:600;"  # modest, modern

        hdr_param = QLabel("Parameter"); hdr_param.setStyleSheet(hdr_css)
        hdr_min   = QLabel("Min");       hdr_min.setStyleSheet(hdr_css)
        hdr_max   = QLabel("Max");       hdr_max.setStyleSheet(hdr_css)
        hdr_step  = QLabel("Step");      hdr_step.setStyleSheet(hdr_css)

        hdr_min.setAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
        hdr_max.setAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
        hdr_step.setAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)

        self.grid.addWidget(hdr_param, 0, 0)
        self.grid.addWidget(hdr_min,   0, 1)
        self.grid.addWidget(hdr_max,   0, 2)
        self.grid.addWidget(hdr_step,  0, 3)

        v.addLayout(self.grid)

        # --- Categorical parameters section (below numeric grid) ---
        self.cat_label = QLabel("Categorical parameters")
        self.cat_label.setStyleSheet("font-size:10px; color:#444; font-weight:600;")
        self.cat_label.setVisible(False)
        v.addWidget(self.cat_label)

        self.cat_layout = QVBoxLayout()
        self.cat_layout.setSpacing(3)
        v.addLayout(self.cat_layout)

        # --- Molecular parameters section (below categorical vars) ---
        self.mol_label = QLabel("Molecular parameters")
        self.mol_label.setStyleSheet("font-size:10px; color:#444; font-weight:600;")
        self.mol_label.setVisible(False)
        v.addWidget(self.mol_label)

        self.mol_layout = QVBoxLayout()
        self.mol_layout.setSpacing(3)
        v.addLayout(self.mol_layout)

        # --- Search space size label ---
        self.space_size_lbl = QLabel()
        self.space_size_lbl.setWordWrap(True)
        self.space_size_lbl.setStyleSheet("font-size:11px; color:#333; font-weight:bold; margin-top:8px;")
        v.addWidget(self.space_size_lbl)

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

        # clear categorical layout
        while self.cat_layout.count():
            item = self.cat_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
        self._cat_rows.clear()
        self.cat_label.setVisible(False)

        # clear molecular layout
        while self.mol_layout.count():
            item = self.mol_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
        self._mol_rows.clear()
        self.mol_label.setVisible(False)

    def set_parameters(
        self,
        params: List[str],
        df: Optional[pd.DataFrame] = None,
        param_types: Optional[Dict[str, str]] = None
    ):
        self._snapshot_user_values()
        self.clear()

        self._param_types = param_types or {p: "discrete" for p in params}

        numeric_params = [p for p in params if self._param_types.get(p, "discrete") == "discrete"]
        cat_params = [p for p in params if self._param_types.get(p, "discrete") == "categorical"]
        mol_params = [p for p in params if self._param_types.get(p, "discrete") == "molecular"]
        
        # --- discrete / numeric parameters ---
        for i, p in enumerate(numeric_params, start=1):
            name_lbl = QLabel(p)
            name_lbl.setToolTip(p)
            name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            name_lbl.setStyleSheet("font-size:11px; color:#333;")

            self.grid.addWidget(name_lbl, i, 0)

            sp_min = self._make_spin()
            sp_max = self._make_spin()
            sp_step = self._make_spin()

            dmin, dmax, dstep = self._suggest_bounds(p, df)

            if p in self._user_values:
                umin, umax, ustep = self._user_values[p]
                dmin = umin if umin is not None else dmin
                dmax = umax if umax is not None else dmax
                dstep = ustep if ustep is not None else dstep

            sp_min.setValue(dmin)
            sp_max.setValue(dmax)
            sp_step.setValue(dstep)

            for sp in (sp_min, sp_max, sp_step):
                sp.valueChanged.connect(self._on_any_value_changed)

            self.grid.addWidget(sp_min,  i, 1)
            self.grid.addWidget(sp_max,  i, 2)
            self.grid.addWidget(sp_step, i, 3)
            self._rows[p] = (sp_min, sp_max, sp_step)

        # --- categorical section ---
        if cat_params:
            self.cat_label.setVisible(True)

        for name in cat_params:
            values: List[str] = []
            if df is not None and name in df.columns:
                try:
                    series = df[name].dropna().unique().tolist()
                    values = [str(v) for v in series]
                except Exception:
                    values = []

            self._build_categorical_param(name, values)
        
        # --- molecular section ---
        if mol_params:
            self.mol_label.setVisible(True)

        for name in mol_params:
            values: List[str] = []
            if df is not None and name in df.columns:
                try:
                    series = df[name].dropna().unique().tolist()
                    values = [str(v) for v in series]
                except Exception:
                    values = []

            # For now, we can use the same UI as categorical params, since they also have a list of values.
            self._build_categorical_param(name, values, is_molecular=True)

        self._emit_validity_and_space()

    # ── categorical helpers ────────────────────────────────
    def _build_categorical_param(self, name: str, values: List[str], is_molecular: bool = False):
        """
        Create the collapsible UI for a categorical parameter:
          - header row with toggle
          - content area listing value rows + "add new" line edit
        """
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(2)

        # Header row (toggle + label)
        header = QWidget()
        hh = QHBoxLayout(header)
        hh.setContentsMargins(0, 0, 0, 0)
        hh.setSpacing(4)

        toggle_btn = QToolButton()
        toggle_btn.setCheckable(True)
        toggle_btn.setChecked(False)
        toggle_btn.setArrowType(Qt.ArrowType.RightArrow)
        toggle_btn.setStyleSheet("QToolButton { border: none; padding: 0px; }")

        name_lbl = QLabel(name)
        name_lbl.setToolTip(name)
        name_lbl.setStyleSheet("font-size:11px; color:#333;")

        hh.addWidget(toggle_btn)
        hh.addWidget(name_lbl)
        hh.addStretch(1)

        container_layout.addWidget(header)

        # Content area (hidden by default)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(18, 0, 0, 0)  # indent rows under header
        content_layout.setSpacing(3)

        # Add rows for existing values
        add_row_widget = QWidget()
        add_row_layout = QHBoxLayout(add_row_widget)
        add_row_layout.setContentsMargins(0, 0, 0, 0)
        add_row_layout.setSpacing(4)

        plus_lbl = QLabel("+")
        plus_lbl.setStyleSheet("color:#9CA3AF; font-weight:bold;")
        add_edit = QLineEdit()
        add_edit.setPlaceholderText("Add value and press Enter")
        add_edit.setStyleSheet(
            "QLineEdit {"
            "  border: 1px solid #D1D5DB;"
            "  border-radius: 6px;"
            "  padding: 4px 8px;"
            "  font-size: 11px;"
            "}"
            "QLineEdit:focus {"
            f"  border: 1px solid {SECONDARY};"
            "  background: #FFFFFF;"
            "}"
        )

        for entry in values:
            # Values may be ["A", "B"] OR [("A", True), ("B", False)]
            if isinstance(entry, (tuple, list)) and len(entry) >= 2:
                val = str(entry[0])
                active = bool(entry[1])
            else:
                val = str(entry)
                active = True

            self._create_cat_value_row(name, val, content_layout, add_row_widget, active=active)

        add_row_layout.addWidget(plus_lbl)
        add_row_layout.addWidget(add_edit)
        content_layout.addWidget(add_row_widget)

        content.setVisible(False)
        container_layout.addWidget(content)
        if is_molecular:
            self.mol_layout.addWidget(container)
        else:
            self.cat_layout.addWidget(container)

        # Connect toggle
        def _toggle(checked: bool, btn=toggle_btn, content_widget=content):
            content_widget.setVisible(checked)
            btn.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)

        toggle_btn.toggled.connect(_toggle)

        # Add new value from line edit
        def _on_add_value(pname=name, edit=add_edit, layout=content_layout, add_row=add_row_widget):
            text = edit.text().strip()
            if not text:
                return
            existing = self._collect_categorical_values_from_layout(layout, add_row)
            if any(text == v for (v, _active) in existing):
                edit.clear()
                return
            self._create_cat_value_row(pname, text, layout, add_row)
            edit.clear()
            self._emit_validity_and_space()

        add_edit.returnPressed.connect(_on_add_value)

        if is_molecular:
            self._mol_rows[name] = {
                "container": container,
                "toggle": toggle_btn,
                "content_layout": content_layout,
                "add_row": add_row_widget,
                "add_edit": add_edit,
            }
        else:
            self._cat_rows[name] = {
                "container": container,
                "toggle": toggle_btn,
                "content_layout": content_layout,
                "add_row": add_row_widget,
                "add_edit": add_edit,
            }

    def _create_cat_value_row(
        self,
        param_name: str,
        value: str,
        layout: QVBoxLayout,
        add_row_widget: QWidget,
        active: bool = True
    ):
        """
        Create a single row for a categorical value, with:
          [X]  value_name [V]
        Inserted just before the add_row_widget.
        """
        row_widget = QWidget()
        h = QHBoxLayout(row_widget)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)

        btn = QPushButton("✕")
        btn.setFixedWidth(18)
        btn.setStyleSheet(
            "QPushButton {"
            "  border: none;"
            "  background: transparent;"
            "  color: #9CA3AF;"
            "  font-size: 11px;"
            "}"
            "QPushButton:hover {"
            "  color: #EF4444;"
            "}"
        )

        lbl = QLabel(value)
        lbl.setObjectName("valueLabel")
        lbl.setStyleSheet("font-size:11px; color:#222;")
        lbl.setToolTip(value)

        chk = QCheckBox()
        chk.setObjectName("activeCheck")
        chk.setChecked(active)
        chk.setToolTip("Active in Bayesian optimisation")
        chk.setStyleSheet(f"""
            /* Remove old padding */
            QCheckBox {{
                spacing: 4px;
            }}

            /* The square indicator */
            QCheckBox::indicator {{
                width: 13px;
                height: 13px;
                border-radius: 4px;
                border: 1px solid #d0d0d0;
                background: white;
            }}

            /* Hover: subtle lift */
            QCheckBox::indicator:hover {{
                border: 1px solid {PRIMARY_DARK_BEST};
                background: {PRIMARY_LIGHT};
            }}

            /* Checked: solid modern fill */
            QCheckBox::indicator:checked {{
                background: {PRIMARY_BEST};
                border: 1px solid {PRIMARY_DARK_BEST};
            }}

            /* Pressed */
            QCheckBox::indicator:pressed {{
                background: {PRIMARY_DARK_BEST};
                border: 1px solid {PRIMARY_DARK_BEST};
            }}
        """)


        h.addWidget(btn)
        h.addWidget(lbl)
        h.addStretch(1)
        h.addWidget(chk)

        # Insert before the "add" row
        index = max(0, layout.indexOf(add_row_widget))
        layout.insertWidget(index, row_widget)

        def _remove_row(_, row=row_widget, lay=layout):
            self._delete_cat_row(row, lay)
            self._emit_validity_and_space()

        btn.clicked.connect(_remove_row)

    def _delete_cat_row(self, row_widget: QWidget, layout: QVBoxLayout):
        layout.removeWidget(row_widget)
        row_widget.setParent(None)

    def _collect_categorical_values_from_layout(
        self,
        layout: QVBoxLayout,
        add_row_widget: Optional[QWidget] = None
    ) -> List[tuple[str, bool]]:
        """Collect value labels from the categorical rows in a given layout."""
        vals: List[tuple[str, bool]] = []
        for i in range(layout.count()):
            item = layout.itemAt(i)
            w = item.widget()
            if not w or (add_row_widget is not None and w is add_row_widget):
                continue
            label = w.findChild(QLabel, "valueLabel")
            if not label:
                continue
            txt = label.text().strip()
            if not txt:
                continue
            chk = w.findChild(QCheckBox, "activeCheck")
            active = chk.isChecked() if chk is not None else True
            vals.append((txt, active))
        return vals

    # ── helpers ────────────────────────────────────────────
    def _make_spin(self) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setDecimals(2)
        sp.setRange(-1e12, 1e12)
        sp.setSingleStep(0.1)
        sp.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        sp.setAlignment(Qt.AlignmentFlag.AlignRight)
        sp.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sp.setFixedWidth(50)
        sp.setStyleSheet(
            "QDoubleSpinBox {"
            "  font-size: 11px;"
            "  padding: 2px 4px;"
            "}"
        )
        return sp

    def _suggest_bounds(self, param: str, df: Optional[pd.DataFrame]) -> Tuple[float, float, float]:
        default = (0.0, 1.0, 0.05)
        if df is None or param not in df.columns:
            return default
        try:
            s = pd.to_numeric(df[param], errors="coerce").dropna()
        except Exception:
            return default
        if s.empty:
            return default

        vmin = float(s.min()); vmax = float(s.max())
        if not math.isfinite(vmin) or not math.isfinite(vmax) or vmin == vmax:
            return default

        span = vmax - vmin
        step = self._nicify_step(span / 20.0)
        return (vmin, vmax, step)

    @staticmethod
    def _nicify_step(x: float) -> float:
        if x <= 0 or not math.isfinite(x):
            return 0.05
        mag = 10 ** int(math.floor(math.log10(x)))
        base = round(x / mag, 1)
        return max(1e-6, base * mag)

    def _snapshot_user_values(self):
        for p, (sp_min, sp_max, sp_step) in self._rows.items():
            self._user_values[p] = (sp_min.value(), sp_max.value(), sp_step.value())

    def _on_any_value_changed(self, *_):
        self._emit_validity_and_space()

    def _calculate_space_size(self, space: Dict) -> int:
        """Calculate the combinatorial size of the search space."""
        total_size = 1
        
        # Discrete parameters
        for name, bounds in space.get("discrete", {}).items():
            vmin, vmax, vstep = bounds["min"], bounds["max"], bounds["step"]
            if vstep <= 0 or vmin >= vmax:
                break
            count = math.floor((vmax - vmin) / vstep) + 1
            total_size *= count
            if total_size > 1e9:  # Prevent overflow
                return int(total_size)
                
        # Categorical parameters
        for name, entries in space.get("categorical", {}).items():
            active_count = sum(1 for _, active in entries if active)
            if active_count == 0:
                active_count = 1
            total_size *= active_count
            if total_size > 1e9:
                return int(total_size)
                
        # Molecular parameters
        for name, entries in space.get("molecular", {}).items():
            active_count = sum(1 for _, active in entries if active)
            if active_count == 0:
                active_count = 1
            total_size *= active_count
            if total_size > 1e9:
                return int(total_size)
                
        return int(total_size)

    def _emit_validity_and_space(self):
        ok = self.has_valid_space()
        self.validityChanged.emit(ok)
        
        space = self.get_space()
        self.spaceEdited.emit(space)
        
        # Calculate and display space size
        size = self._calculate_space_size(space)
        if size == 0:
            self.space_size_lbl.setText("Search space: Invalid bounds or no active values")
            self.space_size_lbl.setStyleSheet("font-size:11px; color:#EF4444; font-weight:bold; margin-top:8px;")
        else:
            self.space_size_lbl.setText(f"Hypothetical search space: {size:,} combinations")
            if size > 300000:
                self.space_size_lbl.setStyleSheet("font-size:11px; color:#EF4444; font-weight:bold; margin-top:8px;")
                # Show popup warning only once when it crosses the threshold to avoid spam
                if not self._warned_large_space:
                    self._warned_large_space = True
                    msg = QMessageBox(self)
                    msg.setIcon(QMessageBox.Icon.Warning)
                    msg.setWindowTitle("Large Search Space")
                    msg.setText("<b>Warning: Large Search Space</b>")
                    msg.setInformativeText(f"The hypothetical search space is {size:,} combinations, which is larger than 300,000. This may cause performance issues during optimization.")
                    msg.setStandardButtons(QMessageBox.StandardButton.Ok)
                    msg.setStyleSheet("""
                        QMessageBox { background-color: white; }
                        QMessageBox QLabel { color: #333; font-size: 12px; }
                    """)
                    msg.exec()
            else:
                self.space_size_lbl.setStyleSheet("font-size:11px; color:#333; font-weight:bold; margin-top:8px;")
                # Reset warning flag if the user adjusts bounds to go back under the threshold
                if self._warned_large_space:
                    self._warned_large_space = False

        for sp_min, sp_max, sp_step in self._rows.values():
            bad = (sp_min.value() >= sp_max.value()) or (sp_step.value() <= 0)
            style = "background-color: rgba(255,0,0,0.08);" if bad else ""
            sp_min.setStyleSheet(style); sp_max.setStyleSheet(style); sp_step.setStyleSheet(style)

    # ── public API ─────────────────────────────────────────
    def has_valid_space(self) -> bool:
        # valid if at least one discrete or categorical parameter
        if not self._rows and not self._cat_rows:
            return False
        for sp_min, sp_max, sp_step in self._rows.values():
            if sp_min.value() >= sp_max.value():
                return False
            if sp_step.value() <= 0:
                return False
        return True

    def get_categorical_space(self) -> Dict[str, List[tuple[str, bool]]]:
        """Return possible values for each categorical parameter as (value, active) pairs."""
        out: Dict[str, List[tuple[str, bool]]] = {}
        for name, info in self._cat_rows.items():
            layout = info.get("content_layout")
            add_row = info.get("add_row")
            if isinstance(layout, QVBoxLayout) and isinstance(add_row, QWidget):
                entries = self._collect_categorical_values_from_layout(layout, add_row)
                out[name] = entries
        return out

    def get_molecular_space(self) -> Dict[str, List[tuple[str, bool]]]:
        """Return possible values for each molecular parameter as (value, active) pairs."""
        out: Dict[str, List[tuple[str, bool]]] = {}
        changed_smiles: List[Tuple[str, str, str]] = []  # (param_name, old, new)
        invalid_smiles: List[Tuple[str, str]] = []  # (param_name, invalid_smiles)

        for name, info in self._mol_rows.items():
            layout = info.get("content_layout")
            add_row = info.get("add_row")
            if isinstance(layout, QVBoxLayout) and isinstance(add_row, QWidget):
                entries = []

                i = 0
                while i < layout.count():
                    item = layout.itemAt(i)
                    w = item.widget()
                    if not w or w is add_row:
                        i += 1
                        continue

                    label = w.findChild(QLabel, "valueLabel")
                    if not label:
                        i += 1
                        continue

                    txt = label.text().strip()
                    if not txt:
                        i += 1
                        continue

                    try:
                        mol = Chem.MolFromSmiles(txt)
                        if mol is None:
                            invalid_smiles.append((name, txt))
                            layout.removeWidget(w)
                            w.setParent(None)
                            continue

                        canon = Chem.MolToSmiles(mol)
                    except Exception:
                        invalid_smiles.append((name, txt))
                        layout.removeWidget(w)
                        w.setParent(None)
                        continue
                    
                    if canon != txt:
                        changed_smiles.append((name, txt, canon))
                        label.setText(canon)
                        label.setToolTip(canon)

                    chk = w.findChild(QCheckBox, "activeCheck")
                    active = chk.isChecked() if chk is not None else True
                    entries.append((canon, active))
                    i += 1

                out[name] = entries

        # Show warnings if any changes were made
        if changed_smiles or invalid_smiles:
            self._show_smiles_warning(changed_smiles, invalid_smiles)

        return out

    def get_space(self) -> Dict[str, Dict]:
        """
        Combined discrete + categorical space:

        {
          "discrete": {
             param: {"min":..., "max":..., "step":...},
             ...
          },
          "categorical": {
             param: [(value, active_bool), ...],
             ...
          }
        }
        """
        out_discrete: Dict[str, Dict[str, float]] = {}
        for name, (sp_min, sp_max, sp_step) in self._rows.items():
            out_discrete[name] = {
                "min": float(sp_min.value()),
                "max": float(sp_max.value()),
                "step": float(sp_step.value())
            }

        out_categorical = self.get_categorical_space()
        out_molecular = self.get_molecular_space()

        return {
            "discrete": out_discrete,
            "categorical": out_categorical,
            "molecular": out_molecular
        }

    def load_settings(self, settings: dict):
        """
        Restore panel state from saved settings, supporting both
        discrete and categorical parameter types.
        """
        space = settings.get("param_space")
        if not space:
            return

        discrete_space = space.get("discrete", {})
        categorical_space = space.get("categorical", {})
        molecular_space = space.get("molecular", {})

        self._snapshot_user_values()
        self.clear()

        # --- Rebuild numeric part ---
        row_index = 1
        for name, values in discrete_space.items():
            dmin = values.get("min")
            dmax = values.get("max")
            dstep = values.get("step")

            name_lbl = QLabel(name)
            name_lbl.setToolTip(name)
            name_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            name_lbl.setStyleSheet("font-size:11px; color:#333;")
            self.grid.addWidget(name_lbl, row_index, 0)

            sp_min = self._make_spin()
            sp_max = self._make_spin()
            sp_step = self._make_spin()

            sp_min.setValue(dmin)
            sp_max.setValue(dmax)
            sp_step.setValue(dstep)

            for sp in (sp_min, sp_max, sp_step):
                sp.valueChanged.connect(self._on_any_value_changed)

            self.grid.addWidget(sp_min,  row_index, 1)
            self.grid.addWidget(sp_max,  row_index, 2)
            self.grid.addWidget(sp_step, row_index, 3)
            self._rows[name] = (sp_min, sp_max, sp_step)

            row_index += 1

        # --- Rebuild categorical section ---
        if categorical_space:
            self.cat_label.setVisible(True)

        for name, values in categorical_space.items():
            # values can be ["A","B"] (old cache) or [("A", True), ("B", False)]
            vals: List[tuple[str, bool]] = []
            for entry in values:
                if isinstance(entry, (tuple, list)) and len(entry) >= 2:
                    vals.append((str(entry[0]), bool(entry[1])))
                else:
                    vals.append((str(entry), True))
            self._build_categorical_param(name, vals)
        
        # --- Rebuild molecular section ---
        if molecular_space:
            self.mol_label.setVisible(True)

        for name, values in molecular_space.items():
            # values can be ["A","B"] (old cache) or [("A", True), ("B", False)]
            vals: List[tuple[str, bool]] = []
            for entry in values:
                if isinstance(entry, (tuple, list)) and len(entry) >= 2:
                    vals.append((str(entry[0]), bool(entry[1])))
                else:
                    vals.append((str(entry), True))
            self._build_categorical_param(name, vals, is_molecular=True)

        self._emit_validity_and_space()

    def _show_smiles_warning(
        self, 
        changed: List[Tuple[str, str, str]], 
        invalid: List[Tuple[str, str]]
    ):
        """Show a warning dialog about SMILES canonicalization."""
        msg_parts = []
        
        if changed:
            msg_parts.append("<b>Non-canonical SMILES were converted to canonical form:</b>")
            for param_name, old, new in changed[:5]:  # Show first 5
                msg_parts.append(f"  • <i>{param_name}</i>: <code>{old}</code> → <code>{new}</code>")
            if len(changed) > 5:
                msg_parts.append(f"  <i>... and {len(changed) - 5} more</i>")
            msg_parts.append("")
        
        if invalid:
            msg_parts.append("<b>Invalid SMILES were removed:</b>")
            for param_name, invalid_smi in invalid[:5]:  # Show first 5
                msg_parts.append(f"  • <i>{param_name}</i>: <code>{invalid_smi}</code>")
            if len(invalid) > 5:
                msg_parts.append(f"  <i>... and {len(invalid) - 5} more</i>")
        
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle("SMILES Validation")
        msg.setText("<b>SMILES strings were modified</b>")
        msg.setInformativeText("<br>".join(msg_parts))
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg.setStyleSheet("""
            QMessageBox {
                background-color: white;
            }
            QMessageBox QLabel {
                color: #333;
                font-size: 12px;
            }
        """)
        msg.exec()
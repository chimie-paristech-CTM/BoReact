from __future__ import annotations

from BoReact.ui.qt import Qt, QAbstractTableModel, QModelIndex, Signal
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog,
    QGroupBox, QDialog, QTableView, QListWidget, QListView,
    QComboBox, QMessageBox, QLineEdit, QSizePolicy, QFrame,
    QHeaderView, QAbstractItemView, QTreeWidget, QTreeWidgetItem
)
from BoReact.ui.qt import QFont, QGuiApplication

from typing import List, Optional, Dict
import os

import pandas as pd

from BoReact.utils import file_key
from BoReact.ui.optimization_panel.input_panels import utils

# Palette (primary: deep violet/blue, secondary: teal) + subtle variants
PRIMARY = "#342CA0"          # main violet/blue
PRIMARY_DARK = "#2A2386"     # slightly deeper shade
PRIMARY_LIGHT = "#4B43D3"    # optional lighter accent
PRIMARY_BEST = "#FF97D7"     # pink highlight for top bar
PRIMARY_LIGHT = "#FFE2F4"     # pink highlight for top bar
PRIMARY_DARK_BEST = "#E36AB7"
SECONDARY = "#00F9CC"        # teal
SECONDARY_LIGHT = "#EDFFFA"
SECONDARY_DARK = "#00CAA1"
GRID_COLOR = "#CBD5E1"       # soft slate-300
SPINE_COLOR = "#E5E7EB"      # slate-200
DARK_GRAY = "#666666"      # for secondary text
GRAY = "#E3E3E3"           # for disabled text
# ------------------------------ #
# Pandas -> QTableView model
# ------------------------------ #
class _PandasPreviewModel(QAbstractTableModel):
    def __init__(self, df: pd.DataFrame, parent: QWidget | None = None):
        super().__init__(parent)
        self._df = df

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._df.index)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._df.columns)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            val = self._df.iat[index.row(), index.column()]
            return "" if pd.isna(val) else str(val)
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return str(self._df.columns[section])
        else:
            return str(section + 1)


# ------------------------------ #
# Modal dialog : preview + mapping
# ------------------------------ #
class _ExcelPreviewDialog(QDialog):
    """Shows a 10-row preview and lets the user select parameter columns + target column."""
    confirmed = Signal(list, list, dict)  # (param_columns, target_columns, param_types)

    def __init__(self, df: pd.DataFrame, parent: QWidget | None = None,
                 initial_params: Optional[List[str]] = None,
                 initial_target: Optional[List[str]] = None,
                 initial_types: Optional[Dict[str, str]] = None,):
        
        super().__init__(parent)
        self.setWindowTitle("Preview & Select Columns")
        self.setModal(True)
        self._df = df
        self._initial_params = set(initial_params or [])
        self._initial_target = set(initial_target or [])
        self._initial_types = dict(initial_types) if initial_types else {}
        self._param_type_map = dict(self._initial_types)  # name -> "discrete" / "categorical" / "molecular"
        self._type_combos: Dict[str, QComboBox] = {}

        self._base_point_size = 11.0  # fallback if discovery fails
        self._build_ui()
        self._init_size_and_zoom()

    def _build_ui(self):
        self.setStyleSheet(f"""
            QDialog {{
                background: #FFFFFF;
            }}
            QLabel {{
                color: #222;
                font-size: 12px;
            }}
            QComboBox {{
                padding: 6px 10px;
                border: 1px solid {GRID_COLOR};
                border-radius: 6px;
                background: #FAFAFA;
                font-size: 12px;
            }}
            QComboBox::drop-down {{
                border: none;
            }}
            QComboBox::down-arrow {{
                image: url(:/qt-project.org/styles/commonstyle/images/arrow-down-16.png);
                width: 12px;
                height: 12px;
            }}
            QTableView {{
                border: none;
                gridline-color: {GRID_COLOR};
                selection-background-color: {PRIMARY_LIGHT};
                selection-color: white;
                font-size: 11px;
            }}
            QListWidget {{
                border: none;
                font-size: 11px;
            }}
            QPushButton {{
                background-color: {SECONDARY};
                border-radius: 6px;
                padding: 6px 14px;
                font-weight: bold;
                color: #000;
            }}
            QPushButton:hover {{
                background-color: {SECONDARY_DARK};
            }}
            /* Sleek scrollbars */
            QScrollBar:vertical {{
                border: none;
                background: #F5F5F5;
                width: 8px;
                margin: 0px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical {{
                background: {PRIMARY_LIGHT};
                min-height: 30px;
                border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {PRIMARY};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}

            QScrollBar:horizontal {{
                border: none;
                background: #F5F5F5;
                height: 8px;
                margin: 0px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal {{
                background: {PRIMARY_LIGHT};
                min-width: 30px;
                border-radius: 4px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {PRIMARY};
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        # View options
        view_bar = QHBoxLayout()
        lbl = QLabel("Zoom:")
        lbl.setStyleSheet("font-weight:bold;")
        view_bar.addWidget(lbl)
        self.zoom_combo = QComboBox()
        self.zoom_combo.addItems(["80%", "90%", "100%", "110%"])
        self.zoom_combo.setCurrentText("90%")
        self.zoom_combo.currentTextChanged.connect(self._on_zoom_changed)
        view_bar.addWidget(self.zoom_combo)
        view_bar.addStretch(1)
        layout.addLayout(view_bar)

        # Preview frame
        preview_box = QFrame()
        preview_box.setObjectName("sectionFrame")
        preview_box.setStyleSheet(f"""
            QFrame#sectionFrame {{
                border: 1px solid {GRID_COLOR};
                border-radius: 8px;
                background: #FAFAFA;
            }}
        """)
        pv = QVBoxLayout(preview_box)
        pv.setContentsMargins(10, 10, 10, 10)
        pv.setSpacing(6)

        lbl_prev = QLabel("Preview (first 10 rows)")
        lbl_prev.setStyleSheet("font-weight:bold; color:#333;")
        pv.addWidget(lbl_prev)

        self.table = QTableView()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setModel(_PandasPreviewModel(self._df.head(10)))

        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hh.setStretchLastSection(False)

        vh = self.table.verticalHeader()
        vh.setVisible(False)

        pv.addWidget(self.table)
        layout.addWidget(preview_box)

        # Mapping frame
        map_box = QFrame()
        map_box.setObjectName("sectionFrame")
        map_box.setStyleSheet(f"""
            QFrame#sectionFrame {{
                border: 1px solid {GRID_COLOR};
                border-radius: 8px;
                background: #FFFFFF;
            }}
        """)
        mv = QHBoxLayout(map_box)
        mv.setSpacing(20)

        left = QVBoxLayout()
        lbl_params = QLabel("Parameters (select one or more):")
        lbl_params.setStyleSheet("font-weight:bold;")
        self.params_list = QListWidget()

        # Make the list feel a bit nicer
        self.params_list.setMouseTracking(True)  # enables :hover updates
        self.params_list.setAlternatingRowColors(False)
        self.params_list.setSpacing(2)           # space between rows (optional)

        # Modern checkbox indicator styling for QListWidget items
        self.params_list.setStyleSheet(f"""
            QListView {{
                background: #FFFFFF;
                outline: 0;
                font-size: 13px;
            }}
            QListView::item {{
                padding: 6px 8px;                /* comfy click target */
                color: #222;
            }}
            QListView::item:selected {{
                background: #F5F7FF;             /* subtle selection bg */
                color: #111;
            }}

            QListView::indicator {{
                width: 10px; height: 10px;
                border: 2px solid #00F9CC;       /* SECONDARY */
                border-radius: 3px;
                background: transparent;
                margin-right: 8px;               /* gap from text */
                margin-left: 4px;                /* small left inset */
            }}
            QListView::indicator:hover {{
                border-color: #00CAA1;           /* SECONDARY_DARK */
            }}
            QListView::indicator:checked {{
                background: #00F9CC;             /* fill when checked */
                border-color: #00F9CC;
            }}
        """)



        lbl_params = QLabel("Parameters:")
        lbl_params.setStyleSheet("font-weight:bold;")

        self.params_tree = QTreeWidget()
        self.params_tree.setColumnCount(3)

        # Hide header row
        self.params_tree.setHeaderHidden(True)

        self.params_tree.setStyleSheet(f"""
            QTreeWidget {{
                background: #FFFFFF;
                border: 0px solid {GRID_COLOR};
                border-radius: 6px;
                font-size: 12px;
                outline: none;
            }}

            /* --- Header --- */
            QHeaderView::section {{
                background: #F8F8F8;
                color: #333;
                padding: 6px 8px;
                font-weight: bold;
                border: none;
                border-right: 1px solid {SPINE_COLOR};
            }}
            QHeaderView::section:last {{
                border-right: none;
            }}

            /* --- Rows --- */
            QTreeView::item {{
                height: 26px;
                padding: 4px 6px;
                border: none;
            }}

            QTreeView::item:hover {{
                background: #F5F5F5;
                border-radius: 4px;
            }}

            QTreeView::item:selected {{
                background: {SECONDARY_LIGHT};
                color: #000;
                border-radius: 4px;
            }}

            /* --- Checkbox indicator (modern, flat, sleek) --- */
            QTreeView::indicator {{
                width: 14px;
                height: 14px;
            }}

            QTreeView::indicator:unchecked {{
                border: 2px solid {SECONDARY};
                border-radius: 4px;
                background: transparent;
            }}

            QTreeView::indicator:unchecked:hover {{
                border-color: {SECONDARY_DARK};
            }}

            QTreeView::indicator:checked {{
                border: 2px solid {SECONDARY};
                background: {SECONDARY};
                border-radius: 4px;
            }}

            QTreeView::indicator:checked:hover {{
                background: {SECONDARY_DARK};
                border-color: {SECONDARY_DARK};
            }}

            /* --- Remove ugly dotted lines / focus rect --- */
            QTreeView::branch {{
                background: transparent;
            }}
            QTreeView::branch::line {{
                background: transparent;
            }}
            QTreeView::branch::closed,
            QTreeView::branch::open {{
                image: none;
            }}
        """)


        self.params_tree.setColumnCount(3)
        self.params_tree.setHeaderLabels(["", "", ""])
        self.params_tree.header().setStretchLastSection(False)
        self.params_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.params_tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.params_tree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.params_tree.header().resizeSection(2, 180)   # example: 180px
        self.params_tree.header().setStyleSheet("border: none;")
        left.addWidget(lbl_params)
        left.addWidget(self.params_tree)

        print(f'INITIAL TYPES: {self._initial_types}')
        # Add rows
        self._tree_items = {}

        for col in self._df.columns:
            item = QTreeWidgetItem(self.params_tree)
            item.setText(1, col)  # column name
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked if col in self._initial_params else Qt.CheckState.Unchecked)

            # create type selector
            combo = QComboBox()

            combo.setStyleSheet(f"""
                    QComboBox {{
                        border: none;
                        background: transparent;
                        padding: 2px 6px;
                        font-size: 12px;
                        color: #222;
                    }}
                    QComboBox:hover {{
                        background: #F5F5F5;
                        border-radius: 4px;
                    }}
                    QComboBox::drop-down {{
                        border: none;
                        width: 14px;
                    }}
                    QComboBox::down-arrow {{
                        image: url(:/qt-project.org/styles/commonstyle/images/arrow-down-16.png);
                        width: 10px;
                        height: 10px;
                        padding-right: 2px;
                    }}

                    /* Popup */
                    QComboBox QAbstractItemView {{
                        border: 1px solid {GRID_COLOR};
                        background: white;
                        selection-background-color: {PRIMARY_LIGHT};
                        outline: none;
                    }}
                    QComboBox QAbstractItemView::item {{
                        padding: 4px 6px;
                    }}
                    QComboBox QAbstractItemView::item:hover {{
                        background: #F0F0F0;
                    }}
            """)

            combo.addItems(["Discrete", "Categorical", "Molecular"])

            prev = self._initial_types.get(col, "discrete")
            type_map = {
                "categorical": "Categorical",
                "molecular": "Molecular",
                "discrete": "Discrete"
            }
            combo.setCurrentText(type_map.get(prev.lower(), "Discrete"))

            self.params_tree.setItemWidget(item, 2, combo)

            combo.currentTextChanged.connect(lambda txt, n=col: self._on_type_changed(n, txt))

            self._tree_items[col] = (item, combo)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet(f"color:{GRID_COLOR};")

        right = QVBoxLayout()
        lbl_target = QLabel("Targets:")
        lbl_target.setStyleSheet("font-weight:bold;")
        
        self.targets_tree = QTreeWidget()
        self.targets_tree.setColumnCount(2)

        # Hide header row
        self.targets_tree.setHeaderHidden(True)

        self.targets_tree.setStyleSheet(f"""
            QTreeWidget {{
                background: #FFFFFF;
                border: 0px solid {GRID_COLOR};
                border-radius: 6px;
                font-size: 12px;
                outline: none;
            }}

            /* --- Header --- */
            QHeaderView::section {{
                background: #F8F8F8;
                color: #333;
                padding: 6px 8px;
                font-weight: bold;
                border: none;
                border-right: 1px solid {SPINE_COLOR};
            }}
            QHeaderView::section:last {{
                border-right: none;
            }}

            /* --- Rows --- */
            QTreeView::item {{
                height: 26px;
                padding: 4px 6px;
                border: none;
            }}

            QTreeView::item:hover {{
                background: #F5F5F5;
                border-radius: 4px;
            }}

            QTreeView::item:selected {{
                background: {SECONDARY_LIGHT};
                color: #000;
                border-radius: 4px;
            }}

            /* --- Checkbox indicator (modern, flat, sleek) --- */
            QTreeView::indicator {{
                width: 14px;
                height: 14px;
            }}

            QTreeView::indicator:unchecked {{
                border: 2px solid {SECONDARY};
                border-radius: 4px;
                background: transparent;
            }}

            QTreeView::indicator:unchecked:hover {{
                border-color: {SECONDARY_DARK};
            }}

            QTreeView::indicator:checked {{
                border: 2px solid {SECONDARY};
                background: {SECONDARY};
                border-radius: 4px;
            }}

            QTreeView::indicator:checked:hover {{
                background: {SECONDARY_DARK};
                border-color: {SECONDARY_DARK};
            }}

            /* --- Remove ugly dotted lines / focus rect --- */
            QTreeView::branch {{
                background: transparent;
            }}
            QTreeView::branch::line {{
                background: transparent;
            }}
            QTreeView::branch::closed,
            QTreeView::branch::open {{
                image: none;
            }}
        """)


        self.targets_tree.setColumnCount(2)
        self.targets_tree.setHeaderLabels(["", ""])
        self.targets_tree.header().setStretchLastSection(False)
        self.targets_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.targets_tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.targets_tree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.targets_tree.header().resizeSection(2, 180)   # example: 180px
        self.targets_tree.header().setStyleSheet("border: none;")
        right.addWidget(lbl_target)
        right.addWidget(self.targets_tree)

        # Add rows
        self._tree_items_targets = {}

        for col in self._df.columns:
            item = QTreeWidgetItem(self.targets_tree)
            item.setText(1, col)  # column name
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Checked if col in self._initial_target else Qt.CheckState.Unchecked)

            self._tree_items_targets[col] = item

        mv.addLayout(left, 2)
        mv.addWidget(sep)
        mv.addLayout(right, 1)
        layout.addWidget(map_box)

        # Buttons
        btn_box = QHBoxLayout()
        btn_box.addStretch(1)
        self.ok_btn = QPushButton("Confirm")
        self.ok_btn.setStyleSheet(f"""
            QPushButton {{
                padding: 4px 10px;
                border: 1px solid {SECONDARY};
                border-radius: 6px;
                background: {SECONDARY_LIGHT};
                font-size: 12px;
            }}
            QPushButton:hover {{
                background: #CCFFEE;
                border: 1px solid {SECONDARY_DARK};
            }}
        """)
        self.ok_btn.clicked.connect(self._on_accept)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                padding: 4px 10px;
                border: 1px solid {DARK_GRAY};
                border-radius: 6px;
                background: {GRID_COLOR};
                font-size: 12px;    
            }}
            QPushButton:hover {{
                background: {GRAY};
                border: 1px solid {DARK_GRAY};
            }}
        """)

        cancel_btn.clicked.connect(self.reject)


        btn_box.addWidget(cancel_btn)
        btn_box.addWidget(self.ok_btn)
        layout.addLayout(btn_box)

    def _init_size_and_zoom(self):
        # Make the dialog larger by default (about 75% width, 70% height of screen)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            g = screen.availableGeometry()
            self.resize(int(g.width() * 0.75), int(g.height() * 0.70))
        else:
            self.resize(1100, 700)

        # Apply initial zoom from combo (90%)
        self._apply_zoom_from_combo()

        # After sizing & zooming, auto-fit columns to contents
        self.table.resizeColumnsToContents()

    # ── Zoom helpers
    def _on_zoom_changed(self, text: str):
        self._apply_zoom_from_combo()
        self.table.resizeColumnsToContents()

    def _apply_zoom_from_combo(self):
        pct = int(self.zoom_combo.currentText().replace("%", ""))
        self._apply_zoom(pct)

    def _apply_zoom(self, percent: int):
        # Adjust table font and row height
        size = max(7.0, round(self._base_point_size * (percent / 100.0), 1))
        f = QFont(self.table.font())
        f.setPointSizeF(size)
        self.table.setFont(f)

        # Compact row height according to font
        # ~1.6x font point size is a decent heuristic for row height
        row_h = max(16, int(size * 1.6))
        self.table.verticalHeader().setDefaultSectionSize(row_h)

    def _on_accept(self):
        params = []
        for name, (item, combo) in self._tree_items.items():
            if item.checkState(0) == Qt.CheckState.Checked:
                params.append(name)

        targets = []
        for name, item in self._tree_items_targets.items():
            if item.checkState(0) == Qt.CheckState.Checked:
                targets.append(name)

        if len(targets) == 0:
            QMessageBox.warning(self, "Missing target", "Please select at least one target column.")
            return
        if len(params) == 0:
            QMessageBox.warning(self, "Missing parameters", "Please select at least one parameter column.")
            return
        
        if any(map( lambda v: v in targets, params)):
            resp = QMessageBox.question(
                self, "Target also in parameters?",
                f"Do you want to keep it as a parameter as well?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if resp == QMessageBox.StandardButton.No:
                params = [p for p in params if p not in targets]

        selected_cols = list(set(params + targets))
        errors = []
        
        for col in selected_cols:
            empty_indices = self._df[self._df[col].isna()].index.tolist()
            if empty_indices:
                excel_rows = ", ".join([str(i + 2) for i in empty_indices[:5]])
                if len(empty_indices) > 5:
                    excel_rows += f" and {len(empty_indices) - 5} more"
                errors.append(f"• <b>{col}</b>: {len(empty_indices)} empty cell(s) <br>&nbsp;&nbsp;&nbsp;&nbsp;<i>(e.g., Excel row(s): {excel_rows})</i>")
        
        for target in targets:
            is_not_na = ~self._df[target].isna()
            is_not_numeric = pd.to_numeric(self._df[target], errors='coerce').isna()
            invalid_mask = is_not_na & is_not_numeric
            
            invalid_indices = self._df[invalid_mask].index.tolist()
            if invalid_indices:
                excel_rows = ", ".join([str(i + 2) for i in invalid_indices[:5]])
                if len(invalid_indices) > 5:
                    excel_rows += f" and {len(invalid_indices) - 5} more"
                
                invalid_vals = self._df.loc[invalid_indices, target].astype(str).str.strip().unique()
                vals_display = ", ".join([f"'{v}'" for v in invalid_vals[:3]])
                if len(invalid_vals) > 3:
                    vals_display += " etc."
                    
                errors.append(f"• <b>{target}</b>: {len(invalid_indices)} non-numerical value(s) found (e.g., {vals_display}) <br>&nbsp;&nbsp;&nbsp;&nbsp;<i>(Excel row(s): {excel_rows})</i>")
        
        if errors:
            msg_parts = [
                "<b>Data validation failed for the selected columns:</b>",
                ""
            ] + errors + [
                "",
                "<b>Please correct these issues in your Excel file and reload it.</b>",
                "Targets must be strictly numerical, and no selected column can contain empty cells."
            ]
            
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Critical)
            msg.setWindowTitle("Data Validation Error")
            msg.setText("<b>Configuration blocked</b>")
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
            return  

        # Build param_types for checked params
        param_types: Dict[str, str] = {}
        for name in params:
            _item, combo = self._tree_items[name]
            txt = combo.currentText().lower()
            param_types[name] = txt

        self.confirmed.emit(params, targets, param_types)
        self.accept()

    def _on_type_changed(self, name: str, text: str):
        t = (text or "").lower()
        self._param_type_map[name] = t


# ------------------------------ #
# Public widget : ExcelInputPanel
# ------------------------------ #
class ExcelInputPanel(QWidget):
    """
    Small panel to:
      1) choose an Excel file,
      2) preview the first 10 rows,
      3) select parameter columns & target,
      4) emit selection signals to parent widgets.

    Signals
    -------
    fileLoaded(str, pd.DataFrame):
        Emitted after Excel is loaded successfully.
    selectionConfirmed(dict):
        Emitted with a dict {'file_path', 'param_columns', 'target_columns'}.
    """
    fileLoaded = Signal(str, object)          # path, dataframe
    selectionConfirmed = Signal(dict)         # {'file_path', 'param_columns', 'target_columns'}

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._df: Optional[pd.DataFrame] = None
        self._file_path: Optional[str] = None
        self._param_cols: List[str] = []
        self._target_cols: List[str] = []
        self._param_types: Dict[str, str] = {}

        self._build_ui()

    # -------------------------- UI -------------------------- #
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        box = QGroupBox("Experimental data")
        v = QVBoxLayout(box)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(6)
        # Row: file selector
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText("No file selected")
        self.path_edit.setMaximumWidth(140)

        btn_browse = QPushButton("Browse…")
        btn_browse.setStyleSheet(f"""
            QPushButton {{
                padding: 4px 10px;
                border-radius: 6px;
                background: {SECONDARY_LIGHT};
                font-size: 10px;
            }}
            QPushButton:hover {{
                background: #A8FFE0;
            }}
        """)

        btn_browse.clicked.connect(self._on_browse)
        btn_browse.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        btn_browse.setFixedWidth(88)
        btn_browse.setMinimumWidth(0)

        btn_map = QPushButton("Preview")
        btn_map.setStyleSheet(f"""
            QPushButton {{
                padding: 4px 10px;
                border-radius: 6px;
                background: {PRIMARY_LIGHT};
                font-size: 10px;
            }}
            QPushButton:hover {{
                background: {PRIMARY_BEST};
            }}
        """)
        btn_map.setEnabled(False)
        btn_map.clicked.connect(self._on_preview_map)
        btn_map.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        btn_map.setFixedWidth(88)
        btn_map.setMinimumWidth(0)
        self.btn_map = btn_map

        row.addWidget(self.path_edit, 1)
        row.addWidget(btn_browse)
        row.addWidget(btn_map)
        v.addLayout(row)

        # Info label
        self.info_lbl = QLabel("Please load an Excel file (.xlsx, .xls).")
        self.info_lbl.setStyleSheet("color: #666;")
        v.addWidget(self.info_lbl)

        # Summary label (after selection)
        self.summary_lbl = QLabel("")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setVisible(False)
        v.addWidget(self.summary_lbl)

        root.addWidget(box)

        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.setMaximumWidth(340)

    # ----------------------- Handlers ----------------------- #
    def _on_browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Excel file", "", "Excel Files (*.xlsx *.xls);;All Files (*)"
        )
        if not path:
            return

        try:
            df = pd.read_excel(path)
        except Exception as e:
            QMessageBox.critical(self, "Load error", f"Could not read Excel file:\n{e}")
            return

        self._df = df
        self._file_path = path

        # load cache for this file
        settings = utils.load_cache().get(file_key(path), None)
        if settings:
            print('CACHE LOADED')
            # auto-populate UI with saved settings
            self._apply_cached_settings(settings)
            self._on_mapping_confirmed(
                self._param_cols,
                self._target_cols,
                self._param_types if self._param_types else {}
            )

        # Show only basename so the line edit stays short
        self.path_edit.setText(os.path.basename(path))
        self.info_lbl.setText(f"Loaded {len(df)} rows, {len(df.columns)} columns.")
        self.btn_map.setEnabled(True)
        self.fileLoaded.emit(path, df)


    def _on_preview_map(self):
        if self._df is None:
            QMessageBox.information(self, "No data", "Please load an Excel file first.")
            return

        dlg = _ExcelPreviewDialog(self._df, self,
                                    initial_params=self._param_cols,
                                    initial_target=self._target_cols,
                                    initial_types=dict(self._param_types)
        )

        dlg.confirmed.connect(self._on_mapping_confirmed)
        dlg.exec()

    def _on_mapping_confirmed(self, param_cols: List[str], target_cols: List[str], param_types: Dict[str, str]):
        self._param_cols = list(param_cols)
        self._target_cols = list(target_cols)
        self._param_types = dict(param_types or {})

        # Update summary
        fname = os.path.basename(self._file_path) if self._file_path else "(unsaved)"
        txt = (
            f"<b>File:</b> {fname}<br>"
            f"<b>Targets:</b> {', '.join(self._target_cols)}<br>"
            f"<b>Parameters:</b> {', '.join(self._param_cols)}"
        )
        self.summary_lbl.setText(txt)
        self.summary_lbl.setVisible(True)

        payload = {
            "file_path": self._file_path,
            "param_columns": self._param_cols,
            "target_columns": self._target_cols,
            "param_types_config": self._param_types,
        }
        self.selectionConfirmed.emit(payload)

    # --------------------- Public getters ------------------- #
    def has_valid_selection(self) -> bool:
        return bool(self._file_path and self._df is not None and self._target_cols and self._param_cols)


    def _apply_cached_settings(self, settings: dict):
        param_cols = settings.get("param_columns", [])
        target_cols = settings.get("target_columns", [])
        param_types = settings.get("parameter_types", {})

        # Restore selected parameter columns
        if isinstance(param_cols, list) and all(isinstance(c, str) for c in param_cols):
            self._param_cols = param_cols

        # Restore selected target column
        if isinstance(target_cols, list) and all(isinstance(c, str) for c in target_cols):
            self._target_cols = target_cols

        print('GET CACHE BEFORE:', param_types)
        # Restore parameter types
        if isinstance(param_types, dict):   
            # Ensure all keys & values are valid
            self._param_types = {
                k: v for k, v in param_types.items()
                if isinstance(k, str) and isinstance(v, str)
            }

    def selected_config(self) -> Dict[str, object]:
        return {
            "file_path": self._file_path,
            "param_columns": list(self._param_cols),
            "target_columns": list(self._target_cols),
            "param_types_config": dict(self._param_types),  # NEW
            "dataframe": self._df,  # included for convenience
        }

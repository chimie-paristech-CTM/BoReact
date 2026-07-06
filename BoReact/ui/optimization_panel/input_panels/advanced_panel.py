# BoReact/ui/bayesian_panel/input_panels/advanced_panel.py
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QGroupBox, QLabel, QPushButton,
    QSpinBox, QHBoxLayout, QComboBox, QListView, QFrame,
    QDialog, QListWidget, QTreeWidget, QTreeWidget,
    QHeaderView, QTreeWidgetItem, QMessageBox, QSizePolicy,
    QLineEdit, QDoubleValidator, QLocale
)
from BoReact.ui.qt import Signal, Qt

from typing import List, Optional, Dict

from BoReact.ui.optimization_panel.input_panels.utils import AcqFuncClass

DEFAULT_ACQ_FUNCTION_SINGLE_TARGET = 'qLogEI'
DEFAULT_ACQ_FUNCTION_MULTI_TARGET = 'qLogNEHVI'
DEFAULT_ENCODER = 'T5'
ACQ_FUNCTIONS_MULTI: List[str] = ["qLogNEHVI", "qLogNParEGO"]
ACQ_FUNCTIONS_SINGE: List[str] = ["qLogEI", "UCB"]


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

class AdvancedPanel(QWidget):
    """
    Panel for advanced Bayesian Optimization settings:
    - Batch size (int)
    - Recommender: Random, Bayesian, LHS

    Signals
    -------
    settingsChanged(dict):
        Emitted with a dict {'batch_size', 'recommender'}
    selectionConfirmed(dict):
        Emitted with a dict {'enc_types', 'acq_func'}.
    """

    settingsChanged = Signal(dict)
    selectionConfirmed = Signal(dict)  

    def __init__(self, parent=None):
        super().__init__(parent)

        self._mol_params: List[str] = []
        self._enc_types: Dict[str, str] = {}
        self._acq_func_list: List[str] = []
        self._acq_func: str = None
        self._param_acq_func: Dict[str, str] = {}

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        box = QGroupBox("Advanced Settings")
        vbox = QVBoxLayout(box)

        # Batch size
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Batch size:"))
        self.batch_spin = QSpinBox()
        self.batch_spin.setMinimum(1)
        self.batch_spin.setMaximum(20)
        self.batch_spin.setValue(1)
        self.batch_spin.valueChanged.connect(self._emit_settings)

        self.batch_spin.setStyleSheet(f"""
            QSpinBox {{
                border: 1px solid {GRID_COLOR};
                border-radius: 4px;
                padding: 4px 6px;
                background: #FFFFFF;
                selection-background-color: {PRIMARY_LIGHT};
                font-size: 12px;
            }}
            QSpinBox::up-button, QSpinBox::down-button {{
                width: 16px;
                border: none;
                background: {PRIMARY_BEST};
            }}
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
                background: {PRIMARY_LIGHT};
            }}
        """)

        row1.addWidget(self.batch_spin)
        vbox.addLayout(row1)

        # Recommender selection (Random / Bayesian / LHS)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Recommender:"))

        self.recommender_combo = QComboBox()
        view2 = QListView()
        view2.setMouseTracking(True)
        self.recommender_combo.setView(view2)
        self.recommender_combo.addItems(["Random", "Bayesian", "LHS"])
        self.recommender_combo.currentIndexChanged.connect(self._emit_settings)

        self.recommender_combo.setStyleSheet(f"""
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

        row2.addWidget(self.recommender_combo)
        vbox.addLayout(row2)

        #Advance bottom
        btn_settings = QPushButton("More")
        btn_settings.setStyleSheet(f"""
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

        btn_settings.clicked.connect(self._on_setting_map)
        btn_settings.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        btn_settings.setFixedWidth(88)
        btn_settings.setMinimumWidth(0)
        self.btn_settings = btn_settings

        vbox.addWidget(btn_settings)

        # Summary label – hidden until the dialog has been confirmed at least once
        self.summary_lbl = QLabel()
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setVisible(False)
        vbox.addWidget(self.summary_lbl)

        #vbox.addLayout(row2)

        root.addWidget(box)
        root.addStretch(1)

    def _emit_settings(self):
        settings = {
            "batch_size": self.batch_spin.value(),
            "recommender": self.recommender_combo.currentText().lower(),
        }
        self.settingsChanged.emit(settings)


    def get_settings(self) -> dict:
        
        if self._acq_func:
            acq_function = AcqFuncClass(self._acq_func, self._param_acq_func)
        else:
            acq_function = AcqFuncClass(self._acq_func_list[0], self._param_acq_func)
        
        if not self._enc_types:
            enc_types = {param: DEFAULT_ENCODER for param in self._mol_params}
        else:
            enc_types = self._enc_types

        return {
            "batch_size": self.batch_spin.value(),
            "recommender": self.recommender_combo.currentText().lower(),
            "enc_types": enc_types,
            "acq_func": acq_function,
        }

    def reset(self):
        self.batch_spin.setValue(1)
        self.recommender_combo.setCurrentIndex(1)

    # in AdvancedPanel
    def set_options(self, param_types: Optional[Dict[str, str]] = None, target_names: Optional[List[str]] = None):
        self.set_encoders(param_types)
        self.set_acq_funcs(target_names)

    def set_encoders(self, param_types: Optional[Dict[str, str]] = None):

        self._mol_params = list(param_name for param_name in param_types.keys() if param_types[param_name] == "molecular")
        self._enc_types = {k: v for k, v in self._enc_types.items() if k in self._mol_params}
    
    def set_acq_funcs(self, target_names: Optional[List[str]] = None):
        is_multi = True if len(target_names) > 1 else False

        if is_multi:
            self._acq_func_list = ACQ_FUNCTIONS_MULTI
        else:
            self._acq_func_list = ACQ_FUNCTIONS_SINGE

    def load_settings(self, settings: dict):
        if "batch_size" in settings:
            self.batch_spin.setValue(settings["batch_size"])
        if "recommender" in settings:
            idx = self.recommender_combo.findText(settings["recommender"].capitalize())
            if idx >= 0:
                self.recommender_combo.setCurrentIndex(idx)
    
    def _on_setting_map(self):

        dlg = _AdvancedSettingDialog(
            parent=self,
            mol_params=self._mol_params,
            initial_enc_types=self._enc_types,
            initial_acq_funcs=self._acq_func_list
        )

        dlg.confirmed.connect(self._on_mapping_confirmed)
        dlg.exec()
    
    def _on_mapping_confirmed(self, enc_types: Dict[str, str], acq_func: str, param_acq_function : dict):
        # enc_types  : {mol_param_name -> encoder_name}, e.g. {"Solvent": "T5", "Substance": "MORDRED"}

        self._enc_types = dict(enc_types or {})
        self._acq_func = acq_func
        self._param_acq_func = param_acq_function

        # Update summary label so the user can see the current choices at a glance
        enc_summary = ", ".join(f"{p} → {e}" for p, e in self._enc_types.items()) or "—"
        acq_summary = self._acq_func
        txt = (
            f"<b>Encoders:</b> {enc_summary}<br>"
            f"<b>Acquisition function:</b> {acq_summary}"
        )
        self.summary_lbl.setText(txt)
        self.summary_lbl.setVisible(True)


        payload = {
            "enc_types": self._enc_types,
            "acq_func": self._acq_func,
        }
        self.selectionConfirmed.emit(payload)

# ------------------------------ #
# Modal dialog : encoder + acq-function picker
# ------------------------------ #
class _AdvancedSettingDialog(QDialog):
    """
    Auxiliary dialog for advanced encoder / acquisition-function settings.

    Inputs
    ------
    
    Output  (via ``confirmed`` signal)
    ------
    enc_types  : Dict[str, str]  –  {mol_param_name: encoder_name}
    acq_func   : str             –  selected acquisition function names
    """

    # ------------------------------------------------------------------ #
    # Predefined lists – add / remove entries here as the back-end grows  #
    # ------------------------------------------------------------------ #
    ENCODER_TYPES: List[str] = ["MORDRED", "T5", "CHEMBERTA", "CHEMELEON"]       

    confirmed = Signal(dict, str, dict)  # (encoder_types, acq_func, param_acq_func)

    def __init__(
        self, 
        parent: QWidget | None = None,
        mol_params: Optional[List[str]] = None,
        initial_enc_types: Optional[Dict[str, str]] = None,
        initial_acq_funcs: Optional[List[str]] = None,):
        
        super().__init__(parent)
        self.setWindowTitle("Encoder & Acquisition Settings")
        self.setModal(True)
        self._mol_params = set(mol_params or [])
        self._initial_enc_types = dict(initial_enc_types or {})
        self._initial_acq_funcs = initial_acq_funcs or []
        self._type_combos: Dict[str, QComboBox] = {}
        self._encoder_type_map = dict(self._initial_enc_types)  # name -> "T5" / "MORDRED" ...
        self._beta_ucb = 1.2

        self._build_ui()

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
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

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
        lbl_params = QLabel("Molecular Parameters:")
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

        lbl_params = QLabel("Molecular Parameters:")
        lbl_params.setStyleSheet("font-weight:bold;")

        self.params_tree = QTreeWidget()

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


        self.params_tree.setColumnCount(2)
        self.params_tree.setHeaderLabels(["", ""])
        self.params_tree.header().setStretchLastSection(False)
        self.params_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.params_tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.params_tree.header().resizeSection(1, 180)   # example: 180px
        self.params_tree.header().setStyleSheet("border: none;")
        left.addWidget(lbl_params)
        left.addWidget(self.params_tree)

        print(f'INITIAL ENCODER TYPES: {self._initial_enc_types}')
        # Add rows
        self._tree_items = {}

        for col in self._mol_params:
            item = QTreeWidgetItem(self.params_tree)
            item.setText(0, col)  # column name
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)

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

            combo.addItems(self.ENCODER_TYPES)
            prev = self._initial_enc_types.get(col, "T5")
            combo.setCurrentText(prev if prev in self.ENCODER_TYPES else "T5")

            self.params_tree.setItemWidget(item, 1, combo)

            combo.currentTextChanged.connect(lambda txt, n=col: self._on_type_changed(n, txt))

            self._tree_items[col] = (item, combo)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet(f"color:{GRID_COLOR};")

        right = QVBoxLayout()
        lbl_acq_function = QLabel("Acquisition function:")
        lbl_acq_function.setStyleSheet("font-weight:bold;")

        print(f"AVAILABLE ACQUISITION FUNCTIONS: {self._initial_acq_funcs}")
        
        self.acq_combo = QComboBox()
        acq_view = QListView()
        acq_view.setMouseTracking(True)
        self.acq_combo.setView(acq_view)
        self.acq_combo.addItems(self._initial_acq_funcs)

        # Restore previous choice; default to the first entry
        prev_acq = self._initial_acq_funcs[0]
        if prev_acq in self._initial_acq_funcs:
            self.acq_combo.setCurrentText(prev_acq)

        self.acq_combo.setStyleSheet(f"""
            QComboBox {{
                border: 1px solid {GRID_COLOR};
                border-radius: 4px;
                padding: 4px 8px;
                background: #FFFFFF;
                font-size: 12px;
            }}
            QComboBox::drop-down {{
                border: none;
                width: 18px;
                background: {SECONDARY};
            }}
            QComboBox::down-arrow {{
                image: url(:/qt-project.org/styles/commonstyle/images/arrow-down-16.png);
                width: 10px;
                height: 10px;
            }}
            QComboBox QAbstractItemView {{
                border: 1px solid {GRID_COLOR};
                background: #FFFFFF;
                selection-background-color: {SECONDARY_LIGHT};
                outline: none;
            }}
            QComboBox QAbstractItemView::item {{
                padding: 4px 8px;
            }}
            QComboBox QAbstractItemView::item:hover {{
                background: #F0F0F0;
            }}
        """)

        # Numeric validator
        fv = QDoubleValidator(); fv.setNotation(QDoubleValidator.Notation.StandardNotation); fv.setBottom(0.0); fv.setLocale(QLocale.c())

        # Parameter acquisition function (for the moment only available for UCB)
        self.param_container = QWidget()
        hb_param = QHBoxLayout(self.param_container)
        hb_param.setContentsMargins(0, 0, 25, 0)
        hb_param.setSpacing(6)

        param_lbl = QLabel("Beta")
        param_lbl.setStyleSheet(f"color: {DARK_GRAY}; font-size:8pt;")
        self.param_le = QLineEdit(str(1.2))
        self.param_le.setValidator(fv)
        self.param_container.setVisible(False)
        
        hb_param.addWidget(param_lbl)
        hb_param.addWidget(self.param_le, 1)
        
        self.acq_combo.currentTextChanged.connect(self._on_acq_changed)
        self.param_le.editingFinished.connect(self._on_param_changed)

        right.addWidget(lbl_acq_function)
        right.addWidget(self.acq_combo)
        right.addWidget(self.param_container)
        right.addStretch(1)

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

    def _on_accept(self):

        enc_types = {param: combo.currentText() for param, (item, combo) in self._tree_items.items()}

        # --- acquisition function: single selection from the combo ---
        acq_func: str = self.acq_combo.currentText()
        
        if acq_func == 'UCB':
            param_acq_func = {'beta': self._beta_ucb}
        else:
            param_acq_func = {}

        
        self.confirmed.emit(enc_types, acq_func, param_acq_func)
        self.accept()

    def _on_type_changed(self, name, text):

        t = (text or "").lower()
        self._encoder_type_map[name] = t
    
    def _on_acq_changed(self, text: str):
        self.param_container.setVisible(text == 'UCB')
    
    def _on_param_changed(self):
        text = self.param_le.text()
        self._beta_ucb = float(text)

        

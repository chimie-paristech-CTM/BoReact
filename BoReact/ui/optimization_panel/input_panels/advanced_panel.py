# BoReact/ui/bayesian_panel/input_panels/advanced_panel.py
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QGroupBox, QLabel, QPushButton,
    QSpinBox, QHBoxLayout, QComboBox, QListView, QFrame,
    QDialog, QListWidget, QTreeWidget, QHeaderView, QTreeWidgetItem, 
    QMessageBox, QSizePolicy, QLineEdit, QDoubleValidator, QIntValidator, QLocale
)
from BoReact.ui.qt import Signal, Qt
from typing import List, Optional, Dict
from BoReact.ui.optimization_panel.input_panels.utils import AcqFuncClass, TransferLearningClass

DEFAULT_ACQ_FUNCTION_SINGLE_TARGET = 'qLogEI'
DEFAULT_ACQ_FUNCTION_MULTI_TARGET = 'qLogNEHVI'
DEFAULT_ENCODER = 'T5_BASE_CHEM'
ACQ_FUNCTIONS_MULTI: List[str] = ["qLogNEHVI", "qLogNParEGO"]
ACQ_FUNCTIONS_SINGLE: List[str] = ["qLogEI", "UCB"]
ENCODER_TYPES: List[str] = ["MORDRED", "T5_BASE_CHEM", "CHEMBERTA", "CHEMELEON"]    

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
    settingsChanged = Signal(dict)
    selectionConfirmed = Signal(dict)  

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mol_params: List[str] = []
        self._enc_types: Dict[str, str] = {}
        self._acq_func_list: List[str] = []
        self._acq_func: Optional[str] = None
        self._param_acq_func: Dict[str, any] = {}
        
        # Transfer Learning state
        self._tl_mode: str = "None"
        self._tl_value: int = 5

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
            QSpinBox {{ border: 1px solid {GRID_COLOR}; border-radius: 4px; padding: 4px 6px; background: #FFFFFF; font-size: 12px; }}
            QSpinBox::up-button, QSpinBox::down-button {{ width: 16px; border: none; background: {PRIMARY_BEST}; }}
            QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {PRIMARY_LIGHT}; }}
        """)
        row1.addWidget(self.batch_spin)
        vbox.addLayout(row1)

        # Recommender selection
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Recommender:"))
        self.recommender_combo = QComboBox()
        view2 = QListView()
        view2.setMouseTracking(True)
        self.recommender_combo.setView(view2)
        self.recommender_combo.addItems(["Random", "Bayesian", "LHS"])
        self.recommender_combo.currentIndexChanged.connect(self._emit_settings)
        self.recommender_combo.setStyleSheet(f"""
            QComboBox {{ border: 1px solid {GRID_COLOR}; border-radius: 4px; padding: 4px 6px; background: #FFFFFF; font-size: 12px; }}
            QComboBox::drop-down {{ border: none; width: 18px; background: {SECONDARY}; }}
            QComboBox QAbstractItemView {{ border: 1px solid {GRID_COLOR}; background: #FFFFFF; selection-background-color: {SECONDARY}; }}
        """)
        row2.addWidget(self.recommender_combo)
        vbox.addLayout(row2)

        # Advance bottom button
        btn_settings = QPushButton("More")
        btn_settings.setStyleSheet(f"""
            QPushButton {{ padding: 4px 10px; border-radius: 6px; background: {PRIMARY_LIGHT}; font-size: 10px; }}
            QPushButton:hover {{ background: {PRIMARY_BEST}; }}
        """)
        btn_settings.clicked.connect(self._on_setting_map)
        btn_settings.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        btn_settings.setFixedWidth(88)
        btn_settings.setMinimumWidth(0)
        self.btn_settings = btn_settings
        vbox.addWidget(btn_settings)

        # Summary label
        self.summary_lbl = QLabel()
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setVisible(False)
        vbox.addWidget(self.summary_lbl)

        root.addWidget(box)
        root.addStretch(1)

    def _emit_settings(self):
        settings = {
            "batch_size": self.batch_spin.value(),
            "recommender": self.recommender_combo.currentText().lower(),
        }
        self.settingsChanged.emit(settings)

    def get_settings(self) -> dict:

        effective_acq_func = self._acq_func if self._acq_func in self._acq_func_list else (self._acq_func_list[0] if self._acq_func_list else None)
        
        if effective_acq_func:
            acq_function = AcqFuncClass(effective_acq_func, self._param_acq_func)
        else:
            # Ultimate fallback
            acq_function = AcqFuncClass(DEFAULT_ACQ_FUNCTION_SINGLE_TARGET, {})


        #if self._acq_func:
        #    acq_function = AcqFuncClass(self._acq_func, self._param_acq_func)
        #else:
        #    acq_function = AcqFuncClass(self._acq_func_list[0], self._param_acq_func)
        
        if not self._enc_types:
            enc_types = {param: DEFAULT_ENCODER for param in self._mol_params}
            self._enc_types = enc_types
        else:
            enc_types = self._enc_types

        if self._tl_mode:
            transfer_learning = TransferLearningClass(self._tl_mode, self._tl_value)
        else:
            transfer_learning = TransferLearningClass(None, self._tl_value)

        self._update_summary_label()

        return {
            "batch_size": self.batch_spin.value(),
            "recommender": self.recommender_combo.currentText().lower(),
            "enc_types": enc_types,
            "acq_func": acq_function,
            "transfer_learning": transfer_learning,
        }

    def reset(self):
        self.batch_spin.setValue(1)
        self.recommender_combo.setCurrentIndex(1)
        self._tl_mode = "None"
        self._tl_value = 5

    def set_options(self, param_types: Optional[Dict[str, str]] = None, target_names: Optional[List[str]] = None):
        self.set_encoders(param_types)
        self.set_acq_funcs(target_names)

    def set_encoders(self, param_types: Optional[Dict[str, str]] = None):
        self._mol_params = list(param_name for param_name in param_types.keys() if param_types[param_name] == "molecular")
        self._enc_types = {k: v for k, v in self._enc_types.items() if k in self._mol_params}
    
    def set_acq_funcs(self, target_names: Optional[List[str]] = None):
        is_multi = True if len(target_names or []) > 1 else False
        new_list = ACQ_FUNCTIONS_MULTI if is_multi else ACQ_FUNCTIONS_SINGLE

        if self._acq_func_list != new_list:
            self._acq_func_list = new_list
            if self._acq_func not in self._acq_func_list:
                self._acq_func = None
                self._param_acq_func = {}

    def load_settings(self, settings: dict):
        if "batch_size" in settings:
            self.batch_spin.setValue(settings["batch_size"])
        if "recommender" in settings:
            idx = self.recommender_combo.findText(settings["recommender"].capitalize())
            if idx >= 0:
                self.recommender_combo.setCurrentIndex(idx)
        
        enc_types = settings.get("encoder_types") or settings.get("enc_types")
        if enc_types:
            self._enc_types = enc_types
            
        if "acq_func" in settings:
            acq_data = settings["acq_func"]
            if isinstance(acq_data, dict):
                self._acq_func = None
                self._param_acq_func = {}
                for key, value in acq_data.items():
                    if isinstance(value, str) and self._acq_func is None:
                        self._acq_func = value
                    elif isinstance(value, dict):
                        self._param_acq_func = value
                if self._acq_func is None:
                    self._acq_func = acq_data.get("name") or acq_data.get("_name") or str(list(acq_data.values())[0])

        # Load Transfer Learning settings
        if "transfer_learning" in settings:
            tl_data = settings["transfer_learning"]
            if isinstance(tl_data, dict):
                self._tl_mode = None
                self._tl_value = 5
                for key, value in tl_data.items():
                    if isinstance(value, str) and self._tl_mode is None:
                        self._tl_mode = value
                    elif isinstance(value, int):
                        self._tl_value = value
                        

    def _update_summary_label(self):
        enc_summary = ", ".join(f"{p} → {e}" for p, e in self._enc_types.items()) or "—"
        acq_summary = self._acq_func or (self._acq_func_list[0] if self._acq_func_list else "—")
        tl_summary = f"{self._tl_mode}" + (f" (Value: {self._tl_value})" if self._tl_mode == "Two-Phased" else "")
        
        txt = f"<b>Encoders:</b> {enc_summary}<br><b>Acquisition:</b> {acq_summary}<br><b>Transfer Learning:</b> {tl_summary}"
        self.summary_lbl.setText(txt)
        self.summary_lbl.setVisible(True)

    def _on_setting_map(self):
        dlg = _AdvancedSettingDialog(
            parent=self,
            mol_params=self._mol_params,
            initial_enc_types=self._enc_types,
            available_acq_funcs=self._acq_func_list,
            selected_acq_func=self._acq_func,
            selected_param_acq_func=self._param_acq_func,
            selected_tl_mode=self._tl_mode,
            selected_tl_value=self._tl_value,
        )
        dlg.confirmed.connect(self._on_mapping_confirmed)
        dlg.exec()
    
    def _on_mapping_confirmed(self, enc_types: Dict[str, str], acq_func: str, param_acq_function: dict, tl_mode: str, tl_value: int):
        self._enc_types = dict(enc_types or {})
        self._acq_func = acq_func
        self._param_acq_func = param_acq_function
        self._tl_mode = tl_mode
        self._tl_value = tl_value

        self._update_summary_label()

        payload = {
            "enc_types": self._enc_types,
            "acq_func": self._acq_func,
            "transfer_learning": self._tl_mode,
            "transfer_learning_value": self._tl_value,
        }
        self.selectionConfirmed.emit(payload)


# ------------------------------ #
# Modal dialog : encoder + acq-function + transfer learning picker
# ------------------------------ #
class _AdvancedSettingDialog(QDialog):
    confirmed = Signal(dict, str, dict, str, int)  # (enc_types, acq_func, param_acq_func, tl_mode, tl_value)

    def __init__(
        self, 
        parent: QWidget | None = None,
        mol_params: Optional[List[str]] = None,
        initial_enc_types: Optional[Dict[str, str]] = None,
        available_acq_funcs: Optional[List[str]] = None,
        selected_acq_func: Optional[str] = None,
        selected_param_acq_func: Optional[dict] = None,
        selected_tl_mode: str = "None",
        selected_tl_value: int = 5,
    ):
        super().__init__(parent)
        self.setWindowTitle("Advanced Settings")
        self.setModal(True)
        self._mol_params = set(mol_params or [])
        self._initial_enc_types = dict(initial_enc_types or {})
        self._available_acq_funcs = available_acq_funcs or []
        self._selected_acq_func = selected_acq_func
        self._selected_param_acq_func = selected_param_acq_func or {}
        self._beta_ucb = self._selected_param_acq_func.get("beta", 1.2)
        
        # Transfer Learning state
        self._tl_mode = selected_tl_mode if selected_tl_mode in ["None", "Naive", "Two-Phased"] else "None"
        self._tl_value = max(5, int(selected_tl_value)) # Enforce minimum of 5

        self._type_combos: Dict[str, QComboBox] = {}
        self._encoder_type_map = dict(self._initial_enc_types)
        self._tree_items: Dict[str, tuple] = {}

        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet(f"""
            QDialog {{ background: #FFFFFF; }}
            QLabel {{ color: #222; font-size: 12px; }}
            QComboBox {{ padding: 6px 10px; border: 1px solid {GRID_COLOR}; border-radius: 6px; background: #FAFAFA; font-size: 12px; }}
            QComboBox::drop-down {{ border: none; }}
            QComboBox::down-arrow {{ image: url(:/qt-project.org/styles/commonstyle/images/arrow-down-16.png); width: 12px; height: 12px; }}
            QListWidget {{ border: none; font-size: 11px; }}
            QPushButton {{ background-color: {SECONDARY}; border-radius: 6px; padding: 6px 14px; font-weight: bold; color: #000; }}
            QPushButton:hover {{ background-color: {SECONDARY_DARK}; }}
            QScrollBar:vertical {{ border: none; background: #F5F5F5; width: 8px; margin: 0px; border-radius: 4px; }}
            QScrollBar::handle:vertical {{ background: {PRIMARY_LIGHT}; min-height: 30px; border-radius: 4px; }}
            QScrollBar::handle:vertical:hover {{ background: {PRIMARY}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        # Mapping frame
        map_box = QFrame()
        map_box.setObjectName("sectionFrame")
        map_box.setStyleSheet(f"QFrame#sectionFrame {{ border: 1px solid {GRID_COLOR}; border-radius: 8px; background: #FFFFFF; }}")
        mv = QHBoxLayout(map_box)
        mv.setSpacing(20)

        # --- LEFT: Molecular Parameters ---
        left = QVBoxLayout()
        lbl_params = QLabel("Molecular Parameters:")
        lbl_params.setStyleSheet("font-weight:bold;")

        self.params_tree = QTreeWidget()
        self.params_tree.setHeaderHidden(True)
        self.params_tree.setStyleSheet(f"""
            QTreeWidget {{ background: #FFFFFF; border: 0px solid {GRID_COLOR}; border-radius: 6px; font-size: 12px; outline: none; }}
            QHeaderView::section {{ background: #F8F8F8; color: #333; padding: 6px 8px; font-weight: bold; border: none; border-right: 1px solid {SPINE_COLOR}; }}
            QTreeView::item {{ height: 26px; padding: 4px 6px; border: none; }}
            QTreeView::item:hover {{ background: #F5F5F5; border-radius: 4px; }}
            QTreeView::item:selected {{ background: {SECONDARY_LIGHT}; color: #000; border-radius: 4px; }}
            QTreeView::indicator {{ width: 14px; height: 14px; }}
            QTreeView::indicator:unchecked {{ border: 2px solid {SECONDARY}; border-radius: 4px; background: transparent; }}
            QTreeView::indicator:unchecked:hover {{ border-color: {SECONDARY_DARK}; }}
            QTreeView::indicator:checked {{ border: 2px solid {SECONDARY}; background: {SECONDARY}; border-radius: 4px; }}
            QTreeView::indicator:checked:hover {{ background: {SECONDARY_DARK}; border-color: {SECONDARY_DARK}; }}
        """)
        self.params_tree.setColumnCount(2)
        self.params_tree.setHeaderLabels(["", ""])
        self.params_tree.header().setStretchLastSection(False)
        self.params_tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.params_tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.params_tree.header().resizeSection(1, 180)
        
        left.addWidget(lbl_params)
        left.addWidget(self.params_tree)

        for col in self._mol_params:
            item = QTreeWidgetItem(self.params_tree)
            item.setText(0, col)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)

            combo = QComboBox()
            combo.setStyleSheet(f"""
                QComboBox {{ border: none; background: transparent; padding: 2px 6px; font-size: 12px; color: #222; }}
                QComboBox:hover {{ background: #F5F5F5; border-radius: 4px; }}
                QComboBox::drop-down {{ border: none; width: 14px; }}
                QComboBox QAbstractItemView {{ border: 1px solid {GRID_COLOR}; background: white; selection-background-color: {PRIMARY_LIGHT}; outline: none; }}
            """)
            combo.addItems(ENCODER_TYPES)
            prev = self._initial_enc_types.get(col, "T5_BASE_CHEM")
            combo.setCurrentText(prev if prev in ENCODER_TYPES else "T5_BASE_CHEM")
            self.params_tree.setItemWidget(item, 1, combo)
            combo.currentTextChanged.connect(lambda txt, n=col: self._on_type_changed(n, txt))
            self._tree_items[col] = (item, combo)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet(f"color:{GRID_COLOR};")

        # --- RIGHT: Acquisition & Transfer Learning ---
        right = QVBoxLayout()
        
        # Acquisition Function
        lbl_acq_function = QLabel("Acquisition function:")
        lbl_acq_function.setStyleSheet("font-weight:bold;")
        self.acq_combo = QComboBox()
        acq_view = QListView()
        acq_view.setMouseTracking(True)
        self.acq_combo.setView(acq_view)
        self.acq_combo.addItems(self._available_acq_funcs)
        
        if self._selected_acq_func and self._selected_acq_func in self._available_acq_funcs:
            self.acq_combo.setCurrentText(self._selected_acq_func)
        elif self._available_acq_funcs:
            self.acq_combo.setCurrentText(self._available_acq_funcs[0])

        self.acq_combo.setStyleSheet(f"""
            QComboBox {{ border: 1px solid {GRID_COLOR}; border-radius: 4px; padding: 4px 8px; background: #FFFFFF; font-size: 12px; }}
            QComboBox::drop-down {{ border: none; width: 18px; background: {SECONDARY}; }}
            QComboBox QAbstractItemView {{ border: 1px solid {GRID_COLOR}; background: #FFFFFF; selection-background-color: {SECONDARY_LIGHT}; outline: none; }}
        """)

        fv = QDoubleValidator()
        fv.setNotation(QDoubleValidator.Notation.StandardNotation)
        fv.setBottom(0.0)
        fv.setLocale(QLocale.c())

        self.param_container = QWidget()
        hb_param = QHBoxLayout(self.param_container)
        hb_param.setContentsMargins(0, 0, 25, 0)
        hb_param.setSpacing(6)
        param_lbl = QLabel("Beta")
        param_lbl.setStyleSheet(f"color: {DARK_GRAY}; font-size:8pt;")
        self.param_le = QLineEdit(str(self._beta_ucb))
        self.param_le.setValidator(fv)
        self.param_container.setVisible(self.acq_combo.currentText() == 'UCB')
        
        hb_param.addWidget(param_lbl)
        hb_param.addWidget(self.param_le, 1)
        
        self.acq_combo.currentTextChanged.connect(self._on_acq_changed)
        self.param_le.editingFinished.connect(self._on_param_changed)

        right.addWidget(lbl_acq_function)
        right.addWidget(self.acq_combo)
        right.addWidget(self.param_container)

        # --- Transfer Learning Section ---
        lbl_tl = QLabel("Transfer Learning:")
        lbl_tl.setStyleSheet("font-weight:bold; margin-top: 10px;")

        self.tl_combo = QComboBox()
        tl_view = QListView()
        tl_view.setMouseTracking(True)
        self.tl_combo.setView(tl_view)
        self.tl_combo.addItems(["None", "Naive", "Two-Phased"])
        self.tl_combo.setCurrentText(self._tl_mode)
        self.tl_combo.setStyleSheet(f"""
            QComboBox {{ border: 1px solid {GRID_COLOR}; border-radius: 4px; padding: 4px 8px; background: #FFFFFF; font-size: 12px; }}
            QComboBox::drop-down {{ border: none; width: 18px; background: {SECONDARY}; }}
            QComboBox QAbstractItemView {{ border: 1px solid {GRID_COLOR}; background: #FFFFFF; selection-background-color: {SECONDARY_LIGHT}; outline: none; }}
        """)

        # Validator: Minimum value is 5
        tl_validator = QIntValidator(5, 20)

        self.tl_param_container = QWidget()
        hb_tl_param = QHBoxLayout(self.tl_param_container)
        hb_tl_param.setContentsMargins(0, 0, 25, 0)
        hb_tl_param.setSpacing(6)

        tl_param_lbl = QLabel("Value")
        tl_param_lbl.setStyleSheet(f"color: {DARK_GRAY}; font-size:8pt;")
        self.tl_param_le = QLineEdit(str(self._tl_value))
        self.tl_param_le.setValidator(tl_validator)
        self.tl_param_container.setVisible(self._tl_mode == "Two-Phased")
        
        hb_tl_param.addWidget(tl_param_lbl)
        hb_tl_param.addWidget(self.tl_param_le, 1)
        
        self.tl_combo.currentTextChanged.connect(self._on_tl_changed)
        self.tl_param_le.editingFinished.connect(self._on_tl_param_changed)

        right.addWidget(lbl_tl)
        right.addWidget(self.tl_combo)
        right.addWidget(self.tl_param_container)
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
            QPushButton {{ padding: 4px 10px; border: 1px solid {SECONDARY}; border-radius: 6px; background: {SECONDARY_LIGHT}; font-size: 12px; }}
            QPushButton:hover {{ background: #CCFFEE; border: 1px solid {SECONDARY_DARK}; }}
        """)
        self.ok_btn.clicked.connect(self._on_accept)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet(f"""
            QPushButton {{ padding: 4px 10px; border: 1px solid {DARK_GRAY}; border-radius: 6px; background: {GRID_COLOR}; font-size: 12px; }}
            QPushButton:hover {{ background: {GRAY}; border: 1px solid {DARK_GRAY}; }}
        """)
        cancel_btn.clicked.connect(self.reject)

        btn_box.addWidget(cancel_btn)
        btn_box.addWidget(self.ok_btn)
        layout.addLayout(btn_box)

    def _on_accept(self):
        enc_types = {param: combo.currentText() for param, (item, combo) in self._tree_items.items()}
        acq_func: str = self.acq_combo.currentText()
        
        if acq_func == 'UCB':
            param_acq_func = {'beta': self._beta_ucb}
        else:
            param_acq_func = {}
        
        # Ensure TL value is at least 5 if Two-Phased is selected
        final_tl_value = self._tl_value if self._tl_mode == "Two-Phased" else 5
        
        self.confirmed.emit(enc_types, acq_func, param_acq_func, self._tl_mode, final_tl_value)
        self.accept()

    def _on_type_changed(self, name, text):
        self._encoder_type_map[name] = (text or "").lower()
    
    def _on_acq_changed(self, text: str):
        self.param_container.setVisible(text == 'UCB')
    
    def _on_param_changed(self):
        text = self.param_le.text()
        try:
            self._beta_ucb = float(text)
        except ValueError:
            self._beta_ucb = 1.2

    # --- Transfer Learning Handlers ---
    def _on_tl_changed(self, text: str):
        self._tl_mode = text
        self.tl_param_container.setVisible(text == 'Two-Phased')
        if text != 'Two-Phased':
            self._tl_value = 5  # Reset to default if hidden

    def _on_tl_param_changed(self):
        text = self.tl_param_le.text()
        try:
            val = int(text)
            if val >= 5:
                self._tl_value = val
            else:
                self._tl_value = 5
                self.tl_param_le.setText("5")
        except ValueError:
            self._tl_value = 5
            self.tl_param_le.setText("5")
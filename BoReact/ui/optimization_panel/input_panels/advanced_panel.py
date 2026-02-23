# BoReact/ui/bayesian_panel/input_panels/advanced_panel.py
from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QGroupBox, QLabel,
    QSpinBox, QHBoxLayout, QComboBox, QListView
)
from BoReact.ui.qt import Signal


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
    - Objective: maximize or minimize
    """

    settingsChanged = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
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

        # Objective (maximize / minimize)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Objective:"))
        self.obj_combo = QComboBox()
        view = QListView()
        view.setMouseTracking(True)     # enable hover tracking
        self.obj_combo.setView(view)
        self.obj_combo.addItems(["Maximize", "Minimize"])
        self.obj_combo.currentIndexChanged.connect(self._emit_settings)

        self.obj_combo.setStyleSheet(f"""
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

        row2.addWidget(self.obj_combo)

        # Recommender selection (Random / Bayesian / LHS)
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("Recommender:"))

        self.recommender_combo = QComboBox()
        view2 = QListView()
        view2.setMouseTracking(True)
        self.recommender_combo.setView(view2)
        self.recommender_combo.addItems(["Random", "Bayesian", "LHS"])
        self.recommender_combo.currentIndexChanged.connect(self._emit_settings)

        self.recommender_combo.setStyleSheet(self.obj_combo.styleSheet())

        row3.addWidget(self.recommender_combo)
        vbox.addLayout(row3)


        vbox.addLayout(row2)

        root.addWidget(box)
        root.addStretch(1)

    def _emit_settings(self):
        settings = {
            "batch_size": self.batch_spin.value(),
            "objective": self.obj_combo.currentText().lower(),
            "recommender": self.recommender_combo.currentText().lower(),
        }
        self.settingsChanged.emit(settings)


    def get_settings(self) -> dict:
        return {
            "batch_size": self.batch_spin.value(),
            "objective": self.obj_combo.currentText().lower(),
            "recommender": self.recommender_combo.currentText().lower(),
        }

    def reset(self):
        self.batch_spin.setValue(1)
        self.obj_combo.setCurrentIndex(0)
        self.recommender_combo.setCurrentIndex(1)

    # in AdvancedPanel
    def load_settings(self, settings: dict):
        if "batch_size" in settings:
            self.batch_spin.setValue(settings["batch_size"])
        if "objective" in settings:
            idx = self.obj_combo.findText(settings["objective"].capitalize())
            if idx >= 0:
                self.obj_combo.setCurrentIndex(idx)
        if "recommender" in settings:
            idx = self.recommender_combo.findText(settings["recommender"].capitalize())
            if idx >= 0:
                self.recommender_combo.setCurrentIndex(idx)
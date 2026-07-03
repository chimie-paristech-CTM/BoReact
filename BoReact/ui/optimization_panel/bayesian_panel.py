from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QScrollArea, QGroupBox,
    QLabel, QPushButton, QSizePolicy, QMessageBox
)
from BoReact.ui.qt import Qt, QEvent, Signal, QThread
from BoReact.ui.qt import QPixmap

import pandas as pd

from BoReact.utils import resource_path
from BoReact.ui.utils import Spinner, Worker
from BoReact.reactionOptimization.optimizer_main import main
from BoReact.reactionOptimization.dataclasses import OptimizationParameter, ParameterType, recommenderBO
from BoReact.ui.optimization_panel.input_panels.main_input_panel import MainInputPanel
from BoReact.ui.optimization_panel.output_panels.output_panel import OutputPanel

PRIMARY_BEST = "#FF97D7"     # pink highlight for top bar
PRIMARY_LIGHT = "#FFE2F4"    # pink highlight for top bar
PRIMARY_DARK_BEST = "#E36AB7"
SECONDARY = "#00F9CC"        # teal
SECONDARY_LIGHT = "#EDFFFA"
SECONDARY_LIGHT_2 = "#B7FFEB"
SECONDARY_DARK = "#00CAA1"
GRID_COLOR = "#CBD5E1"       # soft slate-300
SPINE_COLOR = "#E5E7EB"      # slate-200
DARK_GRAY = "#666666"        # for secondary text
GRAY = "#E3E3E3"             # for disabled text


class BayesianOptPanel(QWidget):
    """
    Bayesian Optimization main panel.
    Mirrors the layout of AnalysisPanel:
      - Left (scroll): input panels + Run/Reset
      - Right: results panels (charts/cards) with larger space
    For now, everything is placeholder-only; no imports from ui/bayesian_panel/*
    """

    # Signals to plug a backend later (optional but handy)
    runRequested = Signal()

    def __init__(self):
        super().__init__()
        self._build_ui()

    # ──────────────────────────────────────────────────────────────────────
    # UI construction
    # ──────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        # Top-level vertical layout wrapping a horizontal splitter
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # ── Left: inputs in a scroll area (like AnalysisPanel)
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)

        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(36, 12, 12, 12)
        left_layout.setSpacing(12)

        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        left_scroll.setMaximumWidth(360)

        left_scroll.setStyleSheet(f"""
        /* ───────────── Vertical Scrollbar ───────────── */
        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
            margin: 4px 2px 4px 2px;
            border-radius: 4px;
        }}

        QScrollBar::handle:vertical {{
            background: {SECONDARY_LIGHT_2};
            min-height: 20px;
            border-radius: 4px;
        }}

        QScrollBar::handle:vertical:hover {{
            background: {SECONDARY};
        }}

        QScrollBar::handle:vertical:pressed {{
            background: {SECONDARY_DARK};
        }}

        /* remove arrows = modern look */
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {{
            height: 0px;
        }}

        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {{
            background: transparent;
        }}
        """)

        left_widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        left_widget.setMaximumWidth(340)

        # Header (icon + title) similar spirit to AnalysisPanel._make_icon_header
        header = self._make_icon_header("Bayesian Optimization")
        left_layout.addWidget(header)

        # INPUT PLACEHOLDERS 
        self.input_panel = MainInputPanel()
        left_layout.addWidget(self.input_panel)

        # Run / Reset buttons 
        btn_run = QPushButton("Run")
        # Style-specific colors
        btn_template = (
            """
            QPushButton {
            background:#FF5AC0; color:white; border:none;
            border-radius:4px; padding:6px 12px;
            }
            QPushButton:hover {
                background-color: #F989CE;
            }
            """
        )
        btn_run.setStyleSheet(btn_template)

        btn_reset = QPushButton("Reset")
        btn_reset.setStyleSheet("""
            QPushButton {
                background-color: #E5E7EB;   /* light gray */
                color: #111;
                border: 1px solid #D1D5DB;
                border-radius: 4px;
                padding: 4px 10px;
            }
            QPushButton:hover {
                background-color: #D1D5DB;   /* darker gray on hover */
            }
            QPushButton:pressed {
                background-color: #9CA3AF;   /* even darker when pressed */
            }
        """)
        btn_reset.setFixedWidth(100)
        btn_run.setFixedWidth(100)
        btn_run.clicked.connect(self.on_run)
        btn_reset.clicked.connect(self.on_reset)
        left_layout.addWidget(btn_run, alignment=Qt.AlignmentFlag.AlignLeft)
        left_layout.addWidget(btn_reset, alignment=Qt.AlignmentFlag.AlignLeft)
        left_layout.addStretch(1)

        left_scroll.setWidget(left_widget)
        splitter.addWidget(left_scroll)

        # ── Right: results area with splitters (more space)
        self.right_widget = QWidget()
        right_layout = QVBoxLayout(self.right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)

        self.output_panel = OutputPanel()
        right_layout.addWidget(self.output_panel)

        splitter.addWidget(self.right_widget)

        # Give more space to the right (results)
        splitter.setStretchFactor(0, 2)  # left
        splitter.setStretchFactor(1, 5)  # right

        # Loading overlay on the results area (same behavior pattern as AnalysisPanel)
        self._create_loading_overlay()
        self.right_widget.installEventFilter(self)

    # ──────────────────────────────────────────────────────────────────────
    # Header with icon + title (compact)
    # ──────────────────────────────────────────────────────────────────────
    def _make_icon_header(self, title_text: str) -> QWidget:
        w = QWidget()
        hl = QHBoxLayout(w)
        hl.setContentsMargins(0, 20, 0, 5)
        hl.setSpacing(0)

        icon_lbl = QLabel()
        pix = QPixmap(str(resource_path('BoReact', 'ui', 'icons', 'BoReact.png')))
        pix.setDevicePixelRatio(3.2)
        icon_lbl.setPixmap(
            pix.scaled(
                900, 700,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
        )
        icon_lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        hl.addWidget(icon_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        # title_lbl = QLabel(title_text)
        # f = title_lbl.font()
        # f.setPointSize(f.pointSize() + 6)
        # f.setBold(True)
        # title_lbl.setFont(f)
        # hl.addWidget(title_lbl)

        return w

    # ──────────────────────────────────────────────────────────────────────
    # Overlay helpers (same UX pattern as AnalysisPanel)
    # ──────────────────────────────────────────────────────────────────────
    def _create_loading_overlay(self):
        self.overlay = QWidget(self.right_widget)
        self.overlay.setStyleSheet("background-color: rgba(0, 0, 0, 0.2);")
        self.overlay.hide()

        overlay_layout = QVBoxLayout(self.overlay)
        overlay_layout.setContentsMargins(0, 0, 0, 0)
        overlay_layout.setSpacing(8)
        overlay_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.spinner = Spinner(self.overlay)
        overlay_layout.addWidget(self.spinner, alignment=Qt.AlignmentFlag.AlignCenter)

        self.busy_label = QLabel("Running Bayesian Optimization...", self.overlay)
        self.busy_label.setStyleSheet(
            "color: black; font-weight: bold; font-size: 13pt; background-color: transparent;"
        )
        overlay_layout.addWidget(self.busy_label, alignment=Qt.AlignmentFlag.AlignCenter)

        self._resize_overlay()

    def eventFilter(self, obj, event):
        if obj is self.right_widget and event.type() == QEvent.Type.Resize:
            self._resize_overlay()
        return super().eventFilter(obj, event)

    def _resize_overlay(self):
        self.overlay.setGeometry(self.right_widget.rect())
        self.overlay.raise_()

    def _show_overlay(self):
        self.spinner.start()
        self.overlay.show()

    def _hide_overlay(self):
        self.spinner.stop()
        self.overlay.hide()

    # ──────────────────────────────────────────────────────────────────────
    # Button handlers (placeholder behavior)
    # ──────────────────────────────────────────────────────────────────────
    def on_run(self):
        """
        Run BO once:
        - Pull inputs from the left panel
        - Build {param: (min, max, step)} dict
        - Call bo_main(...) to compute all datasets
        - Store results for later plots and update a tiny summary
        """
        self.output_panel.reset()

        # 1) Grab inputs from the left panel
        cfg = self.input_panel.selected_excel_config()   # {'file_path','param_columns','target_columns', 'dataframe'}
        space_dict = self.input_panel.selected_param_space()
        advanced_cfg = self.input_panel.selected_advanced()  # {'batch_size': int, 'objective': str, 'acq_func' : str, 'enc_types' : Dict[str, str]}
        target_objectives = self.input_panel.selected_targets_objectives()  # {'targets': {target_name: {"objective": "maximize"/"minimize"}}}
        
        print('RUN EXCEL CONFIG:', cfg)

        if not cfg or not cfg.get("file_path") or not cfg.get("target_columns") or not space_dict:
            QMessageBox.warning(self, "Missing inputs",
                                "Please select an Excel file, a target column, and set valid bounds/steps.")
            return

        target_name = cfg["target_columns"]

        encoder_map = advanced_cfg.get("enc_types")
        acq_func = advanced_cfg.get("acq_func")
        batch_size = advanced_cfg.get("batch_size", 1)
        recommender = self.parse_recommender(advanced_cfg.get("recommender", "bayesian"))

        self.experimental_data = cfg["file_path"]
        df_in = pd.read_excel(self.experimental_data) # Input dataframe
        df_in = df_in[target_name].dropna().reset_index(drop=True) # Remove empty rows


        # Convert nested dict → (min, max, step) tuples expected by BayesianOptimizer
        discrete_params_dict = space_dict.get('discrete', {})
        parameter_optimization = [OptimizationParameter(param_name=p, param_type=ParameterType.DISCRETE, values=[v["min"], v["max"], v["step"]])  \
                                  for p, v in discrete_params_dict.items()]
        
        # Convert nested categorical values
        cat_params_dict = space_dict.get('categorical', {})
        parameter_optimization_cat = [OptimizationParameter(param_name=p, param_type=ParameterType.CATEGORICAL, values=[val for (val,act) in v],  \
                                                            active=[val for (val,act) in v if act])
                                    for p, v in cat_params_dict.items()]
        
        parameter_optimization.extend(parameter_optimization_cat)
        
        # Convert nested molecular values
        mol_params_dict = space_dict.get('molecular', {})
        parameter_optimization_mol = [OptimizationParameter(param_name=p, param_type=ParameterType.MOLECULAR, values=[val for (val,act) in v],  \
                                                            active=[val for (val,act) in v if act], encoder=encoder_map[p])
                                    for p, v in mol_params_dict.items()]
        
        parameter_optimization.extend(parameter_optimization_mol)

        # -------------------------------------------------------------
        # ERROR: No target values available and Bayesian recommender is selected
        # -------------------------------------------------------------
        if recommender == recommenderBO.BAYESIAN and len(df_in) == 0:
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Critical)
            msg.setWindowTitle("No Target Values Found")

            msg.setText(
                "<span style='font-size:11pt; color:#333;'>"
                "Bayesian Optimization requires at least one completed experiment.<br><br>"
                "Currently, there are <b>0 usable rows</b> for the target column.<br>"
                "Please run at least a few Random or LHS experiments first."
                "</span>"
            )

            # One OK-button only
            msg.setStandardButtons(QMessageBox.StandardButton.Ok)
            ok_btn = msg.button(QMessageBox.StandardButton.Ok)
            ok_btn.setText("OK")

            # Styled using your color palette
            msg.setStyleSheet(f"""
                QMessageBox {{
                    background-color: white;
                }}

                QLabel {{
                    font-size: 11pt;
                    color: #333333;
                }}

                QPushButton {{
                    background-color: {SECONDARY_LIGHT};
                    border: 1px solid {SECONDARY_DARK};
                    border-radius: 5px;
                    padding: 4px 10px;
                    min-width: 70px;
                    color: #333;
                    font-size: 9pt;
                }}

                QPushButton:hover {{
                    background-color: {SECONDARY};
                    border: 1px solid {SECONDARY_DARK};
                    color: black;
                }}

                QPushButton:pressed {{
                    background-color: {SECONDARY_DARK};
                    color: white;
                }}
            """)

            result = msg.exec()
            if result == QMessageBox.StandardButton.Ok:
                return

        # -------------------------------------------------------------
        # WARNING: Not enough experiments for Bayesian recommender
        # condition = (#rows < 2 × #parameters) AND recommender == BAYESIAN
        # -------------------------------------------------------------
        n_rows = len(df_in)
        n_params = len(parameter_optimization)  # includes discrete, categorical & molecular (as you constructed)

        if recommender == recommenderBO.BAYESIAN and n_rows < max(2 * n_params, 4):
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Warning)
            msg.setWindowTitle("Insufficient Data for Bayesian Optimization")

            msg.setText(
                "<span style='font-size:11pt; color:#333;'>"
                "There are not enough experiments to properly inform the Bayesian model.<br><br>"
                f"Found <b>{n_rows}</b> experiments but <b>~{2*n_params}</b> are recommended.<br>"
                "It is suggested to switch to <b>Random</b> or <b>LHS</b> recommendations first.<br><br>"
                "Do you want to continue anyway?"
                "</span>"
            )

            msg.setStandardButtons(QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok)

            btn_ok = msg.button(QMessageBox.StandardButton.Ok)
            btn_cancel = msg.button(QMessageBox.StandardButton.Cancel)

            btn_ok.setText("Continue")
            btn_cancel.setText("Cancel")

            # ─────────────────────────────────────────────
            # Apply minimalistic modern styling
            # ─────────────────────────────────────────────
            msg.setStyleSheet(f"""
                QMessageBox {{
                    background-color: white;
                }}

                QLabel {{
                    font-size: 11pt;
                    color: #333333;
                }}

                QPushButton {{
                    background-color: {SECONDARY_LIGHT};
                    border: 1px solid {SECONDARY_DARK};
                    border-radius: 5px;
                    padding: 4px 10px;
                    min-width: 70px;
                    color: #333;
                    font-size: 9pt;
                }}

                QPushButton:hover {{
                    background-color: {SECONDARY};
                    border: 1px solid {SECONDARY_DARK};
                    color: black;
                }}

                QPushButton:pressed {{
                    background-color: {SECONDARY_DARK};
                    color: white;
                }}
            """)

            result = msg.exec()
            if result == QMessageBox.StandardButton.Cancel:
                return


        # 2) Call your main bayesian Optimization
        if cfg.get("file_path"):
            self.input_panel.save_current_settings(cfg["file_path"])

        self._show_overlay()
        # Prepare worker
        self.thread = QThread(self)
        self.worker = Worker(
            fn=main,
            kwargs=dict(
                experimental_data= self.experimental_data,
                parameter_optimization=parameter_optimization,
                batch_size=batch_size,
                recommender_type=recommender,
                target_objectives=target_objectives,
                acquisition_function=acq_func
            )
        )
        self.worker.moveToThread(self.thread)

        # Connect signals
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.error.connect(self._on_worker_error)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)

        self.thread.start()


    def on_reset(self):
        """
        Placeholder reset:
        - Hide results containers
        - Emit reset signal
        """
        self.output_panel.reset()


    def _on_worker_finished(self, results):
        self._hide_overlay()
        try:
            self.output_panel.run(results,  self.experimental_data)
        except Exception as e:
            QMessageBox.critical(self, "Result display error", str(e))


    def _on_worker_error(self, e):
        self._hide_overlay()
        import traceback
        import sys
        # Format full traceback with file and line numbers
        exc_type, exc_value, exc_tb = sys.exc_info()
        tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))

        # Show error + traceback in the message box
        QMessageBox.critical(
            self,
            "Bayesian Optimization error",
            f"{str(e)}\n\nTraceback:\n{tb_str}"
        )

    def parse_recommender(self, name: str) -> recommenderBO:
        name = name.strip().lower()
        if name == "random":
            return recommenderBO.RANDOM
        if name == "bayesian":
            return recommenderBO.BAYESIAN
        if name == "lhs":
            return recommenderBO.LHS
        # default fallback
        return recommenderBO.BAYESIAN
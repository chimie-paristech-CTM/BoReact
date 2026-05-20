from __future__ import annotations
from typing import Dict, List, Optional, Tuple

from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QSizePolicy,
)
from BoReact.ui.qt import Qt

# Real convergence chart
from BoReact.ui.optimization_panel.output_panels.convergence import ConvergenceResult
from BoReact.ui.optimization_panel.output_panels.acquistion import Acquisition1D
from BoReact.ui.optimization_panel.output_panels.var_importance import VarImportance
from BoReact.ui.optimization_panel.output_panels.projection import Projection2D
from BoReact.ui.optimization_panel.output_panels.recommendation import RecommendationPanel

class OutputPanel(QWidget):
    """
    All Bayesian Optimization result visuals in one place.

    Public API:
      - run(results: dict)  -> populate visuals
      - reset()             -> clear visuals

    Expects the dict returned by your bo main(...), with keys:
      'convergence', 'acquisition_1d', 'posterior_1d', 'acquisition_2d',
      'importance', 'coverage', 'next_recommendation', 'meta'
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._results: Dict[str, object] = {}
        self._target_name: str = "Target"
        self._build_ui()

    # ───────────────────────── UI ───────────────────────── #
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 20, 25)
        root.setSpacing(12)

        # Top row: Convergence | Acquisition
        top_split = QSplitter(Qt.Orientation.Horizontal)
        
        # Convergence (real widget)
        self.conv_widget = ConvergenceResult(self)
        self.conv_widget.setStyleSheet("background:#FFFFFF;")  # optional: enforce white
        top_split.addWidget(self.conv_widget)

        # Acquisition 
        self.acq_widget = Acquisition1D(self)
        top_split.addWidget(self.acq_widget)
        
        top_split.setContentsMargins(0, 0, 0, 10)
        top_split.setStretchFactor(0, 1)
        top_split.setStretchFactor(1, 1)
        root.addWidget(top_split, stretch=3)

        # Bottom row: Importance | Coverage
        bot_split = QSplitter(Qt.Orientation.Horizontal)

        # Importance 
        self.imp_widget = VarImportance(self)
        bot_split.addWidget(self.imp_widget)

        # Coverage (placeholder summary)
        self.cov_widget = Projection2D(self)
        bot_split.addWidget(self.cov_widget)

        bot_split.setStretchFactor(0, 3)
        bot_split.setStretchFactor(1, 4)
        root.addWidget(bot_split, stretch=3)

        # Recommendation card (full width)
        self.rec_box = RecommendationPanel(self)
        self.rec_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root.addWidget(self.rec_box, stretch=2)

        # Hide everything initially
        for w in (self.conv_widget, self.acq_widget, self.imp_widget, self.cov_widget, self.rec_box):
            w.setVisible(False)


    # ─────────────────────── Public API ─────────────────── #
    def run(self, results: Dict[str, object], experimental_data: Optional[str] = None):
        """
        Populate all visuals from the bo results dict.
        """
        self._results = results or {}
        meta = self._results.get("meta", {}) or {}
        self._target_name = meta.get("target", "Target")
        self._historical_data_df = meta.get("historical_data", None)

        # Show widgets now
        self.conv_widget.setVisible(True)
        self.acq_widget.setVisible(True)
        self.imp_widget.setVisible(True)
        self.cov_widget.setVisible(True)
        self.rec_box.setVisible(True)

        # 1) Convergence
        conv = self._results.get("convergence", {}) or {}
        objective = self._results.get("objective", None)
        self.conv_widget.set_data(conv, target_name=self._target_name, historical_data_df=self._historical_data_df, objective=objective)
        print('Convergence Panel done')

        # 2) Acquisition summaries (keep it textual for now)
        self.acq_widget.run(results)
        print('Acquisition Panel done')

        # 3) Importance summary
        self.imp_widget.run(results)
        print('Importance Panel done')

        # 4) Coverage summary
        self.cov_widget.run(results)
        print('Coverage Panel done')

        # 5) Recommendation
        self.rec_box.run(results, experimental_data=experimental_data)
        print('Recommendation Panel done')

    def reset(self):
        """
        Clear visuals and set placeholders again.
        """
        self._results = {}
        self._target_name = "Target"

        # Reset real chart
        self.conv_widget.reset()
        self.acq_widget.reset()
        self.imp_widget.reset()
        self.cov_widget.reset()
        self.rec_box.reset()

        # Hide everything again
        for w in (self.conv_widget, self.acq_widget, self.imp_widget, self.cov_widget, self.rec_box):
            w.setVisible(False)

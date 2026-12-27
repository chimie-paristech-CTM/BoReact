import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd
from PySide6.QtWidgets import QApplication

from BoReact.reactionOptimization.BayesianOptimizer import BayesianOptimizer
from BoReact.ui.optimization_panel.output_panels.acquistion import Acquisition1D
from BoReact.ui.optimization_panel.output_panels.convergence import ConvergenceResult
from BoReact.ui.optimization_panel.output_panels.projection import Projection2D


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["dashboard", "-platform", "offscreen"])

    def setUp(self):
        self.bo = object.__new__(BayesianOptimizer)
        self.bo.target_objectives = {"Yield": "maximize", "Cost": "minimize"}
        self.bo.target_names = list(self.bo.target_objectives)
        self.bo.opt_params = ["Temp"]
        self.bo.experimental_opt_df = pd.DataFrame({
            "Temp": [30, 40, 50, 60, 70],
            "Yield": [99, 80, None, 70, 0],
            "Cost": [None, 5, 1, 6, None],
        })

    def test_pareto_and_hover(self):
        bo = self.bo
        chart = ConvergenceResult()
        self.addCleanup(chart.close)
        front = bo.get_pareto_front()
        self.assertEqual(front["iter"], [2, 4])
        self.assertEqual(front["target_1"], [80])
        chart.set_data(front, bo.target_names, bo.experimental_opt_df, bo.target_objectives)
        self.assertIn("3 partial", chart.stats_lbl.toolTip())
        with patch.object(chart._scatter, "contains", return_value=(True, {"ind": [1]})):
            chart._on_hover_pareto(SimpleNamespace(inaxes=chart.ax, xdata=70, ydata=6))
        self.assertIn("Temp=60", chart._hover_annot.get_text())
        bo.experimental_opt_df.loc[[1, 3], "Cost"] = None
        chart.set_data(bo.get_pareto_front(), bo.target_names, bo.experimental_opt_df, bo.target_objectives)
        self.assertIn("No experiments", chart.ax.texts[0].get_text())

    def test_projection_numbering(self):
        chart = Projection2D()
        self.addCleanup(chart.close)
        bo = self.bo
        coverage = {name: dict(x=list(range(6)), y=list(range(6)), history_count=5,
                              c=bo.experimental_opt_df[name].tolist() + [None])
                    for name in bo.target_names}
        chart.run(dict(coverage=coverage, meta=dict(target=bo.target_names), objective=bo.target_objectives))
        for name, numbers in [("Yield", ["1", "2", "4", "5"]), ("Cost", ["2", "3", "4"])]:
            chart.target_combo.setCurrentText(name)
            labels = [t.get_text() for t in chart.ax.texts if t.get_text()]
            self.assertEqual(labels, numbers + ["r$_1$"])

    @patch("BoReact.reactionOptimization.BayesianOptimizer.SHAPInsight.from_campaign")
    def test_importance_uses_measured_settings(self, insight):
        self.bo.campaign = object()
        explain = insight.return_value.explain_target
        explain.return_value.values = [[1], [-3], [2]]
        self.assertEqual(self.bo.get_importance(target_name="Cost", index=1), {"Temp": 2})
        self.assertEqual(explain.call_args.args[1]["Temp"].tolist(), [40, 50, 60])
        self.assertTrue(self.bo.has_model_data)
        self.bo.experimental_opt_df["Cost"] = None
        self.assertFalse(self.bo.has_model_data)

    def test_unavailable_plots(self):
        chart = Projection2D()
        self.addCleanup(chart.close)
        chart.run(dict(coverage={"Yield": dict(x=[], y=[], c=[], history_count=5)},
                       meta=dict(target=["Yield"])))
        self.assertIn("2D map", chart.ax.texts[0].get_text())
        heatmap = Acquisition1D()
        self.addCleanup(heatmap.close)
        heatmap.run(dict(meta=dict(num_params=["Temp"]), acquisition_message="Need a complete row"))
        self.assertEqual(heatmap.ax.texts[0].get_text(), "Need a complete row")

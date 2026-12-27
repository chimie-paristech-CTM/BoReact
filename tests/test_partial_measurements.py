import tempfile
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from BoReact.reactionOptimization.BayesianOptimizer import BayesianOptimizer
from BoReact.reactionOptimization.dataclasses import OptimizationParameter, ParameterType
from BoReact.ui.optimization_panel import bayesian_panel as ui


class MeasurementTests(unittest.TestCase):
    def test_excel_measurements_reach_campaign(self):
        data = pd.DataFrame({
            "Temp": [30, 40, 50, 60, None],
            "Yield": [85, 0, None, None, 90],
            "ee": [92, None, 95, None, 80],
        })
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "measurements.xlsx"
            data.to_excel(path, index=False)
            for targets, acquisition, rows in [
                (["Yield", "ee"], "qLogNEHVI", 3),
                (["Yield"], "qLogEI", 2),
            ]:
                with self.subTest(targets=targets):
                    optimizer = BayesianOptimizer(
                        [OptimizationParameter("Temp", ParameterType.DISCRETE, [30, 60, 10])],
                        experimental_data=path,
                        target_objectives=dict.fromkeys(targets, "maximize"),
                        acquisition_function=SimpleNamespace(name=acquisition, param={}),
                    )
                    columns = ["Temp", *targets]
                    expected = data[columns].head(rows)
                    for actual in (optimizer.experimental_opt_df, optimizer.campaign.measurements):
                        pd.testing.assert_frame_equal(actual[columns], expected, check_dtype=False)


class RunValidationTests(unittest.TestCase):
    def setUp(self):
        self.panel = Mock()
        self.panel.parse_recommender = ui.BayesianOptPanel.parse_recommender.__get__(self.panel)
        inputs = self.panel.input_panel
        inputs.selected_excel_config.return_value = dict(file_path="test.xlsx", target_columns=["Yield", "ee"])
        inputs.selected_param_space.return_value = {"discrete": {"Temp": dict(min=30, max=60, step=1)}}
        self.settings = dict(recommender="bayesian", acq_func=SimpleNamespace(name="qLogNEHVI"))
        inputs.selected_advanced.return_value = self.settings
        self.box = self.enterContext(patch.object(ui, "QMessageBox"))
        self.enterContext(patch.object(ui, "Worker"))
        self.enterContext(patch.object(ui, "QThread"))
        self.read = self.enterContext(patch.object(ui.pd, "read_excel"))
        self.data = pd.DataFrame({"Temp": range(30, 38), "Yield": [0, None]*4, "ee": [None, 92]*4})
        self.read.return_value = self.data

    def run_panel(self):
        ui.BayesianOptPanel.on_run(self.panel)

    def test_disjoint_targets(self):
        self.run_panel()
        self.assertIn("qLogNParEGO", self.box.warning.call_args.args[2])
        self.panel.output_panel.reset.assert_not_called()
        self.box.reset_mock()
        self.settings["acq_func"].name = "qLogNParEGO"
        self.run_panel()
        self.box.warning.assert_not_called()
        self.box.assert_not_called()
        self.panel.thread.start.assert_called_once()

    def test_missing_target_and_initial_designs(self):
        self.data.loc[self.data.ee.notna(), "Temp"] = None
        self.run_panel()
        self.assertIn("<b>ee</b>", self.box.warning.call_args.args[2])
        self.panel._show_overlay.assert_not_called()
        self.box.reset_mock()
        for method in ("random", "lhs"):
            self.settings["recommender"] = method
            self.run_panel()
        self.assertEqual(self.panel.thread.start.call_count, 2)
        self.box.warning.assert_not_called()
        self.box.assert_not_called()

    def test_combined_warning_and_cancel(self):
        self.settings["transfer_learning"] = SimpleNamespace(name="Two-Phased", param=5)
        self.data["campaign_role"] = ["source", "source"] + ["target"]*6
        self.data.loc[0, "ee"] = 88
        self.data.loc[[5, 7], "ee"] = None
        self.box.return_value.exec.return_value = self.box.StandardButton.Cancel
        self.run_panel()
        self.box.return_value.exec.assert_called_once()
        message = self.box.return_value.setText.call_args.args[0]
        self.assertIn("You have 4", message)
        self.assertIn("all 6 usable", message)
        self.assertIn("<b>ee</b> &mdash; 3", message)
        self.assertNotIn("Yield", message)
        self.panel.output_panel.reset.assert_not_called()
        self.panel._show_overlay.assert_not_called()

    def test_continue_with_one_complete_row(self):
        self.data.loc[0, "ee"] = 88
        self.data.loc[[5, 7], "ee"] = None
        self.box.return_value.exec.return_value = self.box.StandardButton.Ok
        self.run_panel()
        self.box.return_value.exec.assert_called_once()
        self.panel.thread.start.assert_called_once()

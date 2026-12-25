import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QCheckBox, QFileDialog, QPushButton

from BoReact.utils import model_cache_dir
from BoReact.ui.optimization_panel.input_panels import utils
from BoReact.ui.optimization_panel.input_panels.main_input_panel import MainInputPanel


class StorageTests(unittest.TestCase):
    def test_user_paths(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Path, "home", return_value=home))
        local = home / "AppData/Local"
        self.enterContext(patch.dict("os.environ", LOCALAPPDATA=str(local)))
        for platform, data, cache in (
            ("win32", local, local),
            ("darwin", home / "Library/Application Support", home / "Library/Caches"),
        ):
            with self.subTest(platform=platform), patch("sys.platform", platform):
                settings = utils.get_cache_path()
                self.assertEqual(settings, data / "BoReact/BayesianOptimization/settings_cache.json")
                self.assertTrue(settings.parent.is_dir())
                self.assertEqual(model_cache_dir(), cache / "BoReact/from_pretrained")


class CacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["tests", "-platform", "offscreen"])

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Path, "home", return_value=self.tmp))
        self.enterContext(patch.dict("os.environ", LOCALAPPDATA=str(self.tmp)))
        self.path = self.tmp / "input.xlsx"
        self.data = pd.DataFrame({"Mol": ["CC", "CO"], "Group": ["A", "B"],
                                  "Temp": [10, 20], "Yield": [3, 5]})
        self.data.to_excel(self.path, index=False)
        self.panel = MainInputPanel()
        self.addCleanup(self.panel.deleteLater)
        self.open_file(self.path)

    def open_file(self, path):
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            self.panel._excel._on_browse()

    def test_preview_and_edits_without_run(self):
        panel = self.panel
        types = {"Mol": "Molecular", "Group": "Categorical", "Temp": "Discrete"}
        observed = {}

        def preview():
            dialog = self.app.activeModalWidget()
            for name, kind in types.items():
                item, combo = dialog._tree_items[name]
                observed[name] = combo.currentText()
                item.setCheckState(0, Qt.CheckState.Checked)
                combo.setCurrentText(kind)
            dialog._tree_items_targets["Yield"].setCheckState(0, Qt.CheckState.Checked)
            dialog.ok_btn.click()

        QTimer.singleShot(0, preview)
        panel._excel.btn_map.click()
        panel._params._rows["Temp"][1].setValue(45)
        panel._targets._rows["Yield"].setCurrentText("Minimize")
        panel._advanced.recommender_combo.setCurrentText("LHS")
        panel._advanced._on_mapping_confirmed({"Mol": "MORDRED"}, "UCB", {"beta": 2}, "Two-Phased", 8)
        edit = panel._params._cat_rows["Group"]["add_edit"]
        edit.setText("custom")
        edit.returnPressed.emit()
        panel._params._mol_rows["Mol"]["container"].findChild(QCheckBox).setChecked(False)
        self.assertEqual(utils.load_cache()[utils.file_key(str(self.path))]["parameter_types"]["Mol"], "molecular")

        self.data.loc[2] = ["CN", "C", 30, 7]
        self.data.to_excel(self.path, index=False)
        self.open_file(self.path)
        self.assertEqual(panel.selected_targets_objectives(), {"Yield": "minimize"})
        advanced = panel.selected_advanced()
        self.assertEqual(advanced["recommender"], "lhs")
        self.assertEqual(advanced["enc_types"], {"Mol": "MORDRED"})
        self.assertEqual(advanced["acq_func"], utils.AcqFuncClass("UCB", {"beta": 2}))
        self.assertEqual(advanced["transfer_learning"], utils.TransferLearningClass("Two-Phased", 8))
        QTimer.singleShot(0, preview)
        panel._excel.btn_map.click()
        self.assertEqual(observed, types)
        space = panel.selected_param_space()
        self.assertEqual(space["discrete"]["Temp"]["max"], 45)
        self.assertEqual(space["molecular"]["Mol"], [("CC", False), ("CO", True), ("CN", True)])
        self.assertEqual(space["categorical"]["Group"], [("A", True), ("B", True), ("custom", True), ("C", True)])

    def test_legacy_cache_and_switch(self):
        utils.update_cache(str(self.path), {
            "param_columns": ["Temp", "removed"], "targets_objectives": {"Yield": "minimize"},
            "param_space": {"discrete": {"Temp": {"min": 0, "max": 80, "step": 5}}},
            "batch_size": 4,
        })
        self.open_file(self.path)
        self.assertEqual(self.panel.selected_excel_config()["target_columns"], ["Yield"])
        self.assertEqual(self.panel.selected_excel_config()["param_columns"], ["Temp"])
        self.assertEqual(self.panel.selected_param_space()["discrete"]["Temp"]["max"], 80)
        other = self.tmp / "other.xlsx"
        self.data.to_excel(other, index=False)
        self.open_file(other)
        self.assertFalse(self.panel.has_valid_excel_selection())
        self.assertEqual(self.panel.selected_advanced()["batch_size"], 1)
        self.panel._excel._on_mapping_confirmed(["Temp"], ["Yield"], {"Temp": "discrete"})
        self.assertEqual(self.panel.selected_param_space()["discrete"]["Temp"]["max"], 20)
        self.open_file(self.path)
        self.assertEqual(self.panel.selected_advanced()["batch_size"], 4)

    def test_molecular_only_and_changed_type(self):
        confirm = self.panel._excel._on_mapping_confirmed
        confirm(["Mol"], ["Yield"], {"Mol": "molecular"})
        self.open_file(self.path)
        self.assertTrue(self.panel._params.has_valid_space())
        self.assertEqual(self.panel.selected_advanced()["enc_types"], {"Mol": "T5CHEM"})
        confirm(["Mol"], ["Yield"], {"Mol": "categorical"})
        self.open_file(self.path)
        self.assertEqual(self.panel.selected_advanced()["enc_types"], {})
        self.assertEqual(self.panel.selected_param_space()["molecular"], {})
        self.assertIn("Mol", self.panel.selected_param_space()["categorical"])

    def test_cache_recovery(self):
        path = utils.get_cache_path()
        path.write_text("{broken")
        with self.assertLogs(level="WARNING"):
            utils.update_cache(str(self.path), {"batch_size": 2})
        self.assertEqual(next(path.parent.glob("*.corrupt")).read_text(), "{broken")
        original = path.read_bytes()
        with patch.object(Path, "replace", side_effect=OSError), self.assertLogs(level="ERROR"):
            utils.update_cache(str(self.path), {"batch_size": 3})
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse(list(path.parent.glob("*.tmp")))

    def test_removed_value_and_new_workbook_value(self):
        self.panel._excel._on_mapping_confirmed(["Group"], ["Yield"], {"Group": "categorical"})
        groups = self.panel._params._cat_rows
        groups["Group"]["content_layout"].itemAt(0).widget().findChild(QPushButton).click()
        self.data.loc[2] = ["CN", "C", 30, 7]
        self.data.to_excel(self.path, index=False)
        self.open_file(self.path)
        self.assertEqual(self.panel.selected_param_space()["categorical"]["Group"], [("B", True), ("C", True)])
        edit = groups["Group"]["add_edit"]
        edit.setText("A")
        edit.returnPressed.emit()
        self.open_file(self.path)
        self.assertIn(("A", True), self.panel.selected_param_space()["categorical"]["Group"])

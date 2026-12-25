"""Exercise the real Qt window and Bayesian optimizer against bundled workbooks."""
import gc
import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from BoReact.ui.main_window import QApplication, MainWindow
import numpy as np
import torch
from openpyxl import load_workbook
from PySide6.QtCore import Qt, QTimer, QEventLoop
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMessageBox, QPushButton

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
FABIAN = {"Puissance": (2, 14, 3), "Ql": (.01, .31, .10),
          "Qg": (3, 21, 6), "Temp": (0, 60, 20)}
SYNTHETIC = {f"Param_{i}": (0, 10, 2) if i <= 2 else (0, 5, 1) for i in range(1, 5)}
PRODUCTION = {"Production": "maximize"}
ENERGY = {"Energy": "minimize"}


def click(button):
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)


class OptimizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["tests", "-platform", "offscreen"])
        torch.set_num_threads(1)

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Path, "home", return_value=self.tmp))
        self.enterContext(patch.dict("os.environ", LOCALAPPDATA=str(self.tmp)))
        self.errors = []
        self.timer = QTimer()
        self.timer.timeout.connect(self.check_dialog)
        self.timer.start(50)
        self.addCleanup(self.timer.stop)

    def check_dialog(self):
        box = self.app.activeModalWidget()
        if isinstance(box, QMessageBox):
            self.errors.append(f"{box.windowTitle()} {box.text()} {box.informativeText()}")
            box.reject()

    def production_file(self):
        book = load_workbook(DATA / "fabian_opt45.xlsx")
        sheet = book.active
        self.assertEqual(sheet.max_row, 34)
        for row in (33, 34):
            self.assertEqual([c.column for c in sheet[row] if c.value is None], [4, 5])
        sheet.delete_rows(33, 2)
        path = self.tmp / "fabian_opt45.xlsx"
        book.save(path)
        return path

    def optimize(self, path, objectives, batch, grid=FABIAN, reopen=False):
        window = MainWindow()
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        window.resize(1600, 1000)
        window.show()
        panel = window.bayes_panel
        inputs = panel.input_panel

        def button(text):
            return next(b for b in panel.findChildren(QPushButton) if b.text().startswith(text))

        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            click(button("Browse"))
        self.assertFalse(self.errors, self.errors)
        if not reopen:
            def map_columns():
                dialog = self.app.activeModalWidget()
                try:
                    for name in grid:
                        item, combo = dialog._tree_items[name]
                        combo.setCurrentText("Discrete")
                        item.setCheckState(0, Qt.CheckState.Checked)
                    for name in objectives:
                        dialog._tree_items_targets[name].setCheckState(0, Qt.CheckState.Checked)
                    click(dialog.ok_btn)
                except Exception as exc:
                    self.errors.append(str(exc))
                finally:
                    if dialog and dialog.isVisible():
                        dialog.reject()

            QTimer.singleShot(0, map_columns)
            click(inputs._excel.btn_map)
            self.assertFalse(self.errors, self.errors)
            for name, bounds in grid.items():
                for spin, value in zip(inputs._params._rows[name], bounds, strict=True):
                    spin.setValue(value)
            for name, direction in objectives.items():
                inputs._targets._rows[name].setCurrentText(direction.capitalize())
            inputs._advanced.recommender_combo.setCurrentText("Bayesian")
            inputs._advanced.batch_spin.setValue(batch)

        cfg = inputs.selected_excel_config()
        self.assertEqual(cfg["file_path"], str(path))
        self.assertEqual(cfg["target_columns"], list(objectives))
        self.assertEqual(cfg["param_columns"], list(grid))
        self.assertEqual(cfg["param_types_config"], dict.fromkeys(grid, "discrete"))
        self.assertEqual(inputs.selected_targets_objectives(), objectives)
        self.assertEqual(inputs.selected_param_space()["discrete"], {
            name: dict(zip(("min", "max", "step"), bounds)) for name, bounds in grid.items()
        })
        settings = inputs.selected_advanced()
        self.assertEqual(settings["batch_size"], batch)
        self.assertEqual(settings["recommender"], "bayesian")
        self.assertEqual(settings["acq_func"].name, "qLogEI" if len(objectives) == 1 else "qLogNEHVI")
        self.assertEqual(settings["transfer_learning"].name, "None")
        self.assertEqual(settings["enc_types"], {})
        # Collect old Qt widgets on the GUI thread before starting the worker.
        gc.collect()
        random.seed(42)
        np.random.seed(42)
        torch.manual_seed(42)
        click(button("Run"))
        self.assertFalse(self.errors, self.errors)
        thread = panel.thread
        loop = QEventLoop()
        thread.finished.connect(loop.quit)
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        timeout.start(180000)
        loop.exec()
        if not timeout.isActive():
            thread.quit()
            thread.wait()
            self.fail("Optimization exceeded three minutes")
        self.assertFalse(self.errors, self.errors)
        output = panel.output_panel
        self.assertTrue(output._results, "Optimization timed out")
        self.assertTrue(output.cov_widget.isVisible())
        self.assertTrue(output.rec_box.isVisible())
        self.assertEqual(output.rec_box.stack.count(), batch)
        self.assertEqual(output._results["objective"], objectives)
        recs = output.rec_box._recs
        self.assertEqual(len(recs), batch)
        for rec in recs:
            self.assertEqual(set(rec["params"]), set(grid))
            self.assertEqual(rec["target"], list(objectives))
        window.close()
        return [[*(float(r["params"][p]) for p in grid), *r["pred_mean"], *r["pred_std"]]
                for r in recs]

    def compare(self, rows):
        path = HERE / "expected" / (self._testMethodName + ".json")
        expected = np.array(json.loads(path.read_text()))
        actual = np.array(rows)
        np.testing.assert_array_equal(actual[:, :4], expected[:, :4])
        # Seeded posterior estimates vary slightly between local and hosted Windows CPUs.
        np.testing.assert_allclose(actual[:, 4:], expected[:, 4:], rtol=5e-5, atol=1e-6,
                                   equal_nan=False, err_msg=path.name)

    def test_production(self):
        self.compare(self.optimize(self.production_file(), PRODUCTION, 1))

    def test_energy(self):
        self.compare(self.optimize(DATA / "fabian_opt_kjmol.xlsx", ENERGY, 1))

    def test_pareto(self):
        rows = self.optimize(DATA / "fabian_pareto.xlsx", PRODUCTION | ENERGY, 3)
        self.compare(rows[:2])

        # The third qLogNEHVI choice varies across runners even with a fixed seed.
        third = rows[2]
        self.assertEqual(len(third), 8)
        self.assertTrue(np.isfinite(third).all())
        self.assertTrue(all(std >= 0 for std in third[6:]))
        for value, (low, high, step) in zip(third[:4], FABIAN.values(), strict=True):
            grid = np.arange(low, high + step / 2, step)
            self.assertTrue(np.isclose(value, grid, rtol=0, atol=1e-9).any(), (value, grid))
        for previous in rows[:2]:
            self.assertFalse(np.allclose(third[:4], previous[:4], rtol=0, atol=1e-9), third)

    def test_synthetic(self):
        self.compare(self.optimize(DATA / "pareto_front_8.xlsx",
                                   {"Objective_1": "maximize", "Objective_2": "maximize"}, 5, SYNTHETIC))

    def test_reopen(self):
        path = self.production_file()
        self.compare(self.optimize(path, PRODUCTION, 3))
        self.compare(self.optimize(path, PRODUCTION, 3, reopen=True))

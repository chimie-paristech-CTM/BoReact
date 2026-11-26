from __future__ import annotations
from typing import Dict, List, Union

from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QFrame,
    QSizePolicy, QPushButton, QStackedWidget,
    QSpacerItem, QSizePolicy as QSP, QMessageBox,
)
from BoReact.ui.qt import Qt, Signal

import pandas as pd
from rdkit import Chem

# Palette (primary: deep violet/blue, secondary: teal)
PRIMARY = "#342CA0"
PRIMARY_DARK = "#2A2386"
PRIMARY_LIGHT = "#DAD8FF"
PRIMARY_BEST = "#FF97D7"
SECONDARY = "#00F9CC"
SECONDARY_LIGHT = "#EDFFFA"
SECONDARY_DARK = "#00CAA1"
GRID_COLOR = "#CBD5E1"
SPINE_COLOR = "#E5E7EB"


class RecommendationPanel(QWidget):
    """
    Show KPI-style cards for the next recommended parameters.
    Each card: param value + small predicted stats.
    """

    saved = Signal(str)  # emitted when recommendations are saved; str is path

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._results: List[Dict[str, object]] = []
        self._target_name: str = "Target"
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(5, 20, 0, 0)
        root.setSpacing(10)

        # Title at the top (left-aligned)
        title_lbl = QLabel("Next Experiment Recommendation")
        title_lbl.setStyleSheet("font-size:14px; font-weight:bold; color:#222; padding-bottom:10px;")
        root.addWidget(title_lbl, alignment=Qt.AlignmentFlag.AlignLeft)


        # Button row (left buttons + right save button)
        btn_row_wrap = QHBoxLayout()
        btn_row_wrap.setContentsMargins(0, 0, 0, 0)
        btn_row_wrap.setSpacing(6)

        self.btn_row = QHBoxLayout()
        self.btn_row.setContentsMargins(0, 0, 0, 0)
        self.btn_row.setSpacing(6)
        self._btns: List[QPushButton] = []
        btn_row_wrap.addLayout(self.btn_row)

        btn_row_wrap.addStretch(1)

        self.save_btn = QPushButton("Save Data")
        self.save_btn.setStyleSheet(f"""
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
        self.save_btn.setVisible(False)  # hidden until we have recs
        self.save_btn.clicked.connect(self._save_data)
        btn_row_wrap.addWidget(self.save_btn)

        root.addLayout(btn_row_wrap)


        # Stacked pages
        self.stack = QStackedWidget(self)
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root.addWidget(self.stack)


    def run(self, results: Dict[str, object], experimental_data: str | None = None):
        """Populate recommendation cards from results dict."""
        self.reset()
        
        print(f"Rec panel received experimental_data: {experimental_data}")
        self._exp_data = experimental_data # save path or DataFrame reference
        self._already_saved = False

        self._recs = results.get("next_recommendation", []) or []
        self._tl_mode = results.get("tl_mode", None) or None
        self._meta = results.get("meta", {}) or {}
        self._target_name = str(self._meta.get("target", "Target"))

        if not self._recs:
            # Single placeholder page
            page = QWidget()
            v = QVBoxLayout(page)
            v.setContentsMargins(0, 8, 0, 0)
            v.addWidget(QLabel("No recommendation yet (insufficient data)."),
                        alignment=Qt.AlignmentFlag.AlignLeft)
            v.addStretch(1)
            self.stack.addWidget(page)
            return


        if not self._recs:
            # Single placeholder page
            page = QWidget()
            v = QVBoxLayout(page)
            v.setContentsMargins(0, 8, 0, 0)
            v.addWidget(QLabel("No recommendation yet (insufficient data)."),
                        alignment=Qt.AlignmentFlag.AlignLeft)
            v.addStretch(1)
            self.stack.addWidget(page)
            return

        # Create a button and a page per recommendation
        for i, rec in enumerate(self._recs, start=1):
            # Button
            btn = QPushButton(f"Rec {i}")
            btn.setCheckable(True)
            btn.setStyleSheet(f"""
                QPushButton {{
                    padding: 4px 10px;
                    border: 1px solid {GRID_COLOR};
                    border-radius: 6px;
                    background: #FFFFFF;
                    color: #222;
                    font-size: 12px;
                }}
                QPushButton:hover {{
                    border: 1px solid {PRIMARY_LIGHT};
                    background: #F9FAFB;
                }}
                QPushButton:checked {{
                    border: 1px solid {PRIMARY};
                    background: #EEF0FF;
                    color: {PRIMARY_DARK};
                    font-weight: 600;
                }}
            """)
            btn.setMinimumWidth(70)
            # capture index
            btn.clicked.connect(lambda _=False, idx=i - 1: self._show_page(idx))
            self.btn_row.addWidget(btn)
            self._btns.append(btn)

            # Page
            page = self._build_page_for_rec(rec)
            self.stack.addWidget(page)

        # spacer to push buttons left
        self.btn_row.addSpacerItem(QSpacerItem(10, 1, QSP.Policy.Expanding, QSP.Policy.Minimum))

        # Select first by default
        self._btns[0].setChecked(True)
        self.stack.setCurrentIndex(0)
        self.save_btn.setVisible(True)


    def reset(self):
        """Clear buttons and pages."""
        # Clear buttons
        while self.btn_row.count():
            item = self.btn_row.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._btns.clear()
        # Clear stack pages
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self._recs = []


    def _show_page(self, idx: int):
        # uncheck others, check clicked
        for j, b in enumerate(self._btns):
            b.setChecked(j == idx)
        self.stack.setCurrentIndex(idx)

    def _build_page_for_rec(self, rec: Dict[str, object]) -> QWidget:
        """Create one stacked page with KPI cards for a single recommendation."""
        params: Dict[str, Union[float, str]] = rec.get("params", {}) or {}
        mean = rec.get("pred_mean", [0.0])
        std = rec.get("pred_std", [0.0])
        ci = rec.get("ci95", [(mean[0] - 1.96 * std[0], mean[0] + 1.96 * std[0])])
        target_names = rec.get("target", [])

        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 8, 0, 0)
        v.setSpacing(8)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        v.addLayout(grid)
        v.addStretch(1)

        if not params:
            grid.addWidget(QLabel("No parameters in this recommendation."), 0, 0)
            return page

        # Layout: two rows total; columns determined by number of params
        names = list(params.keys())
        n = len(names)
        # columns = ceil(n / 2)  → distribute across two rows
        cols = (n + 1) // 2

        r = 0
        c = 0
        for name in names:
            val = params[name]
            sub = ""
            for i, target in enumerate(target_names):
                sub += f"Expected {target}: {float(mean[i]):.2f} ± {1.96 * float(std[i]):.2f} \n"
            if isinstance(val, float):
                card = self._make_card(title=name, value=f"{val:.2f}", sub=sub)
            else:
                card = self._make_card(title=name, value=val, sub=sub)

            grid.addWidget(card, r, c)
            c += 1
            if c >= cols:
                c = 0
                r += 1
                if r > 1:  # only two rows
                    r = 1  # keep filling second row if overflow

        return page

    def _make_card(self, title: str, value: str, sub: str) -> QWidget:
        box = QFrame()
        box.setObjectName("recCard")
        box.setFrameShape(QFrame.Shape.StyledPanel)
        box.setStyleSheet(f"""
            QFrame#recCard {{
                border: 1px solid {GRID_COLOR};
                border-radius: 6px;
                background: #FFFFFF;
                transition: background 0.2s ease;
            }}
            QFrame#recCard:hover {{
                background: #F9FAFB; /* subtle light gray */
                border: 1px solid {PRIMARY_LIGHT};
            }}
        """)
        box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)

        v = QVBoxLayout(box)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(4)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(f"color:{SECONDARY_DARK}; font-weight:bold; font-size:12px;")
        v.addWidget(lbl_title, alignment=Qt.AlignmentFlag.AlignLeft)

        lbl_val = QLabel(value)
        lbl_val.setStyleSheet(f"color:{PRIMARY}; font-size:16px; font-weight:600;")
        lbl_val.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        lbl_val.setMinimumHeight(30)
        lbl_val.setMinimumWidth(40)
        v.addWidget(lbl_val, alignment=Qt.AlignmentFlag.AlignLeft)

        lbl_sub = QLabel(sub)
        lbl_sub.setStyleSheet("""
            color:#666;
            font-size:9.5px;
        """)
        lbl_sub.setWordWrap(True)
        lbl_sub.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        lbl_sub.setMinimumWidth(200)
        lbl_sub.setMinimumHeight(25)
        v.addWidget(lbl_sub, alignment=Qt.AlignmentFlag.AlignLeft)

        return box


    def _save_data(self):
        """Append recommendation rows to experimental_data and save to Excel."""

        mol_params = self._meta.get("mol_params")
        if self._already_saved:
            return  # avoid duplicate appends

        if self._exp_data is None or not isinstance(self._exp_data, str):
            print("No experimental data path provided.")
            return

        try:
            df = pd.read_excel(self._exp_data)
        except Exception as e:
            print(f"Could not load experimental data: {e}")
            return

        for mol_param in mol_params:
            if mol_param in df.columns:
                df[mol_param] = df[mol_param].apply(self._get_canonical_smiles)

        is_tl_campaign = self._tl_mode in ["Naive", "Two-Phased"]

        source_col = "campaign_role"

        # Build DataFrame from recs
        new_rows = []
        for rec in self._recs:
            row = {**rec.get("params", {})}
            row[self._target_name] = None  # placeholder for target

            if is_tl_campaign:
                row[source_col] = "target"

            new_rows.append(row)
        rec_df = pd.DataFrame(new_rows)

        if is_tl_campaign and source_col not in df.columns:
            df[source_col] = "source"

        # Align columns
        for col in df.columns:
            if col not in rec_df.columns:
                rec_df[col] = pd.NA
        rec_df = rec_df[df.columns]  # reorder

        df_new = pd.concat([df, rec_df], ignore_index=True)

        # Save back to the same Excel path
        try:
            df_new.to_excel(self._exp_data, index=False)
        except Exception as e:
            QMessageBox.critical(self, "Save failed", f"Could not write Excel file:\n{e}")
            return

        self.saved.emit(self._exp_data)
        QMessageBox.information(self, f"Appended {len(rec_df)} recommendations.", f"Results written to:\n{self._exp_data}")

        self._already_saved = True    

    @staticmethod
    def _get_canonical_smiles(smi) -> str:
        """Attempt to canonicalize a SMILES string. Returns pd.NA if invalid."""
        if pd.isna(smi) or not str(smi).strip():
            return pd.NA
        try:
            mol = Chem.MolFromSmiles(str(smi))
            if mol is not None:
                return Chem.MolToSmiles(mol)
        except Exception:
            pass
        return pd.NA
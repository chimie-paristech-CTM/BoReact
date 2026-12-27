from __future__ import annotations
from typing import Dict, List, Optional

from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QSizePolicy
)
from BoReact.ui.qt import Qt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


# ─────────────────────────────────────────────────────────
# Palette (primary: deep violet/blue, secondary: teal)
PRIMARY = "#342CA0"          # main violet/blue
PRIMARY_DARK = "#2A2386"     # slightly deeper shade
PRIMARY_LIGHT = "#4B43D3"    # optional lighter accent
PRIMARY_BEST = "#FF97D7"     # pink for peaks (used in cmap blend)
PRIMARY_DARK_BEST = "#E36AB7"
SECONDARY = "#00F9CC"        # teal
SECONDARY_DARK = "#00CAA1"
GRID_COLOR = "#CBD5E1"       # soft slate-300
SPINE_COLOR = "#E5E7EB"      # slate-200
# ─────────────────────────────────────────────────────────


class Acquisition1D(QWidget):
    """
    1D Acquisition 'heatmap' widget with a parameter selector.

    Public API:
      - run(results: dict): populate from BO results dict (main(...) return)
      - reset(): clear view

    Expected results keys:
      results["acquisition_1d"]  -> { param: {"x":[...], "acq":[...]} }
      results["meta"]["num_params"]  -> [param1, param2, ...]
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._results: Dict[str, object] = {}
        self._acq1d: Dict[str, Dict[str, List[float]]] = {}
        self._params: List[str] = []
        self._current: Optional[str] = None
        self._cbar = None
        self._build_ui()

    # ───────────────────────── UI ───────────────────────── #
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(5, 25, 5, 0)
        root.setSpacing(0)

        # Top widget
        top = QHBoxLayout()
        top.setContentsMargins(30, 0, 30, 0)
        top.setSpacing(0)

        self.param_combo = QComboBox()
        self.param_combo.currentTextChanged.connect(self._on_param_changed)

        # Make it span full width
        self.param_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.param_combo.setFixedHeight(30)   # subtle, modern height
        self.param_combo.setMaximumWidth(275)   # ← tweak to taste
        self.param_combo.setEditable(True)
        le = self.param_combo.lineEdit()
        le.setReadOnly(True)  # user can’t type
        le.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # keep it clean (no extra frame on the line edit)
        le.setFrame(False)
        le.setStyleSheet("background: transparent; font-weight:300;") 
        
        # Minimal, palette-based style
        self.param_combo.setStyleSheet(f"""
            QComboBox {{
                padding: 4px 10px;
                font-size: 13px;                  /* bigger than list */
                font-weight: 300;                 /* bold(ish) for selected text */
                color: #222;
                background: #FFFFFF;
                border: 1px solid {PRIMARY_BEST};
                border-radius: 6px;
            }}
            QComboBox:hover {{
                border-color: {PRIMARY_LIGHT};
            }}
            QComboBox:focus {{
                border: 1px solid {PRIMARY_DARK_BEST};
                outline: none;
            }}
            /* popup list */
            QComboBox QAbstractItemView {{
                background: #FFFFFF;
                border: 1px solid {SPINE_COLOR};
                outline: none;
                selection-background-color: #EDFFFA; /* light teal tint */
                selection-color: #111;
            }}
            /* optional: divider before arrow */
            QComboBox::drop-down {{
                border-left: 1px solid {SPINE_COLOR};
                width: 26px;
            }}
        """)

        # Add with stretch=1 so it consumes the entire row
        top.addWidget(self.param_combo, 1, Qt.AlignmentFlag.AlignVCenter)
        

        # Canvas (matplotlib)
        self.fig = Figure(figsize=(5, 3.0), constrained_layout=True)
        self.fig.set_facecolor("#FFFFFF")
        self.canvas = FigureCanvasQTAgg(self.fig)
        root.addWidget(self.canvas)
        root.addLayout(top)

        # Create axes
        self.ax = self.fig.add_subplot(111)

        # Build a pleasant custom colormap from palette
        self._cmap = LinearSegmentedColormap.from_list(
            "acq1d",
            [PRIMARY_DARK, PRIMARY, PRIMARY_BEST, SECONDARY],
            N=256,
        )

        # Start empty
        self._draw_empty()

    # ────────────────────── Public API ───────────────────── #
    def run(self, results: Dict[str, object]):
        """Populate the widget from the full BO results dict."""
        self._results = results or {}
        self._acq1d = self._results.get("acquisition_1d", {}) or {}
        self._params = list((self._results.get("meta", {}) or {}).get("num_params", []))

        # Populate combo from either meta params (preferred) or acq1d keys
        items = self._params or list(self._acq1d.keys())
        items 

        self.param_combo.blockSignals(True)
        self.param_combo.clear()
        self.param_combo.addItems(items)
        self.param_combo.blockSignals(False)

        # Default selection
        self._current = items[0] if items else None
        if self._current:
            self.param_combo.setCurrentText(self._current)
            self._plot_for_param(self._current)
        else:
            self._draw_empty()

    def reset(self):
        """Clear the figure and reset state."""
        self._results = {}
        self._acq1d = {}
        self._params = []
        self._current = None
        self.param_combo.blockSignals(True)
        self.param_combo.clear()
        self.param_combo.blockSignals(False)
        self._draw_empty()

    # ─────────────────────── Internals ──────────────────── #
    def _draw_empty(self, message: str = None):
        """Draws an empty state (either placeholder text or minimal axes)."""
        self.ax.clear()

        if message:
            self.param_combo.setVisible(False)
            self.ax.text(
                0.5, 0.5, message,
                ha="center", va="center",
                fontsize=11, color="#444",
                transform=self.ax.transAxes,
                style="italic",
            )
            # Remove ticks and labels
            self.ax.set_xticks([])
            self.ax.set_yticks([])
            self.ax.set_xticklabels([])
            self.ax.set_yticklabels([])
            # Hide spines
            for spine in self.ax.spines.values():
                spine.set_visible(False)
                
        else:
            self.ax.set_title(f"Next-test potential", fontsize=12, pad=8)
            self.ax.set_ylabel("", fontsize=10)
            self.ax.set_yticks([])
            self.ax.grid(False)
            for spine in self.ax.spines.values():
                spine.set_color(SPINE_COLOR)

        self.canvas.draw_idle()

    def _on_param_changed(self, name: str):
        self._current = name
        self._plot_for_param(name)

    def _plot_for_param(self, name: str):
        self.param_combo.setVisible(True)
        data = self._acq1d.get(name) if self._acq1d else None
        self.ax.clear()

        # Remove previous colorbar if any (it lives in its own Axes)
        if getattr(self, "_cbar", None) is not None:
            try:
                self._cbar.remove()       # matplotlib >= 3.8
            except Exception:
                try:
                    self._cbar.ax.remove()  # older matplotlib fallback
                except Exception:
                    pass
            self._cbar = None     


        # Corner case: no acquisition statistics
        if not data or not data.get("x") or not data.get("acq"):
            self._draw_empty(self._results.get("acquisition_message") or "More measurements needed for the heatmap.")
            return

        x = np.asarray(data["x"], dtype=float)
        acq = np.asarray(data["acq"], dtype=float)

        # Sort by x to avoid zig-zag artifacts
        idx = np.argsort(x)
        x = x[idx]
        acq = acq[idx]

        # Normalize acquisition to [0,1] for color mapping
        if np.allclose(acq.max(), acq.min()):
            z = np.zeros_like(acq)
        else:
            z = (acq - acq.min()) / (acq.max() - acq.min())

        # Build a "band" heatmap: tile 1xN into a few rows for a thicker look
        band_rows = 14
        Z = np.tile(z, (band_rows, 1))

        band_frac = 0.40
        y0 = 0.5 - band_frac / 2.0
        y1 = 0.5 + band_frac / 2.0

        extent = [x.min(), x.max(), y0, y1]

        img = self.ax.imshow(
            Z, cmap=self._cmap, aspect="auto", origin="lower", extent=extent, interpolation="nearest"
        )

        # Cosmetics
        self.ax.set_title(f"Next-test potential", fontsize=12, pad=14, color="#222")
        self.ax.set_yticks([])  # remove y ticks; it's a 1D band
        self.ax.set_ylim(0, 1) 
        for spine in self.ax.spines.values():
            spine.set_color(SPINE_COLOR)

        # Small horizontal colorbar under the band
        self._cbar = self.fig.colorbar(img, ax=self.ax, orientation="vertical", fraction=0.04, pad=0.08, aspect=30)
        self._cbar.set_label("Opportunity map (relative)", fontsize=9, color="#333", labelpad=6)
        self._cbar.ax.tick_params(labelsize=8)
        for spine in self._cbar.ax.spines.values():
            spine.set_color(SPINE_COLOR)

        # Nice x limits/padding
        x_pad = max(1e-9, 0.01 * (x.max() - x.min()))
        self.ax.set_xlim(x.min() - x_pad, x.max() + x_pad)

        self.canvas.draw_idle()

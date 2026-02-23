from __future__ import annotations
from typing import Dict, List, Tuple

from BoReact.ui.qt import QWidget, QVBoxLayout
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import numpy as np
from BoReact.ui.utils import apply_plot_style
apply_plot_style()

# Palette (primary: deep violet/blue, secondary: teal) + subtle variants
PRIMARY = "#342CA0"          # main violet/blue
PRIMARY_DARK = "#2A2386"     # slightly deeper shade
PRIMARY_LIGHT = "#4B43D3"    # optional lighter accent
PRIMARY_BEST = "#FF97D7"     # pink highlight for top bar
PRIMARY_DARK_BEST = "#E36AB7"
SECONDARY = "#00F9CC"        # teal
SECONDARY_DARK = "#00CAA1"
GRID_COLOR = "#CBD5E1"       # soft slate-300
SPINE_COLOR = "#E5E7EB"      # slate-200


class VarImportance(QWidget):
    """
    Feature importance (global Shapley means) bar chart.

    Public API:
      - run(results: dict)  -> plot results["importance"] (dict param -> value)
      - reset()             -> clear figure

    Expected results structure (from main(...)):
      results["importance"] -> Dict[str, float]
      results["meta"]["params"] (optional) used only for ordering fallback
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._importance: Dict[str, float] = {}
        self._build_ui()

    # ───────────────────────── UI ───────────────────────── #
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(5, 5, 10, 5)
        root.setSpacing(6)

        self.fig = Figure(figsize=(5, 3.0), constrained_layout=True)
        self.fig.set_facecolor("#FFFFFF")
        self.canvas = FigureCanvasQTAgg(self.fig)
        root.addWidget(self.canvas)

        self.ax = self.fig.add_subplot(111)
        self._draw_empty()

    # ────────────────────── Public API ───────────────────── #
    def run(self, results: Dict[str, object]):
        imp: Dict[str, float] = (results or {}).get("importance", {}) or {}
        self._importance = {k: float(v) for k, v in imp.items()}
        self._plot()

    def reset(self):
        self._importance = {}
        self._draw_empty()

    # ─────────────────────── Internals ──────────────────── #
    def _draw_empty(self, message: str = None):
        """Draws an empty state (either placeholder text or minimal axes)."""
        self.ax.clear()

        if message:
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
            self.ax.clear()
            self.ax.set_xticks([])
            self.ax.set_yticks([])
            for spine in self.ax.spines.values():
                spine.set_color(SPINE_COLOR)
            self.ax.grid(False)
            self.canvas.draw_idle()

    def _plot(self):
        self.ax.clear()

        if not self._importance:
            self._draw_empty("Not sufficient observations for statistics")
            return

        # Sort by importance (desc), build arrays
        items: List[Tuple[str, float]] = sorted(self._importance.items(), key=lambda kv: kv[1], reverse=True)
        names = [k for k, _ in items]
        vals = np.array([float(v) for _, v in items], dtype=float)

        # Normalize to make the chart comparable at a glance (relative to top = 1.0)
        vmax = float(vals.max()) if vals.size else 1.0
        norm = vals / vmax if vmax > 0 else vals

        y = np.arange(len(names))[::-1]  # top bar at top
        colors = [PRIMARY_BEST] + [PRIMARY] * (len(names) - 1)

        self.ax.barh(y, norm, color=colors, edgecolor="white", height=0.55)

        # Labels on y-axis (parameters)
        self.ax.set_yticks(y)
        self.ax.set_yticklabels(names, fontsize=8, color="#222")

        # X cosmetics
        self.ax.set_xlim(np.min(norm)*0.75, 1.05)
        self.ax.tick_params(axis="x", labelsize=8, colors="#222")
        self.ax.set_xlabel("Relative parameter importance (to top parameter)", fontsize=10, color="#222", labelpad=12)

        # Light grid
        self.ax.grid(axis="x", color=GRID_COLOR, alpha=0.6, linestyle="-", linewidth=0.8)
        self.ax.set_axisbelow(True)

        # Spines
        for side, spine in self.ax.spines.items():
            spine.set_color(SPINE_COLOR)
            spine.set_linewidth(1.0)

        # Value annotations (normalized and original)
        for yi, v_norm, v_raw in zip(y, norm, vals):
            txt = f"{v_norm*100:4.0f}%"
            self.ax.text(
                min(1.02, v_norm + 0.02), yi,
                txt,
                va="center", ha="left", fontsize=9, color="#333"
            )

        self.canvas.draw_idle()

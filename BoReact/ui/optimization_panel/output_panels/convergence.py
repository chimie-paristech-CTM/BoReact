from __future__ import annotations
from typing import Dict, List, Optional

from BoReact.ui.qt import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox
)
from BoReact.ui.qt import Qt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
import pandas as pd

from BoReact.ui.utils import apply_plot_style, MiniToolbar
apply_plot_style()
_Toolbar = MiniToolbar


# Palette (primary: pink, secondary: teal) + subtle variants
# Palette (primary: deep violet/blue, secondary: teal) + subtle variants
PRIMARY = "#342CA0"         # main violet/blue
PRIMARY_DARK = "#2A2386"    # slightly deeper shade
PRIMARY_LIGHT = "#4B43D3"   # optional lighter accent (not required)
PRIMARY_BEST = "#FF97D7"
PRIMARY_DARK_BEST = "#E36AB7" # slightly deeper
SECONDARY = "#00F9CC"       # teal
SECONDARY_DARK = "#00CAA1"  # slightly deeper teal
GRID_COLOR = "#CBD5E1"      # soft slate-300
SPINE_COLOR = "#E5E7EB"     # slate-200


class ConvergenceResult(QWidget):
    """
    Simple, modern convergence plot for Bayesian Optimization.

    Expected data format (from your main(...)):
      convergence = {
         "iter": [1, 2, 3, ...],
         "y": [obs1, obs2, ...],                 # observed targets
         "best_so_far": [b1, b2, b3, ...],       # running max of y
      }

    Usage:
      w = ConvergenceResult()
      w.set_data(result_dict["convergence"], target_name="Conversion")
      # later:
      w.reset()
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._last_data: Optional[Dict[str, List[float]]] = None
        self._target_name = ["Target"]
        self._build_ui()

    # ───────────────────────── UI ───────────────────────── #
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(5, 25, 10, 0)
        root.setSpacing(1)

        # Header row: Title (centered in remaining space) + Save (right)
        self.top_row = QHBoxLayout()
        self.top_row.setContentsMargins(0, 0, 15, 0)
        self.top_row.setSpacing(6)

        self.stats_lbl = QLabel("Convergence")
        self.stats_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter)
        self.stats_lbl.setStyleSheet("color:#444; font-size:16px;")
        # Key: stretch=1 so the label takes all extra width
        self.top_row.addWidget(self.stats_lbl, 1, Qt.AlignmentFlag.AlignCenter)

        self.save_btn = QPushButton("Save…")
        self.save_btn.setFixedWidth(55)
        self.save_btn.setStyleSheet("""
            QPushButton {
                border: 1px solid #2BFFC9;
                border-radius: 4px;
                background-color: #EDFFFA;
                padding: 4px 8px;
            }
            QPushButton:hover {
                background-color: #CCFFEE;
            }
        """)
        self.save_btn.clicked.connect(self._save_image)
        # Align the button to the right with no stretch
        self.top_row.addWidget(self.save_btn, 0, Qt.AlignmentFlag.AlignRight)

        # IMPORTANT: add the layout, not a widget
        root.addLayout(self.top_row)

        # Matplotlib canvas + minimal toolbar
        self.fig = Figure(figsize=(5, 3.5), constrained_layout=True)
        self.fig.set_facecolor("#FFFFFF")
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.canvas.setStyleSheet("background-color:#FFFFFF;")
        root.addWidget(self.canvas)

        self.ax = self.fig.add_subplot(111)

        # Initial empty plot
        self._draw_empty()

    
    # ─────────────────────── Public API ─────────────────── #
    def set_data(self, convergence: Dict[str, object], target_name: List[str] = ["Target"], historical_data_df: pd.DataFrame =None, objective={"Target": 'maximize'}):
        """
        Plot convergence from the provided dictionary.
        """
        self._last_data = convergence or {}
        self._target_name = target_name or ["Target"]
        self._historical_data_df = historical_data_df
        self._objective = objective
        if len(self._target_name) == 1:
            self._plot()
        else:
            self._plot_pareto()

    def reset(self):
        """
        Clear the figure and reset stats.
        """
        self._last_data = None
        self._draw_empty()

    # ─────────────────────── Internals ──────────────────── #
    def _style_axes(self):
        """Apply minimal, modern axis styling."""
        ax = self.ax
        # Subtle face & spines
        ax.set_facecolor("#FAFAFB")
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color(SPINE_COLOR)
            ax.spines[spine].set_linewidth(1.0)
        for spine in ("right", "top"):
            ax.spines[spine].set_visible(False)

        # Grid: light, readable
        ax.grid(True, which="major", color=GRID_COLOR, alpha=0.35, linewidth=0.8)
        ax.set_axisbelow(True)

        # Ticks & labels
        ax.tick_params(axis="both", labelsize=9, colors="#333", length=4, width=0.8)
        if len(self._target_name) == 1:
            ax.set_xlabel("Iteration", fontsize=10, color="#333")
            ax.set_ylabel(self._target_name[0], fontsize=10, color="#333")
        else:
            ax.set_xlabel(self._target_name[0], fontsize=10, color='#333')
            ax.set_ylabel(self._target_name[1], fontsize=10, color="#333")
        

    def _draw_empty(self, message: str = None):
        """Draws an empty state (either placeholder text or minimal axes)."""
        self.ax.clear()

        if message:
            self.stats_lbl.setVisible(False)
            self.save_btn.setVisible(False)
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
            self._style_axes()
            self.stats_lbl.setText("Convergence")
            self.canvas.draw_idle()

    def _plot(self):
        self.stats_lbl.setVisible(True)
        self.save_btn.setVisible(True)

        data = self._last_data or {}
        it = data.get("iter", [])
        y = data.get("y", [])
        best = data.get("best_so_far", [])
        df = self._historical_data_df[[c for c in self._historical_data_df.columns if c != self._target_name[0]]] if self._historical_data_df is not None else None

        self.ax.clear()
        self._style_axes()

        if not it or not y or not best:
            self._draw_empty("Not sufficient observations for statistics")
            return

        # Best-so-far line (primary darker)
        self.ax.plot(
            it, best,
            color=PRIMARY_LIGHT, linewidth=2.2, alpha=0.95,
            label="Best so far", zorder=2
        )

        # Scatter plot
        sc = self.ax.scatter(it, y, s=28, alpha=0.9, zorder=3,
                            facecolors=SECONDARY, edgecolors="white", linewidths=0.6,
                            picker=5)

        # Save scatter + data for hover
        self._scatter = sc
        self._scatter_data = {"iter": it, "y": y, "df": df}

        # Highlight current best (primary)
        try:
            import numpy as np
            y_arr = np.asarray(y, dtype=float)

            # Select best index based on objective
            if str(self._objective[self._target_name[0]]).lower() == "minimize":
                i_best = int(np.argmin(y_arr))
            else:
                i_best = int(np.argmax(y_arr))

            x_b, y_b = it[i_best], y[i_best]
            self.ax.scatter([x_b], [y_b], s=64, zorder=4,
                            facecolors=PRIMARY_DARK_BEST, edgecolors="white", linewidths=0.8)
            self.ax.annotate(
                f"Best = {y_b:.2f}",
                xy=(x_b, y_b), xytext=(8, 10),
                textcoords="offset points",
                fontsize=7, color="#222", family='monospace', zorder=9999,
                bbox=dict(boxstyle="round,pad=0.35",
                          facecolor="white", alpha=0.85,
                          edgecolor=PRIMARY_DARK_BEST, linewidth=0.8)
            )
            n_iter = len(it)
            self.stats_lbl.setText(
                f"Convergence • iterations: {n_iter}"
            )
        except Exception:
            self.stats_lbl.setText(f"Convergence • iters: {len(it)}")


        # Init annotation (hidden by default)
        if not hasattr(self, "_hover_annot"):
            self._hover_annot = self.ax.annotate(
                "", xy=(0, 0), xytext=(7, 7), textcoords="offset points",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#888", lw=0.4, alpha=0.85),
                fontsize=7, color="#111"
            )
            self._hover_annot.set_visible(False)

        # Connect hover event once
        if not hasattr(self, "_hover_cid"):
            self._hover_cid = self.canvas.mpl_connect("motion_notify_event", self._on_hover)

        # Legend (minimal)
        leg = self.ax.legend(loc="upper left", fontsize=9, frameon=True)
        leg.get_frame().set_alpha(0.85)
        leg.get_frame().set_edgecolor(SPINE_COLOR)

        # Nice limits
        self.ax.set_xlim(min(it) - 0.5, max(it) + 0.5)
        try:
            y_min = min(min(y), min(best))
            y_max = max(max(y), max(best))
            pad = max(1e-6, 0.05 * (y_max - y_min))
            self.ax.set_ylim(y_min - pad, y_max + pad)
        except Exception:
            pass

        self.canvas.draw_idle()

    def _save_image(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Convergence Plot",
            "",
            "PNG Image (*.png);;JPEG Image (*.jpg);;PDF (*.pdf);;All Files (*)",
        )
        if not path:
            return
        try:
            self.fig.savefig(path, dpi=180, bbox_inches="tight")
        except Exception as e:
            QMessageBox.critical(self, "Save error", f"Failed to save image:\n{e}")
        else:
            QMessageBox.information(self, "Saved", f"Convergence plot saved to:\n{path}")


    def _on_hover(self, event):
        """Show tooltip with parameter settings when hovering over scatter points."""
        vis = self._hover_annot.get_visible()
        if event.inaxes == self.ax and self._scatter is not None:
            cont, ind = self._scatter.contains(event)
            if cont:
                idx = ind["ind"][0]
                it = self._scatter_data["iter"][idx]
                y = self._scatter_data["y"][idx]

                # Extract parameters from df row (if available)
                df = self._scatter_data.get("df")
                params_txt = ""
                if df is not None and idx < len(df):
                    row = df.iloc[idx].to_dict()
                    params_txt = "\n".join([f"{k}={v}" for k, v in row.items() if k not in ["iter", "y"]])

                text = f"Iter {it} y={y:.2f}\n{params_txt}"
                self._hover_annot.xy = (event.xdata, event.ydata)
                self._hover_annot.set_text(text)
                self._hover_annot.set_visible(True)
                self.canvas.draw_idle()
            elif vis:
                self._hover_annot.set_visible(False)
                self.canvas.draw_idle()
    
    def _plot_pareto(self):
        self.stats_lbl.setVisible(True)
        self.save_btn.setVisible(True)

        data = self._last_data or {}
        iter = data.get("iter", [])
        y0 = data.get("target_1", [])
        y1 = data.get("target_2", [])
        df_target = data.get("target_values", [])
        df = self._historical_data_df[[c for c in self._historical_data_df.columns if c != self._target_name[0]]] if self._historical_data_df is not None else None
        
        self.ax.clear()
        self._style_axes()

        if not y0 or not y1:
            self._draw_empty("Not sufficient observations for statistics")
            return

        all_y0 = df_target[self._target_name[0]]
        all_y1 = df_target[self._target_name[1]]

        sorted_pairs = sorted(zip(y0, y1), key=lambda p: p[0])
        y0_sorted, y1_sorted = zip(*sorted_pairs) if sorted_pairs else ([], [])

        # Pareto line (primary darker)
        self.ax.plot(
            y0_sorted, y1_sorted,
            color=PRIMARY_LIGHT, linewidth=2.2, alpha=0.95,
            label="Pareto Front", zorder=2
        )

        # Scatter plot
        sc = self.ax.scatter(all_y0, all_y1, s=28, alpha=0.9, zorder=3,
                            facecolors=SECONDARY, edgecolors="white", linewidths=0.6,
                            picker=5)
        
        # Pareto points on top, highlighted
        self.ax.scatter(y0, y1, s=55, alpha=0.95, zorder=4,
                facecolors=PRIMARY_LIGHT, edgecolors="white", linewidths=0.8,
                label="Pareto Points")

        # Save scatter + data for hover
        self._scatter = sc
        self._scatter_data = {"all_y0": all_y0, "all_y1": all_y1, "df": df, "iter": iter}

        # Init annotation (hidden by default)
        if not hasattr(self, "_hover_annot"):
            self._hover_annot = self.ax.annotate(
                "", xy=(0, 0), xytext=(7, 7), textcoords="offset points",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#888", lw=0.4, alpha=0.85),
                fontsize=7, color="#111"
            )
            self._hover_annot.set_visible(False)

        # Connect hover event once
        if not hasattr(self, "_hover_cid"):
            self._hover_cid = self.canvas.mpl_connect("motion_notify_event", self._on_hover_pareto)

        # Legend (minimal)
        leg = self.ax.legend(loc="upper left", fontsize=9, frameon=True)
        leg.get_frame().set_alpha(0.85)
        leg.get_frame().set_edgecolor(SPINE_COLOR)

        # Nice limits
        self.ax.set_xlim(min(all_y0) - 0.5, max(all_y0) + 0.5)
        try:
            y_min = min(all_y1)
            y_max = max(all_y1)
            pad = max(1e-6, 0.05 * (y_max - y_min))
            self.ax.set_ylim(y_min - pad, y_max + pad)
        except Exception:
            pass

        self.canvas.draw_idle()

    def _on_hover_pareto(self, event):
        """Show tooltip with parameter settings when hovering over scatter points."""
        vis = self._hover_annot.get_visible()
        if event.inaxes == self.ax and self._scatter is not None:
            cont, ind = self._scatter.contains(event)
            if cont:
                idx = ind["ind"][0]
                it = self._scatter_data["iter"][idx]
                y0 = self._scatter_data["all_y0"][idx]
                y1 = self._scatter_data["all_y1"][idx]

                # Extract parameters from df row (if available)
                df = self._scatter_data.get("df")
                params_txt = ""
                if df is not None and idx < len(df):
                    row = df.iloc[idx].to_dict()
                    params_txt = "\n".join([f"{k}={v}" for k, v in row.items() if k not in [self._target_name[0], self._target_name[1]]])

                text = f"Iter {it} {self._target_name[0]}={y0:.2f} {self._target_name[1]}={y1:.2f}\n{params_txt}"
                self._hover_annot.xy = (event.xdata, event.ydata)
                self._hover_annot.set_text(text)
                self._hover_annot.set_visible(True)
                self.canvas.draw_idle()
            elif vis:
                self._hover_annot.set_visible(False)
                self.canvas.draw_idle()
    
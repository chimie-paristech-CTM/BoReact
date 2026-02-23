from __future__ import annotations
from typing import Dict, List

from BoReact.ui.qt import QWidget, QVBoxLayout

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import numpy as np
import matplotlib as mpl

# Palette (for styling spines, grid, labels)
PRIMARY = "#342CA0"          # main violet/blue
PRIMARY_DARK = "#2A2386"
PRIMARY_LIGHT = "#4B43D3"
PRIMARY_BEST = "#FF97D7"
PRIMARY_DARK_BEST = "#E36AB7"
SECONDARY = "#00F9CC"
SECONDARY_DARK = "#00CAA1"
GRID_COLOR = "#CBD5E1"
SPINE_COLOR = "#E5E7EB"


class Projection2D(QWidget):
    """
    2D projection of tried points, colored by target value.

    Public API:
      - run(results: dict)  -> plot results["coverage"] (dict with x,y,c)
      - reset()             -> clear figure
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._data: Dict[str, List[float]] = {}
        self._objective = 'maximize'

        self._build_ui()

    # ───────────────────────── UI ───────────────────────── #
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self.fig = Figure(figsize=(4, 3), constrained_layout=True)
        self.fig.set_facecolor("#FFFFFF")
        self.canvas = FigureCanvasQTAgg(self.fig)
        root.addWidget(self.canvas)

        self.ax = self.fig.add_subplot(111)
        self._draw_empty()

    # ────────────────────── Public API ───────────────────── #
    def run(self, results: Dict[str, object]):
        cov: Dict[str, List[float]] = (results or {}).get("coverage", {}) or {}
        self._target_name = (results or {}).get("meta", {}).get("target", "Target")
        self._objective = results.get('objective', 'maximize').lower()
        self._data = cov
        self._plot()

    def reset(self):
        self._data = {}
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
            self.ax.set_title("Map of past experiments", fontsize=12, pad=8, color="#222")
            self.ax.set_xticks([])
            self.ax.set_yticks([])
            for spine in self.ax.spines.values():
                spine.set_color(SPINE_COLOR)
            self.ax.grid(False)
            self.canvas.draw_idle()

    def _plot(self):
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


        x = np.array(self._data.get("x") or [])
        y = np.array(self._data.get("y") or [])
        c_raw = self._data.get("c") or []
        c = np.array([v if v is not None else np.nan for v in c_raw], dtype=float)
        
        self._projected_experiments = self._data.get("experimental")

        # mask for real data (have yield)   
        mask_real = ~np.isnan(c)
        mask_rec = np.isnan(c)
        
        if len(x) == 0 or len(y) == 0:
            self._draw_empty("Not sufficient observations for statistics")
            return


        # Set colormap direction based on objective
        base_cmap = mpl.cm.get_cmap("RdYlGn")
        cmap = base_cmap if self._objective == "maximize" else base_cmap.reversed()

        # Real points (colored)
        if mask_real.any():
            c_real = c[mask_real]
            x_real = x[mask_real]
            y_real = y[mask_real]

            norm = mpl.colors.Normalize(vmin=np.nanmin(c_real), vmax=np.nanmax(c_real))

            sc = self.ax.scatter(
                x_real, y_real,
                c=c_real, cmap=cmap, norm=norm,
                s=50, edgecolor="white", linewidth=0.6,
                zorder=2
            )
        else:
            sc = None


        # Only number real experiments, not recommendations
        real_indices = np.where(mask_real)[0]
        for k, idx in enumerate(real_indices, start=1):
            xi, yi = x[idx], y[idx]
            self.ax.text(
                xi + 0.04, yi + 0.04,
                str(k),
                fontsize=7, color="#222",
                ha="center", va="center",
                zorder=3
            )


        # Recommendation points (gray)
        if mask_rec.any():
            x_rec = x[mask_rec]
            y_rec = y[mask_rec]

            self.ax.scatter(
                x_rec, y_rec,
                color="#555555",           # dark gray
                s=50, edgecolor="white", linewidth=0.6,
                zorder=2
            )

            # Add r_i labels
            for j, (xr, yr) in enumerate(zip(x_rec, y_rec), start=1):
                self.ax.text(
                    xr + 0.04, yr + 0.04,
                    f"r$_{j}$",              # LaTeX subscript
                    fontsize=7, color="#222",
                    ha="center", va="center",
                    zorder=4
                )


        # X-axis limits with padding
        x_min, x_max = np.min(x), np.max(x)
        x_pad = 0.05 * (x_max - x_min) if x_max > x_min else 0.1
        self.ax.set_xlim(x_min - x_pad, x_max + x_pad)

        # Y-axis limits with padding
        y_min, y_max = np.min(y), np.max(y)
        y_pad = 0.05 * (y_max - y_min) if y_max > y_min else 0.1
        self.ax.set_ylim(y_min - y_pad, y_max + y_pad)

        # Colorbar (small, horizontal)
        if sc is not None and mask_real.any():
            self._cbar = self.fig.colorbar(
                sc,
                ax=self.ax,
                orientation="vertical",
                fraction=0.05,   # thickness relative to plot height
                pad=0.04         # distance from plot
            )
            self._cbar.set_label(self._target_name, fontsize=9, color="#333", labelpad=4)
            self._cbar.ax.tick_params(labelsize=8)
        else:
            self._cbar = None

        for spine in self._cbar.ax.spines.values():
            spine.set_color(SPINE_COLOR)

        # Cosmetics
        self.ax.set_title("Map of past experiments", fontsize=12, pad=8, color="#222")
        self.ax.set_xlabel("Experiment dimension 1", fontsize=9, color="#222", labelpad=6)
        self.ax.set_ylabel("Experiment dimension 2", fontsize=9, color="#222", labelpad=6)

        # Force ticks and make them smaller
        self.ax.tick_params(axis="x", labelsize=8, colors="#333")
        self.ax.tick_params(axis="y", labelsize=8, colors="#333")

        self.ax.grid(color=GRID_COLOR, linestyle="--", linewidth=0.8, alpha=0.6)
        self.ax.set_axisbelow(True)

        self.ax.axhline(0, color='#222', linewidth=1.0, linestyle="-", zorder=0)
        self.ax.axvline(0, color='#222', linewidth=1.0, linestyle="-", zorder=0)


        for side, spine in self.ax.spines.items():
            spine.set_color(SPINE_COLOR)
            spine.set_linewidth(1.0)

        self.canvas.draw_idle()


        self._click_annot = self.ax.annotate(
        "",
        xy=(0, 0),
        xytext=(12, 12),
        textcoords="offset points",
        fontsize=8,
        bbox=dict(
            boxstyle="round,pad=0.25",
            fc="white",
            ec="#666",
            alpha=0.9
        ),
        zorder=999,
        )
        self._click_annot.set_visible(False)


        # Connect click event (only once)
        if not hasattr(self, "_click_connected"):
            self.fig.canvas.mpl_connect("button_press_event", self._on_click)
            self._click_connected = True


    def _on_click(self, event):
        # Only react to clicks in the axes
        if event.inaxes != self.ax:
            return


        # If tooltip is visible, hide it on first click and return
        if hasattr(self, "_click_annot") and self._click_annot.get_visible():
            self._click_annot.set_visible(False)
            self.canvas.draw_idle()
            return

        df = getattr(self, "_projected_experiments", None)
        if df is None or df.empty or df.shape[1] < 2:
            return

        x_click, y_click = event.xdata, event.ydata

        # Extract PCA columns (last 2)
        pc1 = df.iloc[:, -2].to_numpy()
        pc2 = df.iloc[:, -1].to_numpy()

        # Compute nearest point in PCA space
        d2 = (pc1 - x_click)**2 + (pc2 - y_click)**2
        idx = int(np.argmin(d2))

        row = df.iloc[idx]

        # Build tooltip text (exclude PCA columns)
        cols = df.columns[:-2]
        text = "\n".join(f"{c}: {row[c]}" for c in cols)

        # Update tooltip annotation
        self._click_annot.xy = (pc1[idx], pc2[idx])
        self._click_annot.set_text(text)
        self._click_annot.set_visible(True)

        # Adjust position to avoid going out of bounds
        renderer = event.canvas.get_renderer()
        bbox = self._click_annot.get_window_extent(renderer=renderer)
        ax_bounds = self.ax.get_window_extent(renderer=renderer).bounds
        _, _, ax_right, ax_top = ax_bounds

        offset_x, offset_y = 12, 12
        if bbox.x1 > ax_right:
            offset_x = -bbox.width - 12
        if bbox.y1 > ax_top:
            offset_y = -bbox.height - 12

        self._click_annot.xytext = (offset_x, offset_y)
        self.canvas.draw_idle()
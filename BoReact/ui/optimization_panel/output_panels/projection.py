from __future__ import annotations
from typing import Dict, List

from BoReact.ui.qt import QWidget, QVBoxLayout, QComboBox, QSizePolicy, QHBoxLayout
from BoReact.ui.qt import Qt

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
        self._data: List[Dict[str, List[float]]] = {}
        self._objective = 'maximize'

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

        self.target_combo = QComboBox()
        self.target_combo.currentTextChanged.connect(self._on_param_changed)

        # Make it span full width
        self.target_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.target_combo.setFixedHeight(30)   # subtle, modern height
        self.target_combo.setMaximumWidth(275)   # ← tweak to taste
        self.target_combo.setEditable(True)
        le = self.target_combo.lineEdit()
        le.setReadOnly(True)  # user can’t type
        le.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # keep it clean (no extra frame on the line edit)
        le.setFrame(False)
        le.setStyleSheet("background: transparent; font-weight:300;") 
        
        # Minimal, palette-based style
        self.target_combo.setStyleSheet(f"""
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
        top.addWidget(self.target_combo, 1, Qt.AlignmentFlag.AlignVCenter)
        
        # Canvas (matplotlib)
        self.fig = Figure(figsize=(4, 3), constrained_layout=True)
        self.fig.set_facecolor("#FFFFFF")
        self.canvas = FigureCanvasQTAgg(self.fig)
        root.addWidget(self.canvas)
        root.addLayout(top)

        self.ax = self.fig.add_subplot(111)

        self._draw_empty()

    # ────────────────────── Public API ───────────────────── #
    def run(self, results: Dict[str, object]):
        cov: List[Dict[str, List[float]]] = (results or {}).get("coverage", {}) or {}
        self._target_names = (results or {}).get("meta", {}).get("target", "Target")
        self._objective = results.get('objective', None)
        self._data = cov

        if self._objective is None:
            self._objective = "maximize" 
        else:
            self._objective = self._objective.get(self._target_names[0], "maximize")

        # Populate combo from target names
        items = self._target_names if cov else []

        self.target_combo.blockSignals(True)
        self.target_combo.clear()
        self.target_combo.addItems(items)
        self.target_combo.blockSignals(False)
        
        # Default selection
        self._current = items[0] if items else None
        if self._current:
            self.target_combo.setCurrentText(self._current)
            self._plot_for_target(self._current)
        else:
            self._draw_empty()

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
    
    def _on_param_changed(self, name: str):
        self._current = name
        self._plot_for_target(name)
    
    def _plot_for_target(self, name: str):
        self.target_combo.setVisible(True)
        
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
        
        x = np.array(self._data[name].get("x") or [])
        y = np.array(self._data[name].get("y") or [])
        c_raw = self._data[name].get("c") or []
        c = np.array([v if v is not None else np.nan for v in c_raw], dtype=float)
        
        self._projected_experiments = self._data[name].get("experimental")

        # Missing historical outcomes are not recommendations.
        mask_rec = np.arange(len(c)) >= self._data[name]["history_count"]
        mask_real = ~mask_rec & np.isfinite(c)

        if len(x) == 0 or len(y) == 0:
            self._draw_empty("A 2D map needs two independently\nvarying parameters.")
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
        for idx in real_indices:
            xi, yi = x[idx], y[idx]
            self.ax.text(
                xi + 0.04, yi + 0.04,
                str(idx + 1),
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
            self._cbar.set_label(name, fontsize=9, color="#333", labelpad=4)
            self._cbar.ax.tick_params(labelsize=8)
        else:
            self._cbar = None

        if self._cbar is not None:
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
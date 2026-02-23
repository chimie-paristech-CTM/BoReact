# utils.py
from BoReact.ui.qt import Qt, QTimer, QRectF, QObject, Signal
from BoReact.ui.qt import QWidget
from BoReact.ui.qt import QPainter, QColor
import matplotlib.pyplot as plt


class Spinner(QWidget):
    """
    A simple round throbbing spinner.
    Call .start()/.stop() to show or hide the animation.
    """
    def __init__(self, parent=None, line_count=12, line_length=8, line_width=3, inner_radius=10, color=Qt.GlobalColor.black):
        super().__init__(parent)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._rotate)
        self._angle = 0
        self._lines = line_count
        self._length = line_length
        self._width  = line_width
        self._radius = inner_radius
        self._color  = QColor(color)
        size = (self._radius + self._length) * 2
        self.setFixedSize(size, size)
        self.hide()

    def start(self, interval=100):
        self._timer.start(interval)
        self.show()

    def stop(self):
        self._timer.stop()
        self.hide()

    def _rotate(self):
        self._angle = (self._angle + (360 / self._lines)) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = self.rect().center()
        for i in range(self._lines):
            alpha = int(255 * (i + 1) / self._lines)
            painter.setPen(Qt.PenStyle.NoPen)
            c = QColor(self._color)
            c.setAlpha(alpha)
            painter.setBrush(c)
            painter.save()
            painter.translate(center)
            painter.rotate(self._angle - (360 / self._lines) * i)
            painter.drawRoundedRect(
                QRectF(self._radius, -self._width/2, self._length, self._width),
                self._width/2, self._width/2
            )
            painter.restore()


class Worker(QObject):
    """
    Runs a blocking function in a QThread and
    emits `finished(result)` or `error(exception)`.
    """
    finished = Signal(object)
    error    = Signal(Exception)

    def __init__(self, fn, kwargs: dict):
        super().__init__()
        self.fn     = fn
        self.kwargs = kwargs

    def run(self):
        try:
            result = self.fn(**self.kwargs)
        except Exception as e:
            self.error.emit(e)
        else:
            self.finished.emit(result)



def apply_plot_style():
    # Reset any previously applied styles
    plt.rcdefaults()

    # --- Grid & spines & backgrounds ---
    # Reset to defaults first
    plt.rcdefaults()

    # — Spine visibility —
    plt.rcParams.update({
        "axes.spines.top":      False,
        "axes.spines.right":    False,
        "axes.spines.left":     False,
        "axes.spines.bottom":   False,
    })

    # — Grid on all axes —
    plt.rcParams["axes.grid"]        = True
    plt.rcParams["grid.color"]       = "#ECEFF1"  # valid key!
    plt.rcParams["grid.linestyle"]   = "-"
    plt.rcParams["grid.linewidth"]   = 0.5

    # — Background colors —
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"]   = "white"

    # — Text & legend —
    plt.rcParams["font.size"]        = 12
    plt.rcParams["legend.frameon"]   = False



from matplotlib.backends.backend_qtagg import NavigationToolbar2QT

class MiniToolbar(NavigationToolbar2QT):
    # only keep “Home” (reset), “Back” (undo), and “Zoom”
    toolitems = [
        ti for ti in NavigationToolbar2QT.toolitems
        if ti[0] in ("Home", "Back", "Pan", "Zoom")
    ]
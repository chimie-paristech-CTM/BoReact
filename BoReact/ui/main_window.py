import sys
from BoReact.ui.qt import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QMessageBox, QHBoxLayout, QStackedWidget,
    QToolButton, QButtonGroup, QProgressDialog  
)
from BoReact.ui.qt      import Qt, QThread, QSize, QTimer, QObject, Signal 
from BoReact.ui.qt      import QPalette, QColor, QIcon, QFont

from BoReact.utils import resource_path
from BoReact.ui.optimization_panel.bayesian_panel import BayesianOptPanel
import subprocess
import os

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BoReact")
        self._build_ui()

    def _build_ui(self):
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # # Style for toggle state
        # sidebar.setStyleSheet("""
        #     QWidget { background-color: #F5F5F5; }
        #     QToolButton {
        #         border: none;
        #         background: transparent;
        #         padding: 8px;
        #         border-radius: 8px;
        #     }
        #     QToolButton:checked {
        #         background-color: #d0d0d0;
        #     }
        # """)

        # sb_layout.addStretch()
        # sb_layout.addStretch()
        # layout.addWidget(sidebar)


        # Stacked panel area
        self.stack = QStackedWidget()
        self.bayes_panel    = BayesianOptPanel()
        self.stack.addWidget(self.bayes_panel)

        layout.addWidget(self.stack)

        self.setCentralWidget(container)

        # # Connect buttons
        # btn_bayes.clicked.connect(   lambda: self.stack.setCurrentWidget(self.bayes_panel))





if __name__ == '__main__':
    app = QApplication(sys.argv)

    # ─── 2) Switch to Fusion style ─────────────────────────────────────────────
    app.setStyle("Fusion")

    # ─── 3) Build a modern, minimal custom palette ────────────────────────────
    palette = QPalette()

    # ––– Light greys for backgrounds –––––––––––––––––––––––––––––––––––––––––
    palette.setColor(QPalette.ColorRole.Window,        QColor("#FBFFFE"))
    palette.setColor(QPalette.ColorRole.Base,          QColor("#FBFFFE"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#DEFAF4"))

    # ––– Dark grey for text & window titles –––––––––––––––––––––––––––––––––
    palette.setColor(QPalette.ColorRole.WindowText,    QColor("#212121"))
    palette.setColor(QPalette.ColorRole.Text,          QColor("#212121"))
    palette.setColor(QPalette.ColorRole.ToolTipText,   QColor("#5B2EFF"))

    # ––– Vivid blue for buttons & links –––––––––––––––––––––––––––––––––––––
    palette.setColor(QPalette.ColorRole.Button,        QColor("#FFE6FF"))
    palette.setColor(QPalette.ColorRole.ButtonText,    QColor("#313131"))
    palette.setColor(QPalette.ColorRole.Link,          QColor("#FFFFFF"))

    # ––– Orange highlight for selections –––––––––––––––––––––––––––––––––––––
    palette.setColor(QPalette.ColorRole.Highlight,     QColor("#FA65C1"))
    palette.setColor(QPalette.ColorRole.HighlightedText,QColor("#FFFFFF"))

    # ––– Subtle disabled state –––––––––––––––––––––––––––––––––––––––––––––
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text,       QColor("#9E9E9E"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#9E9E9E"))

    # ─── Set the global font ───────────────────────────────
    default_font = QFont("Montserrat", 9)       # pick your desired point-size
    default_font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(default_font)


    app.setPalette(palette)
    icon_path = resource_path('BoReact', 'ui', 'icons', 'app.ico')
    icon = QIcon(str(icon_path))

    app.setWindowIcon(icon)

    win = MainWindow()
    win.showMaximized()
    win.setWindowIcon(icon)
    sys.exit(app.exec())

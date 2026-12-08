# qt_imports.py
# One-stop PyQt6 imports (deduplicated) + compatibility aliases.

# ----------------------------
# QtCore
# ----------------------------
from PySide6.QtCore import (
    Qt,
    QObject,
    QThread,
    QTimer,
    QSize,
    QEvent,
    QRectF,
    QCoreApplication,
    QProcess,
    QProcessEnvironment,
    QLocale,
    QStandardPaths,
    QSettings,
    QRegularExpression,
    QAbstractTableModel,
    QModelIndex,
    Signal,
    Slot,
    Property,
)

# ----------------------------
# QtGui
# ----------------------------
from PySide6.QtGui import (
    QPalette,
    QColor,
    QIcon,
    QPixmap,
    QImage,
    QFont,
    QPainter,
    QDoubleValidator,
    QIntValidator,
    QRegularExpressionValidator,
    QGuiApplication,
)

# ----------------------------
# QtWidgets
# ----------------------------
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QSplitter,
    QScrollArea,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QPushButton,
    QLabel,
    QMessageBox,
    QDialog,
    QStackedWidget,
    QToolButton,
    QButtonGroup,
    QProgressDialog,
    QSizePolicy,
    QGroupBox,
    QFrame,
    QCheckBox,
    QLineEdit,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView, 
    QComboBox,
    QFormLayout,
    QFileDialog,
    QRadioButton,
    QProgressBar,
    QAbstractItemView,
    QListWidget,
    QListView,
    QListWidgetItem,
    QTableView,
    QDoubleSpinBox,
    QTabBar,
    QTreeWidget,
    QTreeWidgetItem,
    QSpacerItem,
    QDialogButtonBox,
)

# ----------------------------
# Convenience: common stdlib used alongside PyQt
# ----------------------------
import sys

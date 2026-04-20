# gui/app.py

import sys
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QSplitter
from PyQt6.QtCore import Qt, pyqtSignal, QObject, QTimer
from PyQt6.QtGui import QFont

from gui.dashboard import DashboardWidget
from gui.settings_panel import SettingsPanelWidget
from gui.alert_log import AlertLogWidget
from monitor_engine import MonitorEngine


class SignalBus(QObject):
    alert_received   = pyqtSignal(dict)
    trendline_update = pyqtSignal(dict)
    status_changed   = pyqtSignal(str)
    table_update     = pyqtSignal(list)   # ← 추가


signal_bus = SignalBus()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DTS_Alert")
        self.setMinimumSize(900, 480)
        self.resize(1100, 580)

        # 엔진 생성
        self.engine = MonitorEngine(signal_bus)

        self._setup_ui()
        self._apply_style()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        self.top_splitter = QSplitter(Qt.Orientation.Horizontal)

        self.dashboard = DashboardWidget(signal_bus, self.engine)   # ← engine 전달
        self.settings  = SettingsPanelWidget(signal_bus, self.dashboard)

        self.settings.setMinimumWidth(260)
        self.settings.setMaximumWidth(320)

        self.top_splitter.addWidget(self.dashboard)
        self.top_splitter.addWidget(self.settings)
        self.top_splitter.setStretchFactor(0, 1)
        self.top_splitter.setStretchFactor(1, 0)

        self.alert_log = AlertLogWidget(signal_bus)
        self.alert_log.setMinimumHeight(120)
        self.alert_log.setMaximumHeight(160)

        self.v_splitter = QSplitter(Qt.Orientation.Vertical)
        self.v_splitter.addWidget(self.top_splitter)
        self.v_splitter.addWidget(self.alert_log)
        self.v_splitter.setStretchFactor(0, 1)
        self.v_splitter.setStretchFactor(1, 0)

        main_layout.addWidget(self.v_splitter)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._fix_splitter_sizes)

    def _fix_splitter_sizes(self):
        total = self.top_splitter.width()
        settings_w  = 280
        dashboard_w = max(total - settings_w, 400)
        self.top_splitter.setSizes([dashboard_w, settings_w])

        total_v = self.v_splitter.height()
        log_h   = 140
        dash_h  = max(total_v - log_h, 300)
        self.v_splitter.setSizes([dash_h, log_h])

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #f5f5f5; }
            QSplitter::handle { background-color: #ddd; }
        """)


def run_app():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 9))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

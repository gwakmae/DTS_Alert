# gui/alert_log.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QPushButton
)
from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QColor, QFont
from datetime import datetime


class AlertLogWidget(QWidget):
    def __init__(self, signal_bus):
        super().__init__()
        self.signal_bus = signal_bus
        self.signal_bus.alert_received.connect(self._on_alert)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # 헤더
        header = QHBoxLayout()
        title = QLabel("🔔  알림 로그")
        title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        btn_clear = QPushButton("🗑  초기화")
        btn_clear.setFixedSize(80, 26)
        btn_clear.clicked.connect(self._clear_log)
        btn_clear.setStyleSheet("""
            QPushButton {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-size: 11px;
                color: #555;
            }
            QPushButton:hover { background-color: #e0e0e0; }
        """)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(btn_clear)
        layout.addLayout(header)

        # 테이블
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "시각 (KST)", "종목", "등급", "추세선 종류", "거리", "상태"
        ])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                border-radius: 4px;
                gridline-color: #eee;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #f3e5f5;
                padding: 5px;
                border: none;
                border-bottom: 1px solid #ccc;
                font-weight: bold;
            }
            QTableWidget::item { padding: 3px 8px; }
        """)
        layout.addWidget(self.table)

    @pyqtSlot(dict)
    def _on_alert(self, data: dict):
        # 중복 방지 — 같은 종목+등급이 이미 맨 위에 있으면 스킵
        if self.table.rowCount() > 0:
            last_sym   = self.table.item(0, 1)
            last_grade = self.table.item(0, 2)
            if last_sym and last_grade:
                if (last_sym.text()   == data.get('symbol', '') and
                    last_grade.text() == data.get('grade',  '')):
                    return

        now_str  = datetime.now().strftime("%H:%M:%S")
        tl_desc  = data.get('tl_desc',   '')
        dist_str = data.get('dist_str',  f"{data.get('dist_pct', 0):.3f}%")
        strategy = data.get('strategy',  '')

        self.table.insertRow(0)
        items = [
            now_str,
            data.get('symbol', ''),
            data.get('grade',  ''),
            tl_desc,
            dist_str,
            strategy,
        ]
        for j, val in enumerate(items):
            item = QTableWidgetItem(val)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            # 등급별 색상
            if j == 2:
                grade = data.get('grade', '')
                if grade == 'S':
                    item.setForeground(QColor("#d32f2f"))
                    item.setBackground(QColor("#ffebee"))
                elif grade == 'A':
                    item.setForeground(QColor("#f57c00"))
                    item.setBackground(QColor("#fff8e1"))
                else:
                    item.setForeground(QColor("#388e3c"))
                    item.setBackground(QColor("#f1f8e9"))

            self.table.setItem(0, j, item)

        # 최대 100개 유지
        while self.table.rowCount() > 100:
            self.table.removeRow(self.table.rowCount() - 1)

    def _clear_log(self):
        self.table.setRowCount(0)

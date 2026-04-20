# gui/dashboard.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QColor

# ── 색상 ──────────────────────────────────────────────────────────
COLOR_ALERT  = QColor("#ffcccc")
COLOR_NEAR   = QColor("#fff3cc")
COLOR_NORMAL = QColor("#ffffff")


class DashboardWidget(QWidget):
    def __init__(self, signal_bus, engine):
        super().__init__()
        self.signal_bus = signal_bus
        self.engine     = engine   # MonitorEngine 참조

        self._setup_ui()
        self._setup_timer()

        # 테이블 갱신 신호 연결
        self.signal_bus.table_update.connect(self._on_table_update)
        self.signal_bus.status_changed.connect(self._on_status_changed)

    # ── UI 구성 ───────────────────────────────────────────────────
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # 툴바
        toolbar = QHBoxLayout()

        self.btn_start  = QPushButton("▶  시작")
        self.btn_stop   = QPushButton("■  중지")
        self.btn_rescan = QPushButton("🔄  Range 읽기")
        self.lbl_status = QLabel("⏸ 대기 중")

        self.btn_start.setFixedSize(90, 32)
        self.btn_stop.setFixedSize(90, 32)
        self.btn_rescan.setFixedSize(110, 32)
        self.btn_stop.setEnabled(False)
        self.btn_rescan.setEnabled(False)

        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_rescan.clicked.connect(self._on_rescan)

        toolbar.addWidget(self.btn_start)
        toolbar.addWidget(self.btn_stop)
        toolbar.addWidget(self.btn_rescan)
        toolbar.addSpacing(12)
        toolbar.addWidget(self.lbl_status)
        toolbar.addStretch()

        self.lbl_market = QLabel("● 장 마감")
        self.lbl_market.setStyleSheet("font-size: 12px; color: #e53935;")
        toolbar.addWidget(self.lbl_market)

        layout.addLayout(toolbar)

        # 테이블
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "종목", "등급", "현재가", "추세선값", "거리", "위/아래"
        ])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                border-radius: 4px;
                gridline-color: #eee;
                font-size: 13px;
            }
            QHeaderView::section {
                background-color: #e8f0fe;
                padding: 6px;
                border: none;
                border-bottom: 1px solid #ccc;
                font-weight: bold;
            }
            QTableWidget::item { padding: 4px 8px; }
        """)

        self.lbl_empty = QLabel("추세선 접근 중인 종목 없음\n백그라운드에서 수치 체크 중...")
        self.lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty.setStyleSheet("color: #aaa; font-size: 13px; padding: 40px;")

        layout.addWidget(self.lbl_empty)
        layout.addWidget(self.table)
        self.table.hide()

        self._apply_toolbar_style()

    def _apply_toolbar_style(self):
        self.btn_start.setStyleSheet("""
            QPushButton {
                background-color: #1a73e8; color: white;
                border: none; border-radius: 4px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover    { background-color: #1558b0; }
            QPushButton:disabled { background-color: #aaa; }
        """)
        self.btn_stop.setStyleSheet("""
            QPushButton {
                background-color: #e53935; color: white;
                border: none; border-radius: 4px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton:hover    { background-color: #b71c1c; }
            QPushButton:disabled { background-color: #aaa; }
        """)
        self.btn_rescan.setStyleSheet("""
            QPushButton {
                background-color: #43a047; color: white;
                border: none; border-radius: 4px;
                font-size: 12px; font-weight: bold;
            }
            QPushButton:hover    { background-color: #2e7d32; }
            QPushButton:disabled { background-color: #aaa; }
        """)
        self.lbl_status.setStyleSheet("font-size: 13px; color: #555;")

    # ── 타이머 (1초마다 알림 체크) ───────────────────────────────
    def _setup_timer(self):
        self.timer = QTimer()
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.engine.check_alerts)

        self.market_timer = QTimer()
        self.market_timer.setInterval(10000)
        self.market_timer.timeout.connect(self._update_market_label)
        self.market_timer.start()

    # ── 버튼 이벤트 ───────────────────────────────────────────────
    def _on_start(self):
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.btn_rescan.setEnabled(True)
        self.engine.start()
        self.timer.start()

    def _on_stop(self):
        self.engine.stop()
        self.timer.stop()
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.btn_rescan.setEnabled(False)
        self.table.hide()
        self.lbl_empty.show()

    def _on_rescan(self):
        self.btn_rescan.setEnabled(False)
        self.engine.reload_ranges()
        self.btn_rescan.setEnabled(True)

    # ── 상태 텍스트 갱신 ─────────────────────────────────────────
    @pyqtSlot(str)
    def _on_status_changed(self, msg: str):
        self.lbl_status.setText(msg)
        if "🟢" in msg:
            self.lbl_status.setStyleSheet(
                "font-size: 13px; color: #1a73e8; font-weight: bold;"
            )
        elif "🟡" in msg:
            self.lbl_status.setStyleSheet(
                "font-size: 13px; color: #f57c00; font-weight: bold;"
            )
        elif "⏸" in msg or "에러" in msg:
            self.lbl_status.setStyleSheet(
                "font-size: 13px; color: #e53935; font-weight: bold;"
            )

    # ── 장 오픈/마감 표시 ─────────────────────────────────────────
    def _update_market_label(self):
        if not self.engine.trendlines:
            return
        import MetaTrader5 as mt5
        from config import SYMBOLS
        any_open = any(
            (lambda i: i is not None and i.trade_mode != mt5.SYMBOL_TRADE_MODE_DISABLED)
            (mt5.symbol_info(s))
            for s in SYMBOLS
            if self.engine.active_symbols.get(s, True)
        )
        if any_open:
            self.lbl_market.setText("● 장 오픈")
            self.lbl_market.setStyleSheet("font-size: 12px; color: #1a73e8;")
        else:
            self.lbl_market.setText("● 장 마감")
            self.lbl_market.setStyleSheet("font-size: 12px; color: #e53935;")

    # ── 테이블 갱신 (engine에서 신호 수신) ───────────────────────
    @pyqtSlot(list)
    def _on_table_update(self, rows: list):
        if not rows:
            self.table.hide()
            self.lbl_empty.show()
            return

        # display_distance 필터 적용
        rows = [r for r in rows if r['dist_pct'] <= self.engine.display_distance]

        if not rows:
            self.table.hide()
            self.lbl_empty.show()
            return

        self.lbl_empty.hide()
        self.table.show()
        self.table.setRowCount(len(rows))

        for i, r in enumerate(rows):
            vals = [
                r['symbol'],
                r['grade'],
                f"{r['price']:,.2f}",
                f"{r['line_val']:,.2f}",
                r['dist_str'],
                r['position'],
            ]
            for j, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                if r['alert']:
                    item.setBackground(COLOR_ALERT)
                elif r['near']:
                    item.setBackground(COLOR_NEAR)
                else:
                    item.setBackground(COLOR_NORMAL)

                if j == 1:
                    if r['grade'] == 'S':
                        item.setForeground(QColor("#d32f2f"))
                    elif r['grade'] == 'A':
                        item.setForeground(QColor("#f57c00"))
                    else:
                        item.setForeground(QColor("#388e3c"))

                if j == 5:
                    if "위" in r['position']:
                        item.setForeground(QColor("#1a73e8"))
                    else:
                        item.setForeground(QColor("#e53935"))

                self.table.setItem(i, j, item)

    # ── 외부 설정 변경 (settings_panel → engine 전달) ────────────
    def set_alert_distance(self, val: float):
        self.engine.set_alert_distance(val)

    def set_display_distance(self, val: float):
        self.engine.display_distance = val

    def set_grade_filter(self, val: str):
        self.engine.set_grade_filter(val)

    def set_symbol_active(self, symbol: str, active: bool):
        self.engine.set_symbol_active(symbol, active)

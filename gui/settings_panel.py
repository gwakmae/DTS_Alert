# gui/settings_panel.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QSlider, QGroupBox, QCheckBox, QRadioButton,
    QButtonGroup, QScrollArea, QSizePolicy, QPushButton
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from config import SYMBOLS
import monitor as mon

# 주말에도 거래되는 종목
WEEKEND_SYMBOLS = {"BTCUSD"}


class SettingsPanelWidget(QWidget):
    def __init__(self, signal_bus, dashboard):
        super().__init__()
        self.signal_bus = signal_bus
        self.dashboard  = dashboard
        self.setMinimumWidth(260)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self._setup_ui()
        self._apply_style()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # 타이틀
        title = QLabel("⚙️  설정")
        title.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        title.setContentsMargins(8, 6, 8, 4)
        outer.addWidget(title)

        # 스크롤 영역
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)

        content = QWidget()
        layout  = QVBoxLayout(content)
        layout.setContentsMargins(8, 4, 8, 8)
        layout.setSpacing(10)

        # ── 테이블 표시 범위 ───────────────────────────────────────
        grp_display = QGroupBox("테이블 표시 범위 (%)")
        grp_display.setMinimumHeight(90)
        gl = QVBoxLayout(grp_display)
        gl.setSpacing(4)

        row1 = QHBoxLayout()
        self.slider_display = QSlider(Qt.Orientation.Horizontal)
        self.slider_display.setMinimum(10)
        self.slider_display.setMaximum(500)
        self.slider_display.setValue(100)
        self.lbl_display = QLabel("1.00%")
        self.lbl_display.setFixedWidth(48)
        self.lbl_display.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider_display.valueChanged.connect(self._on_display_changed)
        row1.addWidget(self.slider_display)
        row1.addWidget(self.lbl_display)
        gl.addLayout(row1)

        hint = QLabel("이 범위 이내 추세선만 테이블에 표시\n백그라운드 모니터링은 전체 추세선 대상")
        hint.setStyleSheet("color: #888; font-size: 11px;")
        hint.setWordWrap(True)
        gl.addWidget(hint)
        layout.addWidget(grp_display)

        # ── 텔레그램 알림 거리 ────────────────────────────────────
        grp_dist = QGroupBox("텔레그램 알림 거리 (%)")
        grp_dist.setMinimumHeight(65)
        dl = QVBoxLayout(grp_dist)
        dl.setSpacing(4)

        row2 = QHBoxLayout()
        self.slider_dist = QSlider(Qt.Orientation.Horizontal)
        self.slider_dist.setMinimum(5)
        self.slider_dist.setMaximum(200)
        self.slider_dist.setValue(15)
        self.lbl_dist = QLabel("0.15%")
        self.lbl_dist.setFixedWidth(48)
        self.lbl_dist.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider_dist.valueChanged.connect(self._on_dist_changed)
        row2.addWidget(self.slider_dist)
        row2.addWidget(self.lbl_dist)
        dl.addLayout(row2)
        layout.addWidget(grp_dist)

        # ── 알림 쿨다운 ───────────────────────────────────────────
        grp_cool = QGroupBox("알림 쿨다운 (분)")
        grp_cool.setMinimumHeight(65)
        cl = QVBoxLayout(grp_cool)
        cl.setSpacing(4)

        row3 = QHBoxLayout()
        self.slider_cool = QSlider(Qt.Orientation.Horizontal)
        self.slider_cool.setMinimum(5)
        self.slider_cool.setMaximum(120)
        self.slider_cool.setValue(30)
        self.lbl_cool = QLabel("30분")
        self.lbl_cool.setFixedWidth(48)
        self.lbl_cool.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider_cool.valueChanged.connect(self._on_cool_changed)
        row3.addWidget(self.slider_cool)
        row3.addWidget(self.lbl_cool)
        cl.addLayout(row3)
        layout.addWidget(grp_cool)

        # ── 등급 필터 ─────────────────────────────────────────────
        grp_grade = QGroupBox("등급 필터")
        grp_grade.setMinimumHeight(100)
        grl = QVBoxLayout(grp_grade)
        grl.setSpacing(4)

        self.grade_group = QButtonGroup(self)
        self.rb_all = QRadioButton("전체 (S + A + B)")
        self.rb_sa  = QRadioButton("S + A 등급만")
        self.rb_s   = QRadioButton("S 등급만")
        self.rb_all.setChecked(True)

        for rb in (self.rb_all, self.rb_sa, self.rb_s):
            rb.setMinimumHeight(24)
            self.grade_group.addButton(rb)
            grl.addWidget(rb)

        self.rb_all.toggled.connect(lambda c: c and self.dashboard.set_grade_filter("전체"))
        self.rb_sa.toggled.connect( lambda c: c and self.dashboard.set_grade_filter("S+A"))
        self.rb_s.toggled.connect(  lambda c: c and self.dashboard.set_grade_filter("S"))
        layout.addWidget(grp_grade)

        # ── 종목 ON/OFF ───────────────────────────────────────────
        grp_sym = QGroupBox("종목 ON / OFF")
        grp_sym.setMinimumHeight(len(SYMBOLS) * 28 + 90)
        sl = QVBoxLayout(grp_sym)
        sl.setSpacing(4)

        # 빠른 선택 버튼 3개
        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)

        btn_all_on  = QPushButton("전체 선택")
        btn_all_off = QPushButton("전체 해제")
        btn_weekend = QPushButton("주말 모드")

        for btn in (btn_all_on, btn_all_off, btn_weekend):
            btn.setFixedHeight(26)
            btn_row.addWidget(btn)

        btn_all_on.clicked.connect(self._select_all)
        btn_all_off.clicked.connect(self._deselect_all)
        btn_weekend.clicked.connect(self._select_weekend)

        btn_all_on.setStyleSheet("""
            QPushButton {
                background-color: #1a73e8; color: white;
                border: none; border-radius: 4px; font-size: 11px;
            }
            QPushButton:hover { background-color: #1558b0; }
        """)
        btn_all_off.setStyleSheet("""
            QPushButton {
                background-color: #757575; color: white;
                border: none; border-radius: 4px; font-size: 11px;
            }
            QPushButton:hover { background-color: #424242; }
        """)
        btn_weekend.setStyleSheet("""
            QPushButton {
                background-color: #f57c00; color: white;
                border: none; border-radius: 4px; font-size: 11px;
            }
            QPushButton:hover { background-color: #e65100; }
        """)

        sl.addLayout(btn_row)

        # 종목 체크박스
        self.sym_checks = {}
        for sym in SYMBOLS:
            cb = QCheckBox(sym)
            cb.setChecked(True)
            cb.setMinimumHeight(24)
            cb.stateChanged.connect(
                lambda state, s=sym: self.dashboard.set_symbol_active(
                    s, state == Qt.CheckState.Checked.value
                )
            )
            self.sym_checks[sym] = cb
            sl.addWidget(cb)

        layout.addWidget(grp_sym)
        layout.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    # ── 빠른 선택 버튼 콜백 ───────────────────────────────────────
    def _select_all(self):
        """전체 선택"""
        for sym, cb in self.sym_checks.items():
            cb.setChecked(True)

    def _deselect_all(self):
        """전체 해제"""
        for sym, cb in self.sym_checks.items():
            cb.setChecked(False)

    def _select_weekend(self):
        """주말 모드 — BTCUSD만 ON, 나머지 OFF"""
        for sym, cb in self.sym_checks.items():
            cb.setChecked(sym in WEEKEND_SYMBOLS)

    # ── 슬라이더 콜백 ─────────────────────────────────────────────
    def _on_display_changed(self, val: int):
        pct = val / 100.0
        self.lbl_display.setText(f"{pct:.2f}%")
        self.dashboard.set_display_distance(pct)

    def _on_dist_changed(self, val: int):
        pct = val / 100.0
        self.lbl_dist.setText(f"{pct:.2f}%")
        self.dashboard.set_alert_distance(pct)

    def _on_cool_changed(self, val: int):
        self.lbl_cool.setText(f"{val}분")
        mon.COOLDOWN_SEC = val * 60
        self.dashboard.engine._ALERT_LOG_COOLDOWN = val * 60

    def _apply_style(self):
        self.setStyleSheet("""
            QGroupBox {
                font-weight: bold;
                font-size: 12px;
                border: 1px solid #ddd;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: #fafafa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                padding: 0 4px;
                color: #333;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #ddd;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #1a73e8;
                border: none;
                width: 14px;
                height: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }
            QSlider::sub-page:horizontal {
                background: #1a73e8;
                border-radius: 2px;
            }
            QCheckBox    { font-size: 12px; padding: 2px 4px; }
            QRadioButton { font-size: 12px; padding: 2px 4px; }
            QScrollArea  { background: transparent; }
        """)

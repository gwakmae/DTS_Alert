# monitor_engine.py

import threading
from datetime import datetime, timezone, timedelta

import MetaTrader5 as mt5
import pandas as pd

from config import SYMBOLS, ALERT_DISTANCE_PCT
from scanner import scan, init_mt5, shutdown_mt5
from monitor import calc_trendline_now, get_current_price
from alert import send_alert

# ── KST 시간대 ────────────────────────────────────────────────────
KST = timezone(timedelta(hours=9))

# ── MT5 Files 경로 ────────────────────────────────────────────────
MT5_FILES_PATH = (
    "C:\\Users\\gwakm\\AppData\\Roaming\\MetaQuotes\\Terminal\\"
    "D0E8209F77C8CF37AD8BF550E51FF075\\MQL5\\Files\\DTS_ranges.csv"
)

# ── 시작 후 알림 억제 시간 (초) ───────────────────────────────────
WARMUP_SEC = 180   # 3분


def is_symbol_tradable(symbol: str) -> bool:
    info = mt5.symbol_info(symbol)
    if info is None:
        return False
    return info.trade_mode != mt5.SYMBOL_TRADE_MODE_DISABLED


class MonitorEngine:
    def __init__(self, signal_bus):
        self.signal_bus          = signal_bus
        self.trendlines          = {}
        self.ranges              = {}
        self._prev_ranges        = {}
        self._rescan_times       = {}
        self.active_symbols      = {s: True for s in SYMBOLS}
        self.alert_distance      = ALERT_DISTANCE_PCT
        self.display_distance    = 1.0        # ← 추가
        self.grade_filter        = "전체"
        self.monitoring          = False
        self._alert_sent         = {}
        self._ALERT_LOG_COOLDOWN = 60 * 30    # 기본 30분
        self._start_time         = None

        self.signal_bus.status_changed.connect(self._on_status_changed)

    def _on_status_changed(self, msg: str):
        pass

    # ── CSV 레인지 로드 ───────────────────────────────────────────
    def _load_csv_ranges(self):
        try:
            df = pd.read_csv(MT5_FILES_PATH)
            for _, row in df.iterrows():
                sym = str(row['symbol']).strip()
                self.ranges[sym] = {
                    "high": float(row['high']),
                    "low" : float(row['low'])
                }
        except Exception:
            pass

        for sym in SYMBOLS:
            if sym not in self.ranges:
                self.ranges[sym] = {"high": 99999999, "low": 0}

    # ── 모니터링 시작 ─────────────────────────────────────────────
    def start(self):
        if self.monitoring:
            return
        self.monitoring  = True
        self._start_time = datetime.now()
        self._alert_sent = {}
        self.signal_bus.status_changed.emit("🟡 스캔 중...")
        threading.Thread(target=self._run_scan, daemon=True).start()

    def _run_scan(self):
        try:
            init_mt5()
            self._load_csv_ranges()

            for sym, rng in self.ranges.items():
                if self.active_symbols.get(sym, True):
                    tls = scan(sym, rng['high'], rng['low'])
                    self.trendlines[sym] = tls
                    self.signal_bus.trendline_update.emit({
                        "symbol": sym, "trendlines": tls
                    })

            self._start_time  = datetime.now()
            self._prev_ranges = {k: dict(v) for k, v in self.ranges.items()}
            self.signal_bus.status_changed.emit("🟢 모니터링 중")

        except Exception as e:
            self.signal_bus.status_changed.emit(f"에러: {e}")

    # ── 모니터링 중지 ─────────────────────────────────────────────
    def stop(self):
        self.monitoring    = False
        self._start_time   = None
        self._rescan_times = {}
        shutdown_mt5()
        self.signal_bus.status_changed.emit("⏸ 중지됨")

    # ── Range 재로드 — 변경된 종목만 재스캔 ──────────────────────
    def reload_ranges(self):
        if not self.monitoring:
            return
        self.signal_bus.status_changed.emit("🟡 Range 확인 중...")

        def _reload():
            try:
                self._load_csv_ranges()

                # 변경된 종목 감지
                changed = []
                for sym, rng in self.ranges.items():
                    prev = self._prev_ranges.get(sym)
                    if prev is None:
                        changed.append(sym)
                    elif (abs(prev['high'] - rng['high']) > 0.01 or
                          abs(prev['low']  - rng['low'])  > 0.01):
                        changed.append(sym)

                if not changed:
                    self.signal_bus.status_changed.emit("🟢 모니터링 중  (변경 없음)")
                    return

                # 변경된 종목만 재스캔
                self.signal_bus.status_changed.emit(
                    f"🟡 재스캔 중: {', '.join(changed)}"
                )
                for sym in changed:
                    rng = self.ranges[sym]
                    if self.active_symbols.get(sym, True):
                        tls = scan(sym, rng['high'], rng['low'])
                        self.trendlines[sym] = tls
                        self.signal_bus.trendline_update.emit({
                            "symbol": sym, "trendlines": tls
                        })

                        # 해당 종목 알림 쿨다운만 초기화
                        keys_to_del = [
                            k for k in self._alert_sent if k.startswith(sym)
                        ]
                        for k in keys_to_del:
                            del self._alert_sent[k]

                        # 해당 종목 워밍업 시작
                        self._rescan_times[sym] = datetime.now()

                self._prev_ranges = {k: dict(v) for k, v in self.ranges.items()}
                self.signal_bus.status_changed.emit(
                    f"🟢 모니터링 중  ({', '.join(changed)} 재스캔 완료)"
                )

            except Exception as e:
                self.signal_bus.status_changed.emit(f"에러: {e}")

        threading.Thread(target=_reload, daemon=True).start()

    # ── 워밍업 체크 ───────────────────────────────────────────────
    def _is_warming_up(self, symbol: str) -> bool:
        now = datetime.now()
        rescan_t = self._rescan_times.get(symbol)
        if rescan_t and (now - rescan_t).total_seconds() < WARMUP_SEC:
            return True
        if self._start_time and (now - self._start_time).total_seconds() < WARMUP_SEC:
            return True
        return False

    # ── 위치 설명 ─────────────────────────────────────────────────
    def _get_position_desc(self, type_str: str, price: float, line_val: float) -> str:
        is_above = price > line_val
        if type_str in ("HL", "HH"):
            return "지지 터치 가능" if is_above else "추세선 이탈"
        else:
            return "추세선 돌파" if is_above else "저항 터치 가능"

    # ── 텔레그램 메시지 생성 ─────────────────────────────────────
    def _build_telegram_msg(self, r: dict) -> str:
        kst_time  = datetime.now(KST).strftime('%Y-%m-%d  %H:%M:%S')
        arrow     = "▲" if r['price'] > r['line_val'] else "▼"
        direction = "위" if r['price'] > r['line_val'] else "아래"
        pos_label = "추세선 위" if r['price'] > r['line_val'] else "추세선 아래"

        return (
            f"📊 {r['symbol']} 추세선 접근!\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"[{r['grade']}등급]  {r['tl_desc']}  터치 {r['touches']}회\n"
            f"\n"
            f"현재가  {r['price']:,.2f}  ({pos_label})\n"
            f"추세선  {r['line_val']:,.2f}\n"
            f"거리    {r['dist_pct']:.3f}%  ({arrow}{abs(r['price'] - r['line_val']):,.1f})  ({direction})\n"
            f"\n"
            f"{r['strategy']}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"🕐 {kst_time} (KST)"
        )

    # ── 가격 체크 — 1초마다 dashboard 타이머에서 호출 ────────────
    def check_alerts(self):
        if not self.monitoring or not self.trendlines:
            return

        rows = []
        for sym, tls in self.trendlines.items():
            if not self.active_symbols.get(sym, True):
                continue
            price = get_current_price(sym)
            if price is None:
                continue

            for tl in tls:
                if self.grade_filter == "S" and tl['grade'] != "S":
                    continue
                if self.grade_filter == "S+A" and tl['grade'] not in ("S", "A"):
                    continue

                line_val = calc_trendline_now(tl)
                if line_val <= 0:
                    continue

                dist_pct   = abs(price - line_val) / line_val * 100
                price_diff = abs(price - line_val)
                arrow      = "▲" if price > line_val else "▼"
                dist_str   = f"{dist_pct:.3f}%  ({arrow}{price_diff:,.1f})"
                position   = "위 ↑" if price > line_val else "아래 ↓"
                tl_desc    = {
                    "HL": "상승추세선", "HH": "상승추세선",
                    "LH": "하락추세선", "LL": "하락추세선",
                }.get(tl['type_str'], tl['type_str'])

                rows.append({
                    "symbol"  : sym,
                    "grade"   : tl['grade'],
                    "price"   : price,
                    "line_val": line_val,
                    "dist_pct": dist_pct,
                    "dist_str": dist_str,
                    "position": position,
                    "alert"   : dist_pct <= self.alert_distance,
                    "near"    : dist_pct <= self.alert_distance * 3,
                    "type_str": tl['type_str'],
                    "tl_desc" : tl_desc,
                    "touches" : tl['touches'],
                    "strategy": self._get_position_desc(tl['type_str'], price, line_val),
                })

        rows.sort(key=lambda x: x['dist_pct'])

        # UI 테이블 갱신 신호
        self.signal_bus.table_update.emit(rows)

        # 알림 처리
        now = datetime.now()
        for r in rows:
            if r['alert'] and is_symbol_tradable(r['symbol']):
                if self._is_warming_up(r['symbol']):
                    continue
                key  = f"{r['symbol']}_{r['grade']}_{r['tl_desc']}"
                last = self._alert_sent.get(key)
                if last is None or (now - last).total_seconds() > self._ALERT_LOG_COOLDOWN:
                    self._alert_sent[key] = now
                    self.signal_bus.alert_received.emit(r)
                    send_alert(self._build_telegram_msg(r))

    # ── 외부 설정 변경 ────────────────────────────────────────────
    def set_alert_distance(self, val: float):
        self.alert_distance = val

    def set_display_distance(self, val: float):
        self.display_distance = val

    def set_cooldown(self, val: int):
        self._ALERT_LOG_COOLDOWN = val

    def set_grade_filter(self, val: str):
        self.grade_filter = val

    def set_symbol_active(self, symbol: str, active: bool):
        self.active_symbols[symbol] = active

# monitor.py

import MetaTrader5 as mt5
import pandas as pd
import time
from datetime import datetime, timezone, timedelta
from config import *
from scanner import scan, init_mt5, shutdown_mt5
from alert import send_alert

# ── 한국 시간 (KST) ───────────────────────────────────────────────
KST = timezone(timedelta(hours=KST_OFFSET))

def now_kst() -> datetime:
    return datetime.now(KST)

# ── 추세선 현재값 계산 (GMT+3 기준) ──────────────────────────────
def calc_trendline_now(trendline: dict) -> float:
    # MT5 서버시간 GMT+3 기준으로 현재 시각 계산
    now_ts = (
        pd.Timestamp.utcnow().tz_localize(None)
        + pd.Timedelta(hours=MT5_SERVER_GMT)
    )
    t_old = trendline['t_old']
    if hasattr(t_old, 'tzinfo') and t_old.tzinfo:
        t_old = t_old.tz_localize(None)
    dt = (now_ts - t_old).total_seconds()
    return trendline['p_old'] + trendline['slope'] * dt

# ── 현재가 조회 ───────────────────────────────────────────────────
def get_current_price(symbol: str) -> float | None:
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return None
    return (tick.bid + tick.ask) / 2

# ── 알림 중복 방지용 쿨다운 ──────────────────────────────────────
alert_cooldown: dict = {}
COOLDOWN_SEC = 60 * 30  # 30분

def is_cooldown(key: str) -> bool:
    if key not in alert_cooldown:
        return False
    elapsed = (datetime.now() - alert_cooldown[key]).total_seconds()
    return elapsed < COOLDOWN_SEC

def set_cooldown(key: str):
    alert_cooldown[key] = datetime.now()

# ── 추세선 방향 한글 변환 ─────────────────────────────────────────
def get_trendline_desc(type_str: str) -> str:
    mapping = {
        "HL": "상승추세선",
        "HH": "상승추세선",
        "LH": "하락추세선",
        "LL": "하락추세선",
    }
    return mapping.get(type_str, type_str)

# ── 전략 힌트 생성 ────────────────────────────────────────────────
def get_strategy_hint(type_str: str, price: float, line_val: float) -> str:
    is_above = price > line_val

    if type_str in ("HL", "HH"):  # 상승추세선
        if is_above:
            return "📈 지지 터치 가능성  →  매수 관점"
        else:
            return "📉 상승추세선 하향 돌파  →  매도 관점"
    else:  # 하락추세선 (LH, LL)
        if is_above:
            return "📈 하락추세선 상향 돌파  →  매수 관점"
        else:
            return "📉 저항 터치 가능성  →  매도 관점"

# ── 단일 종목 모니터링 ────────────────────────────────────────────
def check_symbol(symbol: str, trendlines: list[dict]):
    price = get_current_price(symbol)
    if price is None:
        return

    for tl in trendlines:
        line_val = calc_trendline_now(tl)

        if line_val <= 0:
            continue

        distance     = abs(price - line_val)
        distance_pct = distance / line_val * 100

        if distance_pct <= ALERT_DISTANCE_PCT:
            key = f"{symbol}_{tl['grade']}_{tl['label']}"
            if is_cooldown(key):
                continue

            direction = "위" if price > line_val else "아래"
            tl_desc   = get_trendline_desc(tl['type_str'])
            strategy  = get_strategy_hint(tl['type_str'], price, line_val)

            # 알림 시각은 한국 시간으로
            kst_time  = now_kst().strftime('%Y-%m-%d  %H:%M:%S')

            msg = (
                f"📊 {symbol} 추세선 접근!\n"
                f"━━━━━━━━━━━━━━━━\n"
                f"[{tl['grade']}등급]  {tl_desc}  터치 {tl['touches']}회\n"
                f"\n"
                f"현재가  {price:,.2f}  ({'추세선 위' if price > line_val else '추세선 아래'})\n"
                f"추세선  {line_val:,.2f}\n"
                f"거리    {distance_pct:.3f}%  ({direction})\n"
                f"\n"
                f"{strategy}\n"
                f"━━━━━━━━━━━━━━━━\n"
                f"🕐 {kst_time} (KST)"
            )
            print(msg)
            send_alert(msg)
            set_cooldown(key)

# ── 메인 모니터링 루프 ────────────────────────────────────────────
def run_monitor(ranges: dict):
    print("=" * 50)
    print("DTS_Alert 모니터링 시작")
    print("=" * 50)

    trendlines: dict = {}
    for symbol, rng in ranges.items():
        print(f"\n[{symbol}] 스캔 중...")
        trendlines[symbol] = scan(symbol, rng['high'], rng['low'])

    send_alert(f"DTS_Alert 시작! 모니터링 중...\n🕐 {now_kst().strftime('%Y-%m-%d %H:%M:%S')} (KST)")

    last_scan_hour = now_kst().hour

    while True:
        try:
            now = now_kst()

            # 매일 RESCAN_HOUR 시에 재스캔
            if now.hour == RESCAN_HOUR and now.hour != last_scan_hour:
                print("\n일일 재스캔 시작...")
                for symbol, rng in ranges.items():
                    trendlines[symbol] = scan(symbol, rng['high'], rng['low'])
                last_scan_hour = now.hour
                send_alert(f"일일 추세선 재스캔 완료\n🕐 {now.strftime('%Y-%m-%d %H:%M:%S')} (KST)")

            # 가격 체크
            for symbol, tls in trendlines.items():
                if tls:
                    check_symbol(symbol, tls)

            time.sleep(SCAN_INTERVAL_SEC)

        except KeyboardInterrupt:
            print("\n모니터링 중단")
            break
        except Exception as e:
            print(f"에러: {e}")
            time.sleep(10)

    shutdown_mt5()


# ── 테스트 ────────────────────────────────────────────────────────
if __name__ == "__main__":
    from scanner import init_mt5
    init_mt5()

    ranges = {
        "US100": {"high": 99999999, "low": 0},
    }
    run_monitor(ranges)

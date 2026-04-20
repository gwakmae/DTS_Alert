# scanner.py

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from config import *

# ── MT5 초기화 ─────────────────────────────────────────────────────
def init_mt5():
    if not mt5.initialize(path=MT5_PATH):
        raise RuntimeError(f"MT5 초기화 실패: {mt5.last_error()}")
    print("MT5 연결 성공")

def shutdown_mt5():
    mt5.shutdown()

# ── 1. 일봉 데이터 수집 ───────────────────────────────────────────
def fetch_daily_data(symbol: str) -> pd.DataFrame | None:
    buf_size = LOOKBACK_DAYS + SWING_LEN + 5
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, buf_size)
    if rates is None or len(rates) < buf_size:
        # 데이터 부족 시 더 많이 요청
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, 1000)
        if rates is None or len(rates) < buf_size:
            print(f"[{symbol}] 데이터 부족")
            return None
    df = pd.DataFrame(rates)
    df['time'] = (
        pd.to_datetime(df['time'], unit='s')
        + pd.Timedelta(hours=MT5_SERVER_GMT)
    )
    # index 0 = 최신봉 보장
    df = df.sort_values('time', ascending=False).reset_index(drop=True)
    return df

    buf_size = LOOKBACK_DAYS + SWING_LEN + 5
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, buf_size)
    if rates is None or len(rates) < buf_size:
        print(f"[{symbol}] 데이터 부족")
        return None
    df = pd.DataFrame(rates)
    df['time'] = (
        pd.to_datetime(df['time'], unit='s')
        + pd.Timedelta(hours=MT5_SERVER_GMT)
    )
    # index 0 = 최신봉 보장 (내림차순 정렬)
    df = df.sort_values('time', ascending=False).reset_index(drop=True)
    return df


# ── 2. ATR 계산 ───────────────────────────────────────────────────
def calc_atr(df: pd.DataFrame, period=14) -> float:
    high  = df['high']
    low   = df['low']
    close = df['close']
    tr = pd.concat([
        high - low,
        (high - close.shift(1)).abs(),
        (low  - close.shift(1)).abs()
    ], axis=1).max(axis=1)
    atr_series = tr.rolling(period).mean()
    valid = atr_series.dropna()
    return valid.iloc[0]

# ── 3. 스윙 포인트 탐지 ───────────────────────────────────────────
def find_swings(df: pd.DataFrame) -> pd.DataFrame:
    swings = []
    s = SWING_LEN

    for i in range(max(s, 1), LOOKBACK_DAYS):
        row = df.iloc[i]

        is_sw_high = all(
            df.iloc[i]['high'] >= df.iloc[i-k]['high'] and
            df.iloc[i]['high'] >= df.iloc[i+k]['high']
            for k in range(1, s+1)
        )
        if is_sw_high:
            swings.append({
                'bar_idx': i,
                'price'  : row['high'],
                'type'   : +1,
                'time'   : row['time']
            })

        is_sw_low = all(
            df.iloc[i]['low'] <= df.iloc[i-k]['low'] and
            df.iloc[i]['low'] <= df.iloc[i+k]['low']
            for k in range(1, s+1)
        )
        if is_sw_low:
            swings.append({
                'bar_idx': i,
                'price'  : row['low'],
                'type'   : -1,
                'time'   : row['time']
            })

    return pd.DataFrame(swings).reset_index(drop=True)

# ── 4. 추세선 후보 생성 & 점수화 ──────────────────────────────────
def build_candidates(df: pd.DataFrame,
                     swings: pd.DataFrame,
                     atr: float,
                     range_high: float,
                     range_low: float) -> list[dict]:
    tolerance  = atr * TOUCH_TOL_PCT
    now_ts     = df['time'].iloc[1]
    extend_ts  = now_ts + timedelta(days=EXTEND_DAYS)
    t_oldest   = df['time'].iloc[LOOKBACK_DAYS - 1]
    full_span  = (now_ts - t_oldest).total_seconds()

    candidates = []

    for a_idx in range(len(swings) - 1):
        for b_idx in range(a_idx + 1, len(swings)):
            sw_a = swings.iloc[a_idx]
            sw_b = swings.iloc[b_idx]

            if not ALLOW_CROSS and sw_a['type'] != sw_b['type']:
                continue
            if abs(sw_a['bar_idx'] - sw_b['bar_idx']) < 2:
                continue

            if sw_a['bar_idx'] > sw_b['bar_idx']:
                p_old, t_old, type_old, bar_old = sw_a['price'], sw_a['time'], sw_a['type'], sw_a['bar_idx']
                p_new, t_new, type_new, bar_new = sw_b['price'], sw_b['time'], sw_b['type'], sw_b['bar_idx']
            else:
                p_old, t_old, type_old, bar_old = sw_b['price'], sw_b['time'], sw_b['type'], sw_b['bar_idx']
                p_new, t_new, type_new, bar_new = sw_a['price'], sw_a['time'], sw_a['type'], sw_a['bar_idx']

            dt = (t_new - t_old).total_seconds()
            if dt == 0:
                continue
            slope = (p_new - p_old) / dt

            proj_now = p_old + slope * (now_ts - t_old).total_seconds()
            proj_end = p_old + slope * (extend_ts - t_old).total_seconds()
            line_min = min(proj_now, proj_end)
            line_max = max(proj_now, proj_end)
            if line_max < range_low or line_min > range_high:
                continue

            # 음수 추세선 제거
            if proj_now <= 0 or proj_end <= 0:
                continue

            is_hh = (type_old == +1 and type_new == +1)
            is_ll = (type_old == -1 and type_new == -1)

            touches = 0; body_rej = 0; violations = 0

            for k in range(1, LOOKBACK_DAYS):
                row    = df.iloc[k]
                line_v = p_old + slope * (row['time'] - t_old).total_seconds()

                dist_h = abs(row['high']  - line_v)
                dist_l = abs(row['low']   - line_v)
                dist_o = abs(row['open']  - line_v)
                dist_c = abs(row['close'] - line_v)
                min_dist = min(dist_h, dist_l, dist_o, dist_c)

                if min_dist <= tolerance:
                    touches += 1
                    body_top = max(row['close'], row['open'])
                    body_bot = min(row['close'], row['open'])
                    if body_top < line_v - tolerance * 0.2 or \
                       body_bot > line_v + tolerance * 0.2:
                        body_rej += 1

                if bar_new <= k <= bar_old:
                    if is_hh and row['high'] > line_v + tolerance:
                        violations += 1
                    if is_ll and row['low']  < line_v - tolerance:
                        violations += 1

            line_span  = abs(dt)
            span_ratio = line_span / full_span if full_span > 0 else 0.0
            score = (touches  * 2.0
                   + body_rej * 3.0
                   + span_ratio * SPAN_WEIGHT
                   - violations * 1.5)

            if touches < MIN_TOUCHES:
                continue
            if (is_hh or is_ll) and violations > MAX_VIOLATION:
                continue
            if score <= 0:
                continue

            if is_hh:            type_str = "HH"
            elif is_ll:          type_str = "LL"
            elif type_old == +1: type_str = "HL"
            else:                type_str = "LH"

            candidates.append({
                'p_old'     : p_old,
                'p_new'     : p_new,
                't_old'     : t_old,
                't_new'     : t_new,
                'slope'     : slope,
                'touches'   : touches,
                'body_rej'  : body_rej,
                'violations': violations,
                'proj_now'  : proj_now,
                'score'     : score,
                'type_str'  : type_str,
                'label'     : f"{type_str} {touches}t {body_rej}r {score:.1f}",
            })

    return candidates

# ── 5. 중복 제거 & 상위 N개 추출 ──────────────────────────────────
def filter_candidates(candidates: list[dict], atr: float) -> list[dict]:
    if not candidates:
        return []

    dedup_price_tol = atr * DEDUP_PRICE_PCT
    sorted_c = sorted(candidates, key=lambda x: x['score'], reverse=True)

    selected = []
    for c in sorted_c:
        if len(selected) >= MAX_DRAW:
            break
        is_dup = False
        for s in selected:
            price_diff = abs(c['proj_now'] - s['proj_now'])
            if price_diff > dedup_price_tol:
                continue
            s_a   = abs(c['slope'])
            s_b   = abs(s['slope'])
            s_avg = (s_a + s_b) / 2.0
            s_dif = abs(c['slope'] - s['slope'])
            if s_avg > 0:
                if s_dif / s_avg < DEDUP_SLOPE_TOL:
                    is_dup = True; break
            else:
                if s_dif < 1e-10:
                    is_dup = True; break
        if not is_dup:
            selected.append(c)

    if selected:
        max_score   = max(x['score'] for x in selected)
        min_score   = min(x['score'] for x in selected)
        score_range = max_score - min_score
        thresh_s    = max_score - score_range * 0.20
        thresh_a    = max_score - score_range * 0.50

        for c in selected:
            if c['score'] >= thresh_s:
                c['grade'] = 'S'
            elif c['score'] >= thresh_a:
                c['grade'] = 'A'
            else:
                c['grade'] = 'B'

    return selected

# ── 6. 메인 스캔 함수 ─────────────────────────────────────────────
def scan(symbol: str,
         range_high: float,
         range_low: float) -> list[dict]:
    df = fetch_daily_data(symbol)
    if df is None:
        return []

    atr    = calc_atr(df)
    swings = find_swings(df)

    if len(swings) < 2:
        print(f"[{symbol}] 스윙 포인트 부족")
        return []

    candidates = build_candidates(df, swings, atr, range_high, range_low)
    result     = filter_candidates(candidates, atr)

    print(f"[{symbol}] 스윙: {len(swings)} | 후보: {len(candidates)} | 최종: {len(result)}")
    for r in result:
        print(f"  [{r['grade']}] {r['label']} | proj_now: {r['proj_now']:.2f}")

    return result


# ── 테스트 ────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_mt5()

    symbol = "US100"
    result = scan(symbol,
                  range_high=99999999,
                  range_low=0)

    print(f"\n총 {len(result)}개 추세선 발견")
    shutdown_mt5()

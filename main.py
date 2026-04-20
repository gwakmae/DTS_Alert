# main.py

import sys
import pandas as pd
from config import SYMBOLS, MT5_PATH

# ── MT5 Files 경로 ────────────────────────────────────────────────
MT5_FILES_PATH = (
    "C:\\Users\\gwakm\\AppData\\Roaming\\MetaQuotes\\Terminal\\"
    "D0E8209F77C8CF37AD8BF550E51FF075\\MQL5\\Files\\DTS_ranges.csv"
)

def load_ranges_from_csv() -> dict:
    ranges = {}
    try:
        df = pd.read_csv(MT5_FILES_PATH)
        for _, row in df.iterrows():
            symbol = str(row['symbol']).strip()
            high   = float(row['high'])
            low    = float(row['low'])
            ranges[symbol] = {"high": high, "low": low}
            print(f"[{symbol}] 레인지 로드: {low:.2f} ~ {high:.2f}")
    except FileNotFoundError:
        print("DTS_ranges.csv 없음 → 전체 범위로 스캔")
    except Exception as e:
        print(f"CSV 읽기 오류: {e}")

    for symbol in SYMBOLS:
        if symbol not in ranges:
            print(f"[{symbol}] 레인지 없음 → 전체 범위로 스캔")
            ranges[symbol] = {"high": 99999999, "low": 0}

    return ranges


if __name__ == "__main__":
    # GUI 모드
    from gui.app import run_app
    run_app()

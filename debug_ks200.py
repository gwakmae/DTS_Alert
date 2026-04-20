# debug_ks200.py
import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime
from config import MT5_PATH, MT5_SERVER_GMT

mt5.initialize(path=MT5_PATH)

symbol = "KS200"
mt5.symbol_select(symbol, True)

# 현재 시점 기준으로 과거 1000개 봉 요청
rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, 1000)

if rates is None:
    print(f"데이터 없음: {mt5.last_error()}")
else:
    df = pd.DataFrame(rates)
    df['time'] = (
        pd.to_datetime(df['time'], unit='s')
        + pd.Timedelta(hours=MT5_SERVER_GMT)
    )
    df = df.sort_values('time', ascending=False).reset_index(drop=True)

    print(f"총 봉 개수: {len(df)}")
    print(f"가장 최근봉: {df['time'].iloc[0]}")
    print(f"가장 오래된봉: {df['time'].iloc[-1]}")

mt5.shutdown()

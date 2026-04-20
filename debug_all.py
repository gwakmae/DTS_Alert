# debug_all.py
import MetaTrader5 as mt5
import pandas as pd
from config import MT5_PATH, MT5_SERVER_GMT, SYMBOLS

mt5.initialize(path=MT5_PATH)

for symbol in SYMBOLS:
    mt5.symbol_select(symbol, True)
    rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_D1, 0, 1000)
    
    if rates is None:
        print(f"[{symbol}] 데이터 없음: {mt5.last_error()}")
        continue
    
    df = pd.DataFrame(rates)
    df['time'] = (
        pd.to_datetime(df['time'], unit='s')
        + pd.Timedelta(hours=MT5_SERVER_GMT)
    )
    df = df.sort_values('time', ascending=False).reset_index(drop=True)
    
    print(f"[{symbol}]")
    print(f"  총 봉 개수  : {len(df)}")
    print(f"  가장 최근봉 : {df['time'].iloc[0]}")
    print(f"  가장 오래된봉: {df['time'].iloc[-1]}")
    print(f"  정렬 확인   : {'✅ 정상' if df['time'].iloc[0] > df['time'].iloc[-1] else '❌ 역순'}")
    print()

mt5.shutdown()

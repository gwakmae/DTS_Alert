# config.py

# ── MT5 경로 ─────────────────────────────────────────────────────
MT5_PATH = "C:\\Program Files\\MetaTrader 5\\terminal64.exe"

# ── 시간 설정 ────────────────────────────────────────────────────
MT5_SERVER_GMT = 3    # MT5 서버 GMT+3
KST_OFFSET     = 9    # 한국 시간 GMT+9

# ── 종목 리스트 ─────────────────────────────────────────────────────
SYMBOLS = [
    "US100",
    "XAUUSD.r",
    "BTCUSD",
    "GER40",
    "HK50",
    "KS200",
]

# ── DTS 스캔 파라미터 (DTS_Scan.mq5 기본값과 동일) ───────────────────
LOOKBACK_DAYS   = 60
SWING_LEN       = 2
MIN_TOUCHES     = 2
TOUCH_TOL_PCT   = 0.30
MAX_VIOLATION   = 3
ALLOW_CROSS     = True
MAX_DRAW        = 10
EXTEND_DAYS     = 10
DEDUP_PRICE_PCT = 0.30
DEDUP_SLOPE_TOL = 0.20
SPAN_WEIGHT     = 5.0

# ── 모니터링 파라미터 ────────────────────────────────────────────────
ALERT_DISTANCE_PCT = 0.15     # 추세선에서 0.15% 이내 접근 시 알림
SCAN_INTERVAL_SEC  = 60       # 60초마다 가격 체크
RESCAN_HOUR        = 7        # 매일 오전 7시에 추세선 재계산

# ── 텔레그램 ─────────────────────────────────────────────────────────
TELEGRAM_TOKEN   = "8505036577:AAHO-xal0amPtdZQl6SSYeMYBoLNKleTV7c"
TELEGRAM_CHAT_ID = "8610562544"

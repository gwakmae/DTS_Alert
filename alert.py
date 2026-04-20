# alert.py

import threading
from telegram import Bot
from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID

def send_alert(text: str):
    def _run():
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        async def _send():
            bot = Bot(token=TELEGRAM_TOKEN)
            await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=text)

        try:
            loop.run_until_complete(_send())
        except Exception as e:
            print(f"텔레그램 전송 실패: {e}")
        finally:
            loop.close()

    t = threading.Thread(target=_run)
    t.start()
    t.join()


# ── 테스트 ────────────────────────────────────────────────────────
if __name__ == "__main__":
    send_alert("✅ DTS_Alert 봇 연결 테스트 성공!")

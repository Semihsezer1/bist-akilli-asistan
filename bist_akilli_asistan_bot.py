#!/usr/bin/env python3
"""BIST Akilli Asistan: Telegram baglanti testi. AL/SAT sinyali veya emir gondermez."""
import json
import os
import time
import urllib.parse
import urllib.request
import urllib.error

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
if not TOKEN:
    raise SystemExit("TELEGRAM_BOT_TOKEN ayarlanmamis. Tokeni dosyaya yazmayin.")

API = f"https://api.telegram.org/bot{TOKEN}/"

def api_call(method, data=None, timeout=35):
    body = urllib.parse.urlencode(data or {}).encode("utf-8")
    req = urllib.request.Request(API + method, data=body)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API hatasi: {result}")
    return result

def send_message(chat_id, message):
    api_call("sendMessage", {"chat_id": chat_id, "text": message})

def main():
    print("BIST Akilli Asistan baslatildi.")
    offset = None
    while True:
        try:
            params = {"timeout": 25}
            if offset is not None:
                params["offset"] = offset
            updates = api_call("getUpdates", params)
            for update in updates.get("result", []):
                offset = update["update_id"] + 1
                message = update.get("message") or {}
                chat_id = (message.get("chat") or {}).get("id")
                command = (message.get("text") or "").strip().lower()
                if not chat_id:
                    continue
                if command in ("/start", "/basla"):
                    send_message(chat_id,
                        "🇹🇷 BIST AKILLI ASISTAN\n\n"
                        "Telegram baglantisi basarili! ✅\n\n"
                        "Komutlar: /durum /yardim\n\n"
                        "Bu ilk surum henuz piyasa analizi yapmaz, "
                        "AL/SAT sinyali veya emir uretmez.")
                elif command in ("/durum", "/status"):
                    send_message(chat_id,
                        "🟢 Telegram botu calisiyor.\n"
                        "📊 BIST analiz modulu henuz etkin degil.")
                elif command in ("/yardim", "/help"):
                    send_message(chat_id, "Komutlar: /start, /durum, /yardim")
                else:
                    send_message(chat_id, "Komutu anlayamadim. /yardim yaz.")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"Baglanti sorunu: {exc}; 10 saniye sonra tekrar denenecek.")
            time.sleep(10)
        except Exception as exc:
            print(f"Hata: {exc}; 10 saniye sonra tekrar denenecek.")
            time.sleep(10)

if __name__ == "__main__":
    main()

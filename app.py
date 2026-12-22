import os
import json
import urllib.request
import urllib.parse
from flask import Flask, request, jsonify

app = Flask(__name__)

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}/" if TOKEN else ""

def telegram_call(method, payload):
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is missing")
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        API + method,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))

def send_message(chat_id, text):
    return telegram_call("sendMessage", {"chat_id": chat_id, "text": text})

@app.get("/")
def home():
    return "BIST Akilli Asistan is running.", 200

@app.get("/health")
def health():
    return jsonify({"ok": True}), 200

@app.post("/telegram")
def telegram_webhook():
    if not WEBHOOK_SECRET:
        return jsonify({"ok": False, "error": "WEBHOOK_SECRET is missing"}), 500

    supplied_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if supplied_secret != WEBHOOK_SECRET:
        return jsonify({"ok": False}), 403

    update = request.get_json(silent=True) or {}
    message = update.get("message") or update.get("edited_message") or {}
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()

    if not chat_id or not text:
        return jsonify({"ok": True}), 200

    if text == "/id":
        reply = f"Telegram Chat ID: {chat_id}"
    elif text.startswith("/start"):
        reply = (
            "Merhaba! Ben BIST Akilli Asistan.\\n\\n"
            "Komutlar:\\n"
            "/durum - Bot durumunu gosterir\\n"
            "/yardim - Yardim bilgisi\\n\\n"
            "Not: Bu bot su an teknik kurulum asamasinda. "
            "Henuz gercek alim-satim sinyali uretmiyor."
        )
    elif text.startswith("/durum"):
        reply = (
            "Bot aktif ve Telegram baglantisi calisiyor.\\n"
            "BIST sinyal modulu henuz eklenmedi."
        )
    elif text.startswith("/yardim"):
        reply = (
            "BIST Akilli Asistan komutlari:\\n"
            "/start - Baslat\\n"
            "/durum - Durumu goster\\n"
            "/yardim - Yardim\\n\\n"
            "Sinyaller hazir oldugunda ayrica duyurulacak."
        )
    else:
        reply = "Mesajini aldim. Yardim icin /yardim yaz."

    try:
        send_message(chat_id, reply)
    except Exception as exc:
        app.logger.exception("Telegram sendMessage failed: %s", exc)
        return jsonify({"ok": False}), 500

    return jsonify({"ok": True}), 200

@app.get("/setup-webhook")
def setup_webhook():
    # Protect this setup endpoint with the same secret stored in Render.
    supplied = request.args.get("key", "")
    if not WEBHOOK_SECRET or supplied != WEBHOOK_SECRET:
        return jsonify({"ok": False, "error": "Unauthorized"}), 403

    webhook_url = request.url_root.rstrip("/") + "/telegram"
    try:
        result = telegram_call(
            "setWebhook",
            {
                "url": webhook_url,
                "secret_token": WEBHOOK_SECRET,
                "allowed_updates": ["message"],
            },
        )
        return jsonify(result), 200
    except Exception as exc:
        app.logger.exception("setWebhook failed: %s", exc)
        return jsonify({"ok": False, "error": str(exc)}), 502

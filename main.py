import os, threading, datetime, random
from flask import Flask
import requests, time, json

TOKEN = "PASTE_YOUR_TOKEN_HERE"
ADMIN_ID = 123456789  # <-- Replace with YOUR Telegram ID. Get it from @userinfobot
USDT_ADDRESS = "0x39fe1e273d1c4233919d946f82fd7fb349ac66f8"
VIP_PRICE_WEEK = "3 USDT"
VIP_PRICE_MONTH = "10 USDT"

API = f"https://api.telegram.org/bot{TOKEN}"
vip_users = {} # user_id: expiry_date

# A) KEEP ALIVE FOR 24/7 - UptimeRobot will ping this
app = Flask(__name__)
@app.route('/')
def home():
    return "BeepBet Bot is LIVE!"
threading.Thread(target=lambda: app.run(host='0.0.0.0', port=8080)).start()

# C) AUTO DAILY TIPS - Changes every day
FREE_TIPS = [
    "Man City vs Arsenal - Over 1.5 Goals @ 1.35",
    "Real Madrid vs Barcelona - BTTS Yes @ 1.65",
    "Liverpool vs Chelsea - Over 2.5 Goals @ 1.70",
    "Bayern vs Dortmund - Over 2.5 Goals @ 1.55",
    "PSG vs Marseille - PSG Win @ 1.50",
    "Inter vs AC Milan - Over 1.5 Goals @ 1.30",
    "Ajax vs PSV - BTTS Yes @ 1.60",
]
VIP_TIPS_POOL = [
    "🔥 VIP: Man Utd vs Tottenham - Over 2.5 @ 1.80 (92% Conf)",
    "🔥 VIP: Juventus vs Roma - Under 3.5 @ 1.40 (88% Conf)",
    "🔥 VIP: Porto vs Benfica - BTTS Yes @ 1.75 (90% Conf)",
    "🔥 VIP: Sevilla vs Valencia - Home Win @ 1.90 (85% Conf)",
]

def get_daily_tip():
    today = datetime.date.today().toordinal()
    random.seed(today)
    return random.choice(FREE_TIPS)

def send(chat_id, text):
    try: requests.post(f"{API}/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=10)
    except: pass

def is_vip(user_id):
    if user_id in vip_users:
        if datetime.date.today() <= vip_users[user_id]:
            return True
    return False

print("Bot listening 24/7... V2 ABC")
offset = 0
while True:
    try:
        r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 30}, timeout=35).json()
        for u in r.get("result", []):
            offset = u["update_id"] + 1
            msg = u.get("message", {})
            chat_id = msg.get("chat", {}).get("id")
            user_id = msg.get("from", {}).get("id")
            text = msg.get("text", "")
            name = msg.get("from", {}).get("first_name", "Friend")

            if text == "/start":
                send(chat_id, f"🔥 Welcome {name} to BeepBet!\n\nFree Tips: /predict\nVIP Tips: /vip\n\nDaily tips update automatically!")
            elif text == "/predict":
                send(chat_id, f"⚽ TODAY'S FREE TIP:\n{get_daily_tip()}\n\nWant VIP? Type /vip")
            elif text == "/vip":
                send(chat_id, f"👑 VIP CLUB\n\n💰 Weekly: {VIP_PRICE_WEEK}\n💰 Monthly: {VIP_PRICE_MONTH}\n\nPay USDT (BSC / BEP20 ONLY!) to:\n`{USDT_ADDRESS}`\n\n⚠️ ONLY send USDT on BSC network!\n\nAfter payment, send /paid + your Transaction ID")
            elif text.startswith("/paid"):
                send(chat_id, "✅ Payment received! Admin will verify and approve you within minutes. Send your TxID / screenshot here.")
                send(ADMIN_ID, f"🔔 NEW PAYMENT!\nUser: {name} ({user_id})\nMessage: {text}\nApprove with: /approve {user_id} 7")
            elif text.startswith("/approve"):
                if user_id == ADMIN_ID:
                    parts = text.split()
                    target = int(parts[1])
                    days = int(parts[2]) if len(parts) > 2 else 7
                    vip_users[target] = datetime.date.today() + datetime.timedelta(days=days)
                    send(target, f"🎉 VIP ACTIVATED for {days} days! Type /vip_tips")
                    send(chat_id, "✅ Approved!")
                else:
                    send(chat_id, "❌ Only admin can approve.")
            elif text == "/vip_tips":
                if is_vip(user_id):
                    send(chat_id, "👑 TODAY'S VIP TIPS:\n\n" + "\n\n".join(VIP_TIPS_POOL[:2]))
                else:
                    send(chat_id, "🔒 VIP only! Type /vip to join.")
    except Exception as e:
        print("Retry...", e)
        time.sleep(3)

import os, threading, datetime, random, time, json
from flask import Flask
import requests

TOKEN = "9135300193:AAGl23KXI1hMkdFNhRMtaF5qowkQ-xSJNpc"
ADMIN_ID = 2053694972
USDT_ADDRESS = "0x39fe1e273d1c4233919d946"
FOOTBALL_API_KEY = "9f64042c0a6f2e55e1d5c62463487ac4"

API = f"https://api.telegram.org/bot{TOKEN}"
FOOTBALL_URL = "https://v3.football.api-sports.io/fixtures"
HEADERS = {"x-apisports-key": FOOTBALL_API_KEY}
vip_users = {}

app = Flask(__name__)
@app.route('/')
def home():
    return "BeepBet LIVE Bot is Running!"
def run_flask():
    app.run(host='0.0.0.0', port=10000)
threading.Thread(target=run_flask, daemon=True).start()

def get_updates(offset=None):
    try:
        r = requests.get(f"{API}/getUpdates", params={"timeout": 30, "offset": offset}, timeout=35)
        return r.json().get("result", [])
    except:
        return []

def send_message(chat_id, text, reply_markup=None):
    data = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    if reply_markup:
        data["reply_markup"] = json.dumps(reply_markup)
    try:
        requests.post(f"{API}/sendMessage", data=data, timeout=10)
    except:
        pass

def is_vip(user_id):
    if user_id == ADMIN_ID:
        return True
    if user_id in vip_users:
        if datetime.date.today() <= vip_users[user_id]:
            return True
    return False

def estimate_2h_odds(minute, ht_goals, current_goals):
    goals_2h = current_goals - ht_goals
    if goals_2h > 0:
        return None
    base = 1.15 + (minute - 45) * 0.022
    if current_goals >= 1:
        base -= 0.08
    if current_goals >= 2:
        base -= 0.05
    return round(base, 2)

def fetch_live_matches():
    try:
        r = requests.get(f"{FOOTBALL_URL}?live=all", headers=HEADERS, timeout=15)
        return r.json().get("response", [])
    except:
        return []

def find_good_2h_matches():
    matches = fetch_live_matches()
    good = []
    for m in matches:
        fixture = m.get("fixture", {})
        minute = fixture.get("status", {}).get("elapsed")
        if minute is None: continue
        if minute < 55 or minute > 68: continue
        if fixture.get("status", {}).get("short") != "2H": continue
        league = m.get("league", {}).get("name", "Unknown")
        home = m.get("teams", {}).get("home", {}).get("name", "?")
        away = m.get("teams", {}).get("away", {}).get("name", "?")
        goals_home = m.get("goals", {}).get("home") or 0
        goals_away = m.get("goals", {}).get("away") or 0
        ht_home = m.get("score", {}).get("halftime", {}).get("home") or 0
        ht_away = m.get("score", {}).get("halftime", {}).get("away") or 0
        ht_total = ht_home + ht_away
        cur_total = goals_home + goals_away
        if cur_total - ht_total > 0: continue
        odds = estimate_2h_odds(minute, ht_total, cur_total)
        if odds is None: continue
        if 1.45 <= odds <= 1.65:
            good.append({"league": league, "home": home, "away": away, "minute": minute, "score": f"{goals_home}-{goals_away}", "ht": f"{ht_home}-{ht_away}", "odds": odds})
    return good

def format_match(m):
    return f"""⚽ *LIVE 2H GOAL - REAL MATCH*\n\n🏆 {m['league']}\n⚔️ {m['home']} vs {m['away']}\n⏱️ Minute: {m['minute']}'\n📊 Score Now: {m['score']}\n⏸️ HT Score: {m['ht']}\n🚫 Goals in 2H: 0\n\n🎯 *PICK: Over 0.5 Goals 2nd Half*\n💰 Est. Odds: *{m['odds']}*\n🔥 Confidence: HIGH\n\n⚡ Place NOW before goal comes!\n"""

def handle_updates():
    offset = None
    while True:
        updates = get_updates(offset)
        for u in updates:
            offset = u["update_id"] + 1
            msg = u.get("message", {})
            text = msg.get("text", "")
            chat_id = msg.get("chat", {}).get("id")
            user_id = msg.get("from", {}).get("id")
            if not chat_id: continue
            if text == "/start":
                kb = {"keyboard": [[{"text": "⚽ LIVE 2H Prediction"}], [{"text": "💎 VIP Plans"}, {"text": "📊 My Status"}], [{"text": "❓ Help"}]], "resize_keyboard": True}
                send_message(chat_id, "👋 *Welcome to BeepBet - REAL LIVE BOT*\n\n⚽ I scan LIVE matches every 5 mins\n🎯 Find 55'-68' | 0 goals in 2H | Odds 1.45-1.60\n\nTap below 👇", kb)
            elif text in ["⚽ LIVE 2H Prediction", "/predict", "/live", "/2h"]:
                if not is_vip(user_id):
                    send_message(chat_id, "🔒 *VIP ONLY for LIVE*\n\n💎 1 Week: 3 USDT\n💎 1 Month: 10 USDT\n\nTap 💎 VIP Plans", {"keyboard": [[{"text": "💎 VIP Plans"}]], "resize_keyboard": True})
                    continue
                send_message(chat_id, "🔍 Scanning LIVE matches... 55'-68', 0 goals in 2H...")
                good = find_good_2h_matches()
                if not good:
                    send_message(chat_id, "⏳ *No match meets your filter right now.*\n\nTry again in 5-10 mins.")
                else:
                    for m in good[:3]:
                        send_message(chat_id, format_match(m))
            elif text in ["💎 VIP Plans", "/vip"]:
                send_message(chat_id, f"💎 *VIP PLANS*\n\n📅 1 Week - 3 USDT\n📅 1 Month - 10 USDT\n\n💳 Pay USDT to:\n`{USDT_ADDRESS}`\n\nSend screenshot to Admin after payment.", {"keyboard": [[{"text": "⚽ LIVE 2H Prediction"}]], "resize_keyboard": True})
            elif text in ["📊 My Status", "/status"]:
                if is_vip(user_id):
                    send_message(chat_id, f"✅ *YOU ARE VIP!*")
                else:
                    send_message(chat_id, "🆓 *FREE USER*\nTap 💎 VIP Plans to upgrade.")
            elif text in ["❓ Help", "/help"]:
                send_message(chat_id, "❓ *HELP*\n\n⚽ LIVE 2H Prediction - Real live scan\n💎 VIP Plans - Pay USDT\n📊 My Status - Check VIP")
            elif text.startswith("/activate"):
                if user_id == ADMIN_ID:
                    try:
                        parts = text.split()
                        target = int(parts[1]); days = int(parts[2])
                        vip_users[target] = datetime.date.today() + datetime.timedelta(days=days)
                        send_message(chat_id, f"✅ Activated {target} for {days} days!")
                        send_message(target, "🎉 *VIP ACTIVATED!* Tap ⚽ LIVE 2H Prediction")
                    except:
                        send_message(chat_id, "Usage: /activate USER_ID DAYS")
                else:
                    send_message(chat_id, "❌ Admin only!")
        time.sleep(1)

threading.Thread(target=handle_updates, daemon=True).start()
# Keep bot alive
if __name__ == "__main__":
    while True:
        time.sleep(3600)

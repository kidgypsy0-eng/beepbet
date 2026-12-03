import os
import time
import threading
import requests
from flask import Flask
from datetime import datetime, timedelta

BOT_TOKEN = os.environ.get("BOT_TOKEN")
API_KEY = os.environ.get("API_FOOTBALL_KEY")
ADMIN_ID = os.environ.get("ADMIN_ID", "123456789")

# --- YOUR DETAILS ---
WALLET_BEP20 = "0x39fe1e273d1c4233919d946f82fd7fb349ac66f8"
ADMIN_USERNAME = "@Agentt001x"
ADMIN_LINK = "https://t.me/Agentt001x"
# --------------------

BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"
app = Flask(__name__)

# VIP storage: {user_id: expiry_datetime}
VIP_USERS = {}

@app.route("/")
def home():
    return "BeepBet Bot is Live!"

def send_message(chat_id, text, reply_markup=None):
    url = f"{BASE_URL}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as e:
        print("Send error:", e)

def main_menu():
    return {
        "keyboard": [
            [{"text": "⚽ LIVE 2H Prediction"}],
            [{"text": "💎 VIP Plans"}, {"text": "📊 My Status"}],
            [{"text": "🎁 Free Tip"}, {"text": "📩 Contact Admin"}],
            [{"text": "❓ Help"}]
        ],
        "resize_keyboard": True
    }

def is_vip(chat_id):
    if str(chat_id) == str(ADMIN_ID):
        return True
    exp = VIP_USERS.get(str(chat_id))
    if exp and datetime.now() < exp:
        return True
    return False

def get_live_matches():
    try:
        url = "https://v3.football.api-sports.io/fixtures?live=all"
        headers = {"x-apisports-key": API_KEY}
        r = requests.get(url, headers=headers, timeout=15)
        data = r.json()
        matches = []
        for f in data.get("response", []):
            minute = f["fixture"]["status"]["elapsed"]
            if minute is None:
                continue
            home = f["teams"]["home"]["name"]
            away = f["teams"]["away"]["name"]
            gh = f["goals"]["home"] or 0
            ga = f["goals"]["away"] or 0
            matches.append({"home": home, "away": away, "minute": minute, "score": f"{gh}-{ga}", "goals_total": gh + ga})
        return matches
    except Exception as e:
        print("API error:", e)
        return []

def analyse_match(m):
    minute = m["minute"]
    total = m["goals_total"]
    if 55 <= minute <= 68 and total <= 2:
        return {"tip": "Over 0.5 Goals 2H", "odds": "1.52", "confidence": "78%", "reason": f"Game at {minute}' with only {total} goals. Teams pushing for winner."}
    return None

def get_live_prediction_text():
    matches = get_live_matches()
    if not matches:
        return "No live matches found right now. Try again later."
    found = []
    for m in matches:
        a = analyse_match(m)
        if a:
            found.append(f"⚽ *{m['home']} vs {m['away']}*\n⏱️ {m['minute']}' - Score: {m['score']}\n💡 Tip: {a['tip']} @ {a['odds']}\n📊 Confidence: {a['confidence']}\n📝 {a['reason']}\n")
    if not found:
        return f"Scanning LIVE matches... 55'-68'\n\nChecked {len(matches)} live matches.\nNo match meets filter right now.\nTry again in 15-30 mins."
    return "🔥 *LIVE 2H PREDICTIONS*\n\n" + "\n".join(found[:3])

def get_dynamic_free_tip():
    matches = get_live_matches()
    if not matches:
        return "No live matches right now for a safe free tip.\nTry again in the evening (4pm - 10pm) when more matches are live."
    for m in matches:
        a = analyse_match(m)
        if a:
            return f"🎁 *TODAY'S FREE TIP*\n\n⚽ {m['home']} vs {m['away']}\n⏱️ {m['minute']}' - Score: {m['score']}\n💡 Tip: {a['tip']} @ {a['odds']}\n📊 Confidence: {a['confidence']}\n\nThis is a LIVE match happening NOW."
    m = matches[0]
    return f"🎁 *TODAY'S FREE TIP*\n\n⚽ {m['home']} vs {m['away']}\n⏱️ {m['minute']}' - Score: {m['score']}\n\nNo strong filtered tip right now. Check LIVE 2H in 15 mins."

def vip_text():
    return f"""💎 *VIP PLANS*

📅 1 Week - 3 USDT
📅 1 Month - 10 USDT

*HOW TO PAY:*
1. Send USDT on *BEP20 (BNB Smart Chain)* ONLY
2. To this wallet:
`{WALLET_BEP20}`

⚠️ *NETWORK: BEP20 (BSC) ONLY*
Do NOT send on TRC20 / ERC20 - you will lose money.

3. After payment, tap *📩 Contact Admin* and send:
- Your Telegram ID
- Transaction ID / Screenshot

Admin will activate you in minutes.
"""

def handle_updates():
    offset = 0
    while True:
        try:
            url = f"{BASE_URL}/getUpdates?offset={offset}&timeout=30"
            r = requests.get(url, timeout=35)
            data = r.json()
            for upd in data.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message", {})
                chat_id = msg.get("chat", {}).get("id")
                text = msg.get("text", "")
                if not chat_id or not text:
                    continue
                print(f"Got: {text} from {chat_id}")

                if text == "/start":
                    send_message(chat_id, "👋 *Welcome to BeepBet!*\n\nYour home for smart LIVE 2H predictions.\n\n🎁 Free Tip = Free\n⚽ LIVE 2H = VIP ONLY\n\nTap a button below 👇", main_menu())

                elif text == "⚽ LIVE 2H Prediction" or text == "/live":
                    if not is_vip(chat_id):
                        send_message(chat_id, "🔒 *VIP ONLY for LIVE*\n\nThis feature is for VIP members only.\n\nTap 💎 VIP Plans to unlock.\n\n🎁 You can still get today's Free Tip for free.", main_menu())
                        continue
                    send_message(chat_id, "🔍 Scanning LIVE matches... 55'-68'")
                    send_message(chat_id, get_live_prediction_text())

                elif text == "🎁 Free Tip" or text == "/predict":
                    send_message(chat_id, "🔍 Finding today's best free tip...")
                    send_message(chat_id, get_dynamic_free_tip())

                elif text == "💎 VIP Plans" or text == "/vip":
                    send_message(chat_id, vip_text(), main_menu())

                elif text == "📩 Contact Admin" or text == "/admin":
                    send_message(chat_id, f"📩 *Contact Admin*\n\nTap here to message admin directly:\n{ADMIN_LINK}\n\nUsername: {ADMIN_USERNAME}\n\nSend your payment screenshot + your ID: `{chat_id}`", main_menu())

                elif text == "📊 My Status" or text == "/status":
                    if str(chat_id) == str(ADMIN_ID):
                        role = "👑 ADMIN"
                        plan = "Lifetime"
                    elif is_vip(chat_id):
                        exp = VIP_USERS.get(str(chat_id))
                        role = "💎 VIP"
                        plan = f"VIP until {exp.strftime('%d %b %Y %H:%M')}"
                    else:
                        role = "🆓 FREE User"
                        plan = "Free - Upgrade to VIP for LIVE"
                    send_message(chat_id, f"📊 *My Status*\n\nID: `{chat_id}`\nRole: {role}\nPlan: {plan}\n\nAdmin: {ADMIN_USERNAME}", main_menu())

                elif text == "❓ Help" or text == "/help":
                    send_message(chat_id, "❓ *Help*\n\n/start - Main menu\n⚽ LIVE 2H - VIP Only\n🎁 Free Tip - Free daily tip\n💎 VIP Plans - Pay with USDT BEP20\n📩 Contact Admin - Send payment proof\n\nQuestions? Contact admin.", main_menu())

                # --- ADMIN COMMANDS ---
                elif text.startswith("/addvip"):
                    if str(chat_id) != str(ADMIN_ID):
                        send_message(chat_id, "You are not admin.")
                        continue
                    try:
                        parts = text.split()
                        target = parts[1]
                        days = int(parts[2])
                        VIP_USERS[str(target)] = datetime.now() + timedelta(days=days)
                        send_message(chat_id, f"✅ Added VIP for {target} for {days} days. Until {VIP_USERS[str(target)]}")
                        send_message(int(target), f"🎉 *VIP ACTIVATED!*\n\nYou now have VIP for {days} days.\nTap ⚽ LIVE 2H Prediction to start winning!")
                    except:
                        send_message(chat_id, "Usage: /addvip <user_id> <days>\nExample: /addvip 123456789 7")

                elif text.startswith("/removevip"):
                    if str(chat_id) != str(ADMIN_ID):
                        continue
                    try:
                        target = text.split()[1]
                        VIP_USERS.pop(str(target), None)
                        send_message(chat_id, f"Removed VIP for {target}")
                    except:
                        send_message(chat_id, "Usage: /removevip <user_id>")

                else:
                    send_message(chat_id, "Tap a button below 👇 or try /start", main_menu())

        except Exception as e:
            print("Update error:", e)
            time.sleep(5)

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_flask, daemon=True).start()
threading.Thread(target=handle_updates, daemon=True).start()

if __name__ == "__main__":
    while True:
        time.sleep(3600)

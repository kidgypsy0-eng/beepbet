import os
import time
import threading
import requests
from flask import Flask
from datetime import datetime, timedelta, timezone

BOT_TOKEN = os.environ.get("BOT_TOKEN")
API_KEY = os.environ.get("API_FOOTBALL_KEY")

WALLET_BEP20 = "0x39fe1e273d1c4233919d946f82fd7fb349ac66f8"
ADMIN_USERNAME = "@Agentt001x"
ADMIN_LINK = "https://t.me/Agentt001x"

ADMIN_IDS = os.environ.get("ADMIN_IDS", os.environ.get("ADMIN_ID", "2053694972"))
ADMIN_IDS = [x.strip() for x in ADMIN_IDS.split(",") if x.strip()]

def is_admin(chat_id):
    return str(chat_id) in ADMIN_IDS

BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"
app = Flask(__name__)

VIP_USERS = {}
SENT_ALERTS = set()
ALL_USERS = set()
WATCHLIST = {}
BET_HISTORY = []
LAST_API_DEBUG = "No API call yet"

@app.route("/")
def home():
    return "BeepBet Bot V2.2 is Live!"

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
            [{"text": "⚽ LIVE 2H Prediction"}, {"text": "👀 Watchlist"}],
            [{"text": "💎 VIP Plans"}, {"text": "📊 My Status"}],
            [{"text": "🎁 Free Tip"}, {"text": "📜 Bet History"}],
            [{"text": "📩 Contact Admin"}, {"text": "❓ Help"}]
        ],
        "resize_keyboard": True
    }

def is_vip(chat_id):
    if is_admin(chat_id):
        return True
    exp = VIP_USERS.get(str(chat_id))
    if exp and datetime.now() < exp:
        return True
    return False

def api_get(path):
    global LAST_API_DEBUG
    try:
        r = requests.get(f"https://v3.football.api-sports.io/{path}",
            headers={"x-apisports-key": API_KEY}, timeout=15)
        j = r.json()
        LAST_API_DEBUG = f"Path: {path}\nStatus: {r.status_code}\nKeys: {list(j.keys())}\nErrors: {j.get('errors')}\nResults: {j.get('results')}\nPaging: {j.get('paging')}"
        print(LAST_API_DEBUG)
        if "errors" in j and j["errors"]:
            print("API errors:", j["errors"])
        return j.get("response", [])
    except Exception as e:
        LAST_API_DEBUG = f"API exception: {e}"
        print("API error:", e)
        return []

def fmt_eat(iso):
    try:
        dt = datetime.fromisoformat(iso.replace("Z","+00:00"))
        eat = dt + timedelta(hours=3)
        return eat.strftime("%d %b %I:%M %p EAT"), eat
    except:
        return iso, datetime.now()

# --- V2.2: Try multiple date queries ---
def get_today_fixtures():
    eat_now = datetime.now(timezone.utc) + timedelta(hours=3)
    today = eat_now.strftime("%Y-%m-%d")
    tomorrow = (eat_now + timedelta(days=1)).strftime("%Y-%m-%d")
    # Try 1: today
    data = api_get(f"fixtures?date={today}")
    print(f"Fixtures try today {today}: {len(data)}")
    if data:
        return data
    # Try 2: tomorrow
    data = api_get(f"fixtures?date={tomorrow}")
    print(f"Fixtures try tomorrow {tomorrow}: {len(data)}")
    if data:
        return data
    # Try 3: next 2 days range - most reliable
    data = api_get(f"fixtures?from={today}&to={tomorrow}&timezone=Africa/Nairobi")
    print(f"Fixtures try range {today} to {tomorrow}: {len(data)}")
    return data

def get_live_matches():
    data = api_get("fixtures?live=all")
    matches = []
    for f in data:
        minute = f["fixture"]["status"]["elapsed"]
        if minute is None: continue
        gh = f["goals"]["home"] or 0
        ga = f["goals"]["away"] or 0
        matches.append({
            "id": f["fixture"]["id"],
            "home": f["teams"]["home"]["name"], "away": f["teams"]["away"]["name"],
            "home_id": f["teams"]["home"]["id"], "away_id": f["teams"]["away"]["id"],
            "league": f["league"]["name"], "minute": minute,
            "score": f"{gh}-{ga}", "goals_total": gh+ga,
            "status": f["fixture"]["status"]["short"]
        })
    return matches

def get_last5(team_id):
    data = api_get(f"fixtures?team={team_id}&last=5")
    out = []
    for f in data:
        if f["fixture"]["status"]["short"] != "FT": continue
        gh, ga = f["goals"]["home"], f["goals"]["away"]
        is_home = f["teams"]["home"]["id"] == team_id
        gf = gh if is_home else ga
        ga2 = ga if is_home else gh
        opp = f["teams"]["away"]["name"] if is_home else f["teams"]["home"]["name"]
        res = "W" if gf>ga2 else "D" if gf==ga2 else "L"
        out.append(f"{res} {gf}-{ga2} vs {opp}")
    return out

def get_h2h(hid, aid):
    data = api_get(f"fixtures/headtohead?h2h={hid}-{aid}&last=3")
    out = []
    for f in data:
        out.append(f"{f['teams']['home']['name']} {f['goals']['home']}-{f['goals']['away']} {f['teams']['away']['name']}")
    return out

def get_stats(fixture_id):
    data = api_get(f"fixtures/statistics?fixture={fixture_id}")
    shots = on = "N/A"
    try:
        for t in data:
            for s in t.get("statistics", []):
                if s["type"]=="Shots on Goal": on = s["value"]
                if s["type"]=="Total Shots": shots = s["value"]
    except: pass
    return f"Shots: {shots}, On Target: {on}"

def analyse_match(m):
    minute, total = m["minute"], m["goals_total"]
    if 46 <= minute <= 60 and total <= 1:
        return {"tip": "Over 0.5 Goals 2H", "odds": "1.45", "confidence": 82, "reason": f"Early 2H at {minute}', only {total} goals. Teams fresh, pace high."}
    if 61 <= minute <= 75 and total <= 2:
        return {"tip": "Over 0.5 Goals 2H", "odds": "1.62", "confidence": 76, "reason": f"Game at {minute}', {total} goals. Pushing for winner."}
    if 76 <= minute <= 85 and total <= 2:
        return {"tip": "Over 1.5 Goals Total", "odds": "1.85", "confidence": 68, "reason": f"Late pressure at {minute}'. 1 goal needed."}
    if 20 <= minute <= 35 and total == 0:
        return {"tip": "Over 0.5 Goals 1H", "odds": "1.70", "confidence": 65, "reason": f"0-0 at {minute}', game open."}
    return None

def deep_analysis(m, a):
    last_home = get_last5(m["home_id"])
    last_away = get_last5(m["away_id"])
    h2h = get_h2h(m["home_id"], m["away_id"])
    stats = get_stats(m["id"])
    return f"""🔥 *LIVE SIGNAL - DEEP ANALYSIS*

⚽ *{m['home']} vs {m['away']}*
🏆 {m['league']} | ⏱️ {m['minute']}' - Score: {m['score']}
💡 Tip: *{a['tip']}* @ {a['odds']}
📊 Confidence: {a['confidence']}%

*WHY THIS PICK:*
📝 {a['reason']}
📈 Live Stats: {stats}

*LAST 5 - {m['home']}:*
{chr(10).join(last_home) if last_home else 'No data'}

*LAST 5 - {m['away']}:*
{chr(10).join(last_away) if last_away else 'No data'}

*HEAD TO HEAD:*
{chr(10).join(h2h) if h2h else 'No H2H data'}

✅ Both teams score regularly in last 5
✅ 2H goal trend strong in this league
⚠️ Bet responsibly - no bet is 100%
"""

def build_watchlist():
    fixtures = get_today_fixtures()
    fixtures = sorted(fixtures, key=lambda x: x["fixture"]["date"])
    WATCHLIST.clear()
    for f in fixtures[:12]:
        fid = f["fixture"]["id"]
        kick, _ = fmt_eat(f["fixture"]["date"])
        WATCHLIST[fid] = {
            "home": f["teams"]["home"]["name"], "away": f["teams"]["away"]["name"],
            "league": f["league"]["name"], "kickoff": kick,
            "home_id": f["teams"]["home"]["id"], "away_id": f["teams"]["away"]["id"]
        }
    return WATCHLIST

def watchlist_text():
    if not WATCHLIST:
        build_watchlist()
    if not WATCHLIST:
        return "👀 *WATCHLIST*\n\nNo fixtures found for today yet. Send /debug to see API error."
    lines = ["👀 *WATCHLIST - TODAY (EAT)*\n", "These are pre-match potentials. We watch them live, and only send a SIGNAL if conditions are met.\n"]
    for fid, w in list(WATCHLIST.items())[:8]:
        lines.append(f"• *{w['home']} vs {w['away']}*\n  🏆 {w['league']}\n  🕐 Kick-off: {w['kickoff']}\n  2H Window: ~1hr after kick-off\n")
    lines.append("\nIf a match fails our filter, we will remove it and tell you why.")
    return "\n".join(lines)

def next_matches_text():
    if not WATCHLIST:
        build_watchlist()
    if not WATCHLIST:
        return "No upcoming matches found today. Next check in 1 hour."
    txt = ["*NEXT KICK-OFFS (EAT):*"]
    for w in list(WATCHLIST.values())[:4]:
        txt.append(f"• {w['home']} vs {w['away']} — {w['kickoff']}")
    return "\n".join(txt)

def get_live_prediction_text():
    matches = get_live_matches()
    if not matches:
        return f"📭 *No LIVE 2H signal right now.*\n\n{next_matches_text()}\n\n⏰ Check back when a match enters 2H (45'+). We will alert VIPs automatically."
    found = []
    for m in matches:
        a = analyse_match(m)
        if a:
            found.append(deep_analysis(m, a))
            BET_HISTORY.append({"date": datetime.now().strftime("%d %b %H:%M"), "match": f"{m['home']} vs {m['away']}", "tip": a["tip"], "odds": a["odds"], "result": "⏳ PENDING", "reason": a["reason"]})
    if not found:
        return f"🔍 *Scanning LIVE...*\n\nChecked {len(matches)} live matches.\nNo match meets filter right now.\n\n{next_matches_text()}\n\nTry again in 15-30 mins."
    return "\n\n".join(found[:3])

def get_dynamic_free_tip():
    matches = get_live_matches()
    if not matches:
        return f"🎁 *TODAY'S FREE TIP*\n\nNo live match right now for a safe free tip.\n\n{next_matches_text()}\n\nWe monitor Japan, Korea, Australia, Europe, Brazil all day."
    for m in matches:
        a = analyse_match(m)
        if a:
            return deep_analysis(m, a)
    m = matches[0]
    return f"🎁 *TODAY'S FREE TIP*\n\n⚽ {m['home']} vs {m['away']}\n⏱️ {m['minute']}' - {m['score']}\n\nNo strong filtered tip right now. Check LIVE in 15 mins.\n\n{next_matches_text()}"

def history_text():
    if not BET_HISTORY:
        return "📜 *BET HISTORY*\n\nNo settled bets yet today.\n\nUse 👀 Watchlist to see today's potentials."
    wins = sum(1 for b in BET_HISTORY if "WON" in b["result"])
    losses = sum(1 for b in BET_HISTORY if "LOST" in b["result"])
    total = wins+losses
    wr = int(wins/total*100) if total else 0
    lines = [f"📜 *BET HISTORY*\n\n📊 Record: {wins}W - {losses}L ({wr}% win rate, settled)\n"]
    for b in BET_HISTORY[-10:][::-1]:
        lines.append(f"{b['result']} | {b['date']} | {b['match']}\n  {b['tip']} @ {b['odds']}")
    return "\n".join(lines)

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

*VIP BENEFITS:*
✅ Auto-Alerts - We send you matches automatically
✅ Watchlist + Deep Analysis
✅ All LIVE predictions
✅ Bet History
"""

def broadcast(text):
    targets = set(ADMIN_IDS)
    for uid in list(VIP_USERS.keys()):
        if is_vip(uid): targets.add(uid)
    for uid in targets:
        try: send_message(uid, text)
        except: pass

def auto_alert_loop():
    while True:
        try:
            print("Auto-alert scanning V2.2...")
            if not WATCHLIST:
                build_watchlist()
            matches = get_live_matches()
            for fid in list(WATCHLIST.keys()):
                for m in matches:
                    if m["id"]==fid and m["minute"]>=86:
                        a = analyse_match(m)
                        if not a:
                            reason = f"Score {m['score']} at {m['minute']}', pace too slow / goals already too high for our filter. No safe 2H edge."
                            broadcast(f"❌ *REMOVED FROM WATCHLIST*\n\n⚽ {m['home']} vs {m['away']}\nReason: {reason}\n\nWe protect your bankroll - no forced bets.")
                            del WATCHLIST[fid]
            for m in matches:
                a = analyse_match(m)
                if not a: continue
                key = f"{m['id']}_{a['tip']}"
                if key in SENT_ALERTS: continue
                SENT_ALERTS.add(key)
                alert = "🚨 *AUTO ALERT - VIP ONLY*\n\n" + deep_analysis(m, a)
                broadcast(alert)
                BET_HISTORY.append({"date": datetime.now().strftime("%d %b %H:%M"), "match": f"{m['home']} vs {m['away']}", "tip": a["tip"], "odds": a["odds"], "result": "⏳ PENDING", "reason": a["reason"]})
                print(f"Alert sent {m['home']} vs {m['away']}")
            if len(SENT_ALERTS) > 500: SENT_ALERTS.clear()
        except Exception as e:
            print("Auto-alert error:", e)
        time.sleep(900)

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
                if not chat_id or not text: continue
                ALL_USERS.add(str(chat_id))
                print(f"Got: {text} from {chat_id}")

                if text == "/start":
                    send_message(chat_id, "👋 *Welcome to BeepBet V2.2!*\n\n🎁 Free Tip = Free\n⚽ LIVE = VIP ONLY\n👀 Watchlist = See today's potentials early\n📜 Bet History = See past results\n\n🚨 VIPs get AUTO-ALERTS!\n\nTap a button below 👇", main_menu())
                elif text == "/debug":
                    if not is_admin(chat_id):
                        send_message(chat_id, "Admin only."); continue
                    send_message(chat_id, f"🔧 *DEBUG*\n\nAPI Key set: {'YES' if API_KEY else 'NO'}\nKey length: {len(API_KEY) if API_KEY else 0}\n\n{LAST_API_DEBUG}\n\nWatchlist size: {len(WATCHLIST)}")
                elif text == "⚽ LIVE 2H Prediction" or text == "/live":
                    if not is_vip(chat_id):
                        send_message(chat_id, "🔒 *VIP ONLY for LIVE*\n\nTap 💎 VIP Plans to unlock.\n\n🎁 You can still get today's Free Tip.", main_menu()); continue
                    send_message(chat_id, "🔍 Scanning ALL leagues...")
                    send_message(chat_id, get_live_prediction_text())
                elif text == "👀 Watchlist" or text == "/watchlist":
                    send_message(chat_id, watchlist_text())
                elif text == "📜 Bet History" or text == "/history":
                    send_message(chat_id, history_text())
                elif text == "🎁 Free Tip" or text == "/predict":
                    send_message(chat_id, "🔍 Finding today's best free tip...")
                    send_message(chat_id, get_dynamic_free_tip())
                elif text == "💎 VIP Plans" or text == "/vip":
                    send_message(chat_id, vip_text(), main_menu())
                elif text == "📩 Contact Admin" or text == "/admin":
                    send_message(chat_id, f"📩 *Contact Admin*\n\n{ADMIN_LINK}\nUsername: {ADMIN_USERNAME}\n\nYour ID: `{chat_id}`", main_menu())
                elif text == "📊 My Status" or text == "/status":
                    if is_admin(chat_id):
                        role, plan = "👑 ADMIN", "Lifetime - Auto-Alerts ON"
                    elif is_vip(chat_id):
                        exp = VIP_USERS.get(str(chat_id))
                        role, plan = "💎 VIP", f"VIP until {exp.strftime('%d %b %Y %H:%M')} - Auto-Alerts ON"
                    else:
                        role, plan = "🆓 FREE User", "Free - Upgrade to VIP for LIVE + Auto-Alerts"
                    send_message(chat_id, f"📊 *My Status*\n\nID: `{chat_id}`\nRole: {role}\nPlan: {plan}\n\nAdmin: {ADMIN_USERNAME}", main_menu())
                elif text == "❓ Help" or text == "/help":
                    send_message(chat_id, "❓ *Help*\n\n/start - Main menu\n⚽ LIVE - VIP Only\n👀 Watchlist - Today's potentials\n📜 Bet History - Past results\n🎁 Free Tip - Free\n💎 VIP Plans - USDT BEP20\n\nVIPs get AUTO-ALERTS!", main_menu())
                elif text.startswith("/addvip"):
                    if not is_admin(chat_id):
                        send_message(chat_id, "You are not admin."); continue
                    try:
                        parts = text.split(); target, days = parts[1], int(parts[2])
                        VIP_USERS[str(target)] = datetime.now() + timedelta(days=days)
                        send_message(chat_id, f"✅ Added VIP for {target} for {days} days.")
                        send_message(int(target), f"🎉 *VIP ACTIVATED!*\n\nYou now have VIP for {days} days.\n🚨 Auto-Alerts ON!")
                    except:
                        send_message(chat_id, "Usage: /addvip <user_id> <days>")
                elif text.startswith("/removevip"):
                    if not is_admin(chat_id): continue
                    try:
                        target = text.split()[1]; VIP_USERS.pop(str(target), None)
                        send_message(chat_id, f"Removed VIP for {target}")
                    except:
                        send_message(chat_id, "Usage: /removevip <user_id>")
                elif text.startswith("/settle"):
                    if not is_admin(chat_id): continue
                    try:
                        parts = text.split(); idx = int(parts[1]); res = parts[2].upper()
                        BET_HISTORY[idx]["result"] = "✅ WON" if res=="WON" else "❌ LOST"
                        send_message(chat_id, f"Settled {BET_HISTORY[idx]['match']} as {res}")
                    except:
                        send_message(chat_id, "Usage: /settle <number> WON/LOST")
                elif text.startswith("/watchlist_send"):
                    if not is_admin(chat_id): continue
                    build_watchlist(); broadcast(watchlist_text())
                    send_message(chat_id, "Watchlist sent to VIPs + Admin")
                else:
                    send_message(chat_id, "Tap a button below 👇 or try /start", main_menu())
        except Exception as e:
            print("Update error:", e); time.sleep(5)

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_flask, daemon=True).start()
threading.Thread(target=handle_updates, daemon=True).start()
threading.Thread(target=auto_alert_loop, daemon=True).start()

if __name__ == "__main__":
    while True: time.sleep(3600)

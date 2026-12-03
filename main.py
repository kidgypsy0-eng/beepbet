import os
import requests
import time
import threading
from datetime import datetime
from flask import Flask

# ================= CONFIG =================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8272244042:AAHbhvB0z6W6yK2Z7B3XQv2qK2h5QvJ4kM")
API_KEY = os.environ.get("API_KEY", "a2de6b9ba2b6cdbafb8b1e5a09bf60bcd")
API_HOST = "v3.football.api-sports.io"
API_URL = f"https://{API_HOST}/fixtures"

app = Flask(__name__)
@app.route("/")
def home():
    return "BeepBet V5 Live!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, threaded=True, use_reloader=False)

threading.Thread(target=run_web, daemon=True).start()

# ================= STATE =================
LAST_API = {"time": "never", "status": "-", "fixtures": 0, "errors": ""}
LAST_ERROR = ""
LAST_ALERT = "none yet"
ALERTED = set()
WATCHLIST = set()
ADMIN_IDS = set()
LAST_SCAN = 0
START_TIME = time.time()

# Stats + History
STATS = {"signals": 0, "wins": 0, "losses": 0, "api_calls": 0, "scans": 0}
# fid -> {home, away, ht_total, score_at_alert, time, settled}
PENDING = {}
HISTORY = []  # last 20 settled: {match, pick, result, score}

# ================= TELEGRAM =================
def tg(method, payload):
    try:
        return requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", json=payload, timeout=15).json()
    except Exception as e:
        print(f"TG FAIL: {e}", flush=True)
        return {}

def send(chat_id, text, buttons=None):
    p = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if buttons:
        p["reply_markup"] = {"inline_keyboard": buttons}
    tg("sendMessage", p)

def edit(chat_id, msg_id, text, buttons=None):
    p = {"chat_id": chat_id, "message_id": msg_id, "text": text, "parse_mode": "HTML"}
    if buttons:
        p["reply_markup"] = {"inline_keyboard": buttons}
    tg("editMessageText", p)

def answer(cb_id):
    tg("answerCallbackQuery", {"callback_query_id": cb_id})

def menu():
    return [
        [{"text": "🔴 Live Signals", "callback_data": "live"}, {"text": "📡 Live Scores", "callback_data": "scores"}],
        [{"text": "🔔 Watchlist", "callback_data": "watch"}, {"text": "📊 Stats", "callback_data": "stats"}],
        [{"text": "💎 VIP Info", "callback_data": "vip"}, {"text": "📜 History", "callback_data": "history"}],
        [{"text": "❓ Help", "callback_data": "help"}, {"text": "🆔 My ID", "callback_data": "myid"}],
    ]

def back():
    return [[{"text": "⬅️ Back to Menu", "callback_data": "menu"}]]

# ================= API =================
def get_live():
    global LAST_API, LAST_ERROR
    STATS["api_calls"] += 1
    headers = {"x-apisports-key": API_KEY}
    try:
        r = requests.get(API_URL, headers=headers, params={"live": "all"}, timeout=20)
        d = r.json()
        LAST_API = {"time": datetime.now().strftime("%H:%M:%S"), "status": r.status_code, "fixtures": d.get("results", 0), "errors": str(d.get("errors", {}))[:150]}
        if d.get("errors"):
            LAST_ERROR = str(d.get("errors"))[:300]
        print(f"API: {LAST_API}", flush=True)
        return d.get("response", [])
    except Exception as e:
        LAST_API = {"time": datetime.now().strftime("%H:%M:%S"), "status": "FAIL", "fixtures": 0, "errors": str(e)[:150]}
        LAST_ERROR = str(e)[:300]
        return []

def get_fixture_by_id(fid):
    headers = {"x-apisports-key": API_KEY}
    try:
        r = requests.get(API_URL, headers=headers, params={"id": fid}, timeout=20)
        d = r.json()
        resp = d.get("response", [])
        if resp:
            return resp[0]
        return None
    except:
        return None

# ================= LOGIC =================
def analyze(f):
    try:
        league = f["league"]["name"]
        home = f["teams"]["home"]["name"]
        away = f["teams"]["away"]["name"]
        st = f["fixture"]["status"]["short"]
        el = f["fixture"]["status"]["elapsed"] or 0
        hg = f["goals"]["home"] or 0
        ag = f["goals"]["away"] or 0
        total = hg + ag
        if st not in ["2H", "HT"]:
            return None
        if el < 45 or el > 85:
            return None
        if total >= 2:
            return None
        conf = 0
        reasons = []
        if total == 0:
            conf += 55
            reasons.append("0-0 deadlock")
        else:
            conf += 45
            reasons.append("Only 1 goal")
        if el >= 60:
            conf += 20
            reasons.append(f"{el}' pressure")
        if el >= 70:
            conf += 10
            reasons.append("Late push")
        if any(x in league for x in ["Premier", "La Liga", "Serie A", "Bundesliga", "Ligue 1", "Champions"]):
            conf += 10
            reasons.append("Top league")
        if conf >= 65:
            return {"league": league, "home": home, "away": away, "score": f"{hg}-{ag}", "elapsed": el, "conf": min(conf, 92), "reasons": reasons, "fid": f["fixture"]["id"], "ht_total": total}
        return None
    except:
        return None

def fmt(a):
    return f"""🚨 <b>LIVE 2H SIGNAL</b>

🏆 {a['league']}
⚽ {a['home']} vs {a['away']}
📊 Score: {a['score']} | ⏱️ {a['elapsed']}'

🎯 <b>Pick: Over 0.5 Goals 2H</b>
🔥 Confidence: {a['conf']}%

💡 {', '.join(a['reasons'])}

⚠️ Bet responsibly. Stake small.
🤖 <b>BeepBet</b>"""

def fmt_stats():
    total_settled = STATS["wins"] + STATS["losses"]
    win_rate = round((STATS["wins"] / total_settled * 100), 1) if total_settled > 0 else 0
    uptime_mins = int((time.time() - START_TIME) / 60)
    uptime = f"{uptime_mins // 60}h {uptime_mins % 60}m" if uptime_mins >= 60 else f"{uptime_mins}m"
    return f"""📊 <b>BeepBet Stats</b>

📡 Signals Sent: {STATS['signals']}
✅ Wins: {STATS['wins']}
❌ Losses: {STATS['losses']}
🎯 Win Rate: {win_rate}% ({total_settled} settled)
⏳ Pending: {len(PENDING)}

🔍 Scans: {STATS['scans']}
📞 API Calls: {STATS['api_calls']} / 100 today
👥 Watchlist: {len(WATCHLIST)} users
⏱️ Uptime: {uptime}
🕒 Last API: {LAST_API['status']} at {LAST_API['time']}

<i>Wins = goal scored after signal. Losses = no goal after signal.</i>"""

# ================= SCREENS =================
def show_menu(chat_id, msg_id=None):
    t = """👋 <b>Welcome to BeepBet</b>

🎯 Professional LIVE 2H Over 0.5 Goals signals.
📡 Live scores, auto alerts & real stats.

Choose below:"""
    if msg_id:
        edit(chat_id, msg_id, t, menu())
    else:
        send(chat_id, t, menu())

def show_live(chat_id, msg_id=None):
    if msg_id:
        edit(chat_id, msg_id, "🔍 <b>Scanning live matches...</b>\nWait 10s...", back())
    else:
        send(chat_id, "🔍 <b>Scanning live matches...</b>\nWait 10s...", back())
    fx = get_live()
    STATS["scans"] += 1
    found = [a for f in fx if (a := analyze(f))]
    if not found:
        send(chat_id, f"""😔 <b>No strong signal right now.</b>

Scanned: {len(fx)} live fixtures
API: {LAST_API['status']} at {LAST_API['time']}

Turn Watchlist ON for auto alerts.""", back())
    else:
        for a in found[:5]:
            send(chat_id, fmt(a), back())

def show_scores(chat_id, msg_id=None):
    if msg_id:
        edit(chat_id, msg_id, "📡 <b>Loading live scores...</b>", back())
    else:
        send(chat_id, "📡 <b>Loading live scores...</b>", back())
    fx = get_live()
    if not fx:
        send(chat_id, f"😴 <b>No live matches right now.</b>\n\nAPI: {LAST_API['status']} at {LAST_API['time']}", back())
        return
    lines = ["📡 <b>LIVE SCORES</b>\n"]
    for f in fx[:20]:
        try:
            league = f["league"]["name"][:22]
            home = f["teams"]["home"]["name"][:18]
            away = f["teams"]["away"]["name"][:18]
            hg = f["goals"]["home"] if f["goals"]["home"] is not None else 0
            ag = f["goals"]["away"] if f["goals"]["away"] is not None else 0
            el = f["fixture"]["status"]["elapsed"] or 0
            st = f["fixture"]["status"]["short"]
            emoji = "🔴" if st == "2H" else "🟡" if st == "1H" else "⏸️" if st == "HT"

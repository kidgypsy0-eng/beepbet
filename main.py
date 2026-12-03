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
    return "BeepBet V5.1 Live!"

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
STATS = {"signals": 0, "wins": 0, "losses": 0, "api_calls": 0, "scans": 0}
PENDING = {}
HISTORY = []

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
    except Exception:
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
    except Exception:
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
    if uptime_mins >= 60:
        uptime = f"{uptime_mins // 60}h {uptime_mins % 60}m"
    else:
        uptime = f"{uptime_mins}m"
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
📡 Live scores, auto alerts and real stats.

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
    found = []
    for f in fx:
        a = analyze(f)
        if a:
            found.append(a)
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
            if st == "2H":
                emoji = "🔴"
            elif st == "1H":
                emoji = "🟡"
            elif st == "HT":
                emoji = "⏸️"
            else:
                emoji = "⚪"
            lines.append(f"{emoji} <b>{el}'</b> {home} {hg}-{ag} {away}\n   <i>{league}</i>")
        except Exception:
            continue
    lines.append(f"\nShowing {min(len(fx), 20)} of {len(fx)} live matches")
    lines.append(f"Updated: {datetime.now().strftime('%H:%M:%S')}")
    send(chat_id, "\n".join(lines), back())

# ================= HANDLERS =================
def on_msg(chat_id, text):
    if not ADMIN_IDS:
        ADMIN_IDS.add(chat_id)
    cmd = text.strip().lower()
    if cmd == "/start":
        show_menu(chat_id)
    elif cmd == "/live":
        show_live(chat_id)
    elif cmd == "/scores":
        show_scores(chat_id)
    elif cmd == "/stats":
        send(chat_id, fmt_stats(), back())
    elif cmd == "/history":
        if not HISTORY:
            send(chat_id, "📜 <b>No settled signals yet.</b>\n\nSignals will appear here after matches finish.", back())
        else:
            lines = ["📜 <b>Recent Results</b>\n"]
            for h in HISTORY[-10:][::-1]:
                e = "✅" if h["result"] == "WIN" else "❌"
                lines.append(f"{e} {h['match']} — {h['score']} — {h['result']}")
            send(chat_id, "\n".join(lines), back())
    elif cmd in ["/watchlist", "/watch"]:
        WATCHLIST.add(chat_id)
        send(chat_id, f"✅ <b>Watchlist ON</b>\nWatching: {len(WATCHLIST)} users", back())
    elif cmd == "/unwatch":
        WATCHLIST.discard(chat_id)
        send(chat_id, "❌ Watchlist OFF", back())
    elif cmd == "/myid":
        send(chat_id, f"🆔 Your ID:\n<code>{chat_id}</code>", back())
    elif cmd == "/debug":
        if chat_id not in ADMIN_IDS:
            send(chat_id, f"⛔ Admin only.\nYour ID: <code>{chat_id}</code>", back())
            return
        send(chat_id, f"""🔧 <b>DEBUG V5.1</b>

Time: {datetime.now().strftime('%H:%M:%S')}
API: {LAST_API}
Error: {LAST_ERROR or 'none'}
Watchlist: {len(WATCHLIST)}
Alerted: {len(ALERTED)}
Pending: {len(PENDING)}
Stats: {STATS}
Last Alert: {LAST_ALERT}
Key: {API_KEY[:4]}... ({len(API_KEY)} chars)
Admins: {list(ADMIN_IDS)}
""", back())
    elif cmd == "/vip":
        send(chat_id, """💎 <b>BeepBet VIP</b>

✅ All Live 2H signals
✅ Instant auto alerts
✅ VIP-only high confidence picks

📩 To join VIP, DM the admin here in Telegram.""", back())
    elif cmd == "/help":
        send(chat_id, """❓ <b>Help</b>

🔴 Live Signals - Check now
📡 Live Scores - All live matches
🔔 Watchlist - Auto alerts
📊 Stats - Wins / Losses / Win Rate
📜 History - Last results

Just tap buttons.""", back())
    else:
        show_menu(chat_id)

def on_cb(chat_id, msg_id, data, cb_id):
    answer(cb_id)
    if data == "menu":
        show_menu(chat_id, msg_id)
    elif data == "live":
        show_live(chat_id, msg_id)
    elif data == "scores":
        show_scores(chat_id, msg_id)
    elif data == "watch":
        if chat_id in WATCHLIST:
            WATCHLIST.discard(chat_id)
            edit(chat_id, msg_id, "❌ <b>Watchlist OFF</b>", back())
        else:
            WATCHLIST.add(chat_id)
            edit(chat_id, msg_id, f"✅ <b>Watchlist ON</b>\nWatching: {len(WATCHLIST)} users", back())
    elif data == "stats":
        edit(chat_id, msg_id, fmt_stats(), back())
    elif data == "history":
        if not HISTORY:
            edit(chat_id, msg_id, "📜 <b>No settled signals yet.</b>\n\nSignals will appear here after matches finish.", back())
        else:
            lines = ["📜 <b>Recent Results</b>\n"]
            for h in HISTORY[-10:][::-1]:
                e = "✅" if h["result"] == "WIN" else "❌"
                lines.append(f"{e} {h['match']} — {h['score']} — {h['result']}")
            edit(chat_id, msg_id, "\n".join(lines), back())
    elif data == "vip":
        edit(chat_id, msg_id, """💎 <b>BeepBet VIP</b>

✅ All Live 2H signals
✅ Instant auto alerts
✅ VIP-only high confidence picks

📩 To join VIP, DM the admin here in Telegram.""", back())
    elif data == "help":
        edit(chat_id, msg_id, """❓ <b>Help</b>

🔴 Live Signals - Check now
📡 Live Scores - All live matches
🔔 Watchlist - Auto alerts ON/OFF
📊 Stats - Wins / Losses
📜 History - Last results""", back())
    elif data == "myid":
        edit(chat_id, msg_id, f"🆔 Your ID:\n<code>{chat_id}</code>", back())

# ================= LOOPS =================
def send_alert(a):
    STATS["signals"] += 1
    PENDING[a["fid"]] = {"home": a["home"], "away": a["away"], "ht_total": a["ht_total"], "score_at": a["score"], "time": time.time(), "league": a["league"]}
    for uid in list(WATCHLIST):
        send(uid, fmt(a), back())

def auto_loop():
    global LAST_SCAN, LAST_ALERT
    print("AUTO LOOP STARTED", flush=True)
    while True:
        try:
            if time.time() - LAST_SCAN < 1200:
                time.sleep(60)
                continue
            fx = get_live()
            STATS["scans"] += 1
            sent = False
            for f in fx:
                a = analyze(f)
                if a and a["fid"] not in ALERTED:
                    ALERTED.add(a["fid"])
                    send_alert(a)
                    LAST_ALERT = f"{a['home']} vs {a['away']} {datetime.now().strftime('%H:%M')}"
                    sent = True
                    break
            print(f"SCAN: {len(fx)} fixtures, sent={sent}", flush=True)
            LAST_SCAN = time.time()
            time.sleep(60)
        except Exception as e:
            print(f"LOOP FAIL: {e}", flush=True)
            time.sleep(60)

def settle_loop():
    print("SETTLE LOOP STARTED", flush=True)
    while True:
        try:
            time.sleep(300)
            for fid in list(PENDING.keys()):
                info = PENDING[fid]
                if time.time() - info["time"] < 3000:
                    continue
                f = get_fixture_by_id(fid)
                if not f:
                    continue
                st = f["fixture"]["status"]["short"]
                if st in ["FT", "AET", "PEN"]:
                    hg = f["goals"]["home"] or 0
                    ag = f["goals"]["away"] or 0
                    final_total = hg + ag
                    is_win = final_total > info["ht_total"]
                    if is_win:
                        STATS["wins"] += 1
                        result = "WIN"
                        emoji = "✅"
                    else:
                        STATS["losses"] += 1
                        result = "LOSS"
                        emoji = "❌"
                    HISTORY.append({"match": f"{info['home']} vs {info['away']}", "score": f"{hg}-{ag}", "result": result})
                    del HISTORY[:-20]
                    del PENDING[fid]
                    msg = f"""{emoji} <b>RESULT — {result}</b>

⚽ {info['home']} vs {info['away']}
📊 At Signal: {info['score_at']} → Final: {hg}-{ag}
🎯 Pick: Over 0.5 Goals 2H

📊 Stats: {STATS['wins']}W - {STATS['losses']}L
🤖 <b>BeepBet</b>"""
                    for uid in list(WATCHLIST):
                        send(uid, msg, back())
                    print(f"SETTLED {fid}: {result}", flush=True)
        except Exception as e:
            print(f"SETTLE FAIL: {e}", flush=True)
            time.sleep(60)

def poll_loop():
    print("POLLING STARTED", flush=True)
    offset = 0
    while True:
        try:
            r = requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates", params={"offset": offset, "timeout": 30}, timeout=35)
            for upd in r.json().get("result", []):
                offset = upd["update_id"] + 1
                if "callback_query" in upd:
                    cb = upd["callback_query"]
                    on_cb(cb["message"]["chat"]["id"], cb["message"]["message_id"], cb["data"], cb["id"])
                elif "message" in upd:
                    m = upd["message"]
                    if m.get("text") and m.get("chat", {}).get("id"):
                        on_msg(m["chat"]["id"], m["text"])
        except Exception as e:
            print(f"POLL FAIL: {e}", flush=True)
            time.sleep(5)

threading.Thread(target=auto_loop, daemon=True).start()
threading.Thread(target=settle_loop, daemon=True).start()
threading.Thread(target=poll_loop, daemon=True).start()

if __name__ == "__main__":
    print("BEEPBET V5.1 STARTED", flush=True)
    while True:
        time.sleep(3600)

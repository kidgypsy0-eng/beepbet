import os
import requests
from datetime import date
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
FOOTBALL_KEY = os.environ.get("FOOTBALL_DATA_KEY")

HEADERS = {"X-Auth-Token": FOOTBALL_KEY}
BASE = "https://api.football-data.org/v4"

def get_matches(params):
    try:
        r = requests.get(f"{BASE}/matches", headers=HEADERS, params=params, timeout=20)
        r.raise_for_status()
        return r.json().get("matches", [])
    except Exception as e:
        print(f"API Error: {e}")
        return None

def format_score(m):
    s = m["score"]["fullTime"]
    if s["home"] is not None:
        return f"{s['home']}-{s['away']}"
    return "vs"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "⚽ *Football Bot Ready!*\n\n"
        "/today - Today's Fixtures\n"
        "/tomorrow - Tomorrow's Fixtures\n"
        "/live - Live Scores\n"
        "/standings - Premier League Table\n"
        "/pl - Premier League Fixtures Today\n"
        "/laliga - La Liga Fixtures Today\n"
        "/ucl - Champions League Fixtures Today",
        parse_mode="Markdown"
    )

async def today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    today_str = str(date.today())
    matches = get_matches({"dateFrom": today_str, "dateTo": today_str})
    if matches is None:
        await update.message.reply_text("⚠️ API error. Try again in 1 minute.")
        return
    if not matches:
        await update.message.reply_text("No matches today.")
        return
    text = "📅 *Today's Fixtures:*\n\n"
    for m in matches[:25]:
        comp = m["competition"]["name"]
        home = m["homeTeam"]["shortName"]
        away = m["awayTeam"]["shortName"]
        text += f"🏆 {comp}\n{home} {format_score(m)} {away} - {m['status']}\n\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def tomorrow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from datetime import timedelta
    tmr = str(date.today() + timedelta(days=1))
    matches = get_matches({"dateFrom": tmr, "dateTo": tmr})
    if matches is None:
        await update.message.reply_text("⚠️ API error. Try again in 1 minute.")
        return
    if not matches:
        await update.message.reply_text("No matches tomorrow.")
        return
    text = "📅 *Tomorrow's Fixtures:*\n\n"
    for m in matches[:25]:
        comp = m["competition"]["name"]
        home = m["homeTeam"]["shortName"]
        away = m["awayTeam"]["shortName"]
        text += f"🏆 {comp}\n{home} {format_score(m)} {away}\n\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def live(update: Update, context: ContextTypes.DEFAULT_TYPE):
    matches = get_matches({"status": "LIVE"})
    if matches is None:
        await update.message.reply_text("⚠️ API error. Try again in 1 minute.")
        return
    if not matches:
        await update.message.reply_text("No live matches right now.")
        return
    text = "🔴 *Live Scores:*\n\n"
    for m in matches[:25]:
        home = m["homeTeam"]["shortName"]
        away = m["awayTeam"]["shortName"]
        score = m["score"]["fullTime"]
        minute = m.get("minute") or ""
        text += f"{home} {score['home']}-{score['away']} {away} ({minute}')\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def standings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        r = requests.get(f"{BASE}/competitions/PL/standings", headers=HEADERS, timeout=20)
        r.raise_for_status()
        table = r.json()["standings"][0]["table"]
    except Exception as e:
        print(e)
        await update.message.reply_text("⚠️ Could not load standings.")
        return
    text = "🏆 *Premier League Table:*\n\n"
    for t in table:
        text += f"{t['position']}. {t['team']['shortName']} - {t['points']} pts ({t['playedGames']} P)\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def league_fixtures(update: Update, context: ContextTypes.DEFAULT_TYPE, code, name):
    today_str = str(date.today())
    matches = get_matches({"competitions": code, "dateFrom": today_str, "dateTo": today_str})
    if matches is None:
        await update.message.reply_text("⚠️ API error.")
        return
    if not matches:
        await update.message.reply_text(f"No {name} matches today.")
        return
    text = f"📅 *{name} Today:*\n\n"
    for m in matches:
        home = m["homeTeam"]["shortName"]
        away = m["awayTeam"]["shortName"]
        text += f"{home} {format_score(m)} {away} - {m['status']}\n"
    await update.message.reply_text(text, parse_mode="Markdown")

async def pl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await league_fixtures(update, context, "PL", "Premier League")

async def laliga(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await league_fixtures(update, context, "PD", "La Liga")

async def ucl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await league_fixtures(update, context, "CL", "Champions League")

def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("today", today))
    app.add_handler(CommandHandler("tomorrow", tomorrow))
    app.add_handler(CommandHandler("live", live))
    app.add_handler(CommandHandler("standings", standings))
    app.add_handler(CommandHandler("pl", pl))
    app.add_handler(CommandHandler("laliga", laliga))
    app.add_handler(CommandHandler("ucl", ucl))
    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()

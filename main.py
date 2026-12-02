import os
import logging
import re
from datetime import date
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes
)
from provider import LikeProvider, ProviderError

BOT_NAME = "FF LIKE BD👑"
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
DAILY_LIMIT = int(os.getenv("DAILY_LIMIT", "3"))
DEFAULT_REGION = os.getenv("DEFAULT_REGION", "bd").lower()
PUBLIC_URL = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
PORT = int(os.getenv("PORT", "10000"))
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "").strip()

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
log = logging.getLogger("ff-like-bd")
provider = LikeProvider()
usage = {}

def usage_key(update):
    return (str(update.effective_user.id), date.today().isoformat())

def is_admin(update):
    return bool(update.effective_user and update.effective_user.id in ADMIN_IDS)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("❤️ Send Likes", callback_data="like_help"),
         InlineKeyboardButton("📖 Help", callback_data="help")],
        [InlineKeyboardButton("ℹ️ About", callback_data="about")]
    ]
    await update.message.reply_text(
        f"👑 *Welcome to {BOT_NAME}*\n\n"
        "🔥 Free Fire Like Service\n━━━━━━━━━━━━━━━━━━\n"
        "UID দিয়ে request পাঠান:\n`/like 123456789`\n\n"
        "⚠️ API সংযুক্ত না থাকলে Like পাঠানো হবে না।",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Commands*\n`/like <uid>` — Like request\n"
        "`/like <region> <uid>` — Region সহ request\n"
        "`/status` — API status\n`/info` — Bot information\n`/help` — Help",
        parse_mode="Markdown"
    )

async def info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"👑 *{BOT_NAME}*\nPremium Dark + Blue edition.\n"
        "এটি Garena-এর official product নয়।",
        parse_mode="Markdown"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔌 Like API: " + ("Configured" if provider.configured else "Not configured")
        + "\nConfigured মানেই live service verified নয়।"
    )

async def like(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) == 1:
        region, uid = DEFAULT_REGION, context.args[0]
    elif len(context.args) == 2:
        region, uid = context.args[0].lower(), context.args[1]
    else:
        await update.message.reply_text("ব্যবহার: `/like 123456789` অথবা `/like bd 123456789`", parse_mode="Markdown")
        return

    if not re.fullmatch(r"[A-Za-z]{2,5}", region) or not re.fullmatch(r"\d{6,15}", uid):
        await update.message.reply_text("❌ Region বা UID সঠিক নয়। UID 6–15 সংখ্যার হতে হবে।")
        return

    key = usage_key(update)
    used = usage.get(key, 0)
    if not is_admin(update) and used >= DAILY_LIMIT:
        await update.message.reply_text(f"আজকের free limit ({DAILY_LIMIT}) শেষ।")
        return

    if not provider.configured:
        await update.message.reply_text(
            "⚠️ Like API এখনো সংযুক্ত নয়।\nUID যাচাই করা হয়েছে, কিন্তু কোনো Like পাঠানো হয়নি।"
        )
        return

    msg = await update.message.reply_text("⏳ Request processing...")
    try:
        result = await provider.send_likes(region, uid)
        usage[key] = used + 1
        await msg.edit_text(
            "✅ *Provider confirmed success*\n"
            f"UID: `{uid}`\nRegion: `{region.upper()}`\n"
            f"Likes added: `{result.get('likes_added', 'Unknown')}`\n"
            f"Player: `{result.get('nickname', 'Unknown')}`",
            parse_mode="Markdown"
        )
    except ProviderError as exc:
        await msg.edit_text(f"❌ Request failed: {exc}")

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text("⛔ Admin only.")
        return
    await update.message.reply_text(
        f"👑 Admin panel\nAPI configured: {'Yes' if provider.configured else 'No'}\n"
        f"Tracked usage entries: {len(usage)}"
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "like_help":
        await q.message.reply_text("❤️ `/like bd 123456789` লিখুন।", parse_mode="Markdown")
    elif q.data == "help":
        await q.message.reply_text("📖 `/like <region> <uid>`", parse_mode="Markdown")
    elif q.data == "about":
        await q.message.reply_text(f"👑 {BOT_NAME}\nUnofficial community bot.")

def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN missing. Set BOT_TOKEN in Render Environment.")
    if not PUBLIC_URL:
        raise SystemExit("RENDER_EXTERNAL_URL missing. Deploy this version as a Render Web Service.")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("info", info))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("like", like))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CallbackQueryHandler(button_handler))

    log.info("Starting %s webhook on port %s", BOT_NAME, PORT)
    app.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path="telegram",
        webhook_url=f"{PUBLIC_URL}/telegram",
        secret_token=WEBHOOK_SECRET or None,
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=False
    )

if __name__ == "__main__":
    main()

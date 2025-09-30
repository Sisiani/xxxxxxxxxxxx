import logging
import os
import json
import re
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

# ============== CONFIG ==============
# Recommended: set TOKEN as an environment variable on Railway.
TOKEN = os.environ.get("TOKEN", "8311865694:AAHrQDLSJcFKOztBj8X2PtMafk7U7AML0Uo")
# Numeric admin ID (the person who will reply 'تایید' in the GROUP to approve users)
ADMIN_ID = int(os.environ.get("ADMIN_ID", "6277910360"))
GROUP_ID = int(os.environ.get("GROUP_ID", "-1003086390705"))
CHANNEL_LINK = os.environ.get("CHANNEL_LINK", "https://t.me/NEURANAcademy")

EXCHANGE_LINKS = {
    "XT": "https://www.xtfarsi.net/en/accounts/register?ref=1133",
    "TOOBIT": "https://www.toobit.com/t/lpOdP4",
    "OURBIT": "https://www.ourbit.com/register?inviteCode=S3ZCNR",
    "BITUNIX": "https://www.bitunix.com/register?vipCode=hajamin",
}

USERS_FILE = "users.json"

# ============== BUTTON LABELS ==============
BTN_JOIN_ACADEMY = "⚡️ عضویت در Neuran academy 💰"
BTN_SUBS = "💳 دریافت اشتراک"
BTN_BONUS = "🚀 دریافت بونس ویژه"
BTN_PROFILE = "📊 مشخصات حساب"
BTN_SUPPORT = "🛠 پشتیبانی"

BTN_HAVE_ACCOUNT = "از قبل حساب دارم"
BTN_NEED_ACCOUNT = "حساب ندارم ساخت حساب"
BTN_ADMIN_BROADCAST = "📣 ارسال پیام همگانی (ادمین)"

# ============== LOGGER ==============
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


# ============== simple JSON store helpers ==============
def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_users(data):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_or_update_user(user_id, username=None, exchange=None, uid=None, approved=None):
    users = load_users()
    key = str(user_id)
    entry = users.get(key, {})
    if username is not None:
        entry["username"] = username
    if exchange is not None:
        entry["exchange"] = exchange
    if uid is not None:
        entry["uid"] = uid
    if approved is not None:
        entry["approved"] = approved
    users[key] = entry
    save_users(users)


# ============== HANDLERS ==============
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    add_or_update_user(user.id, username=user.username or "")

    # Reply keyboard layout: first row single big button, then two-by-two
    keyboard = [
        [KeyboardButton(BTN_JOIN_ACADEMY)],
        [KeyboardButton(BTN_SUBS), KeyboardButton(BTN_BONUS)],
        [KeyboardButton(BTN_PROFILE), KeyboardButton(BTN_SUPPORT)],
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text("به ربات Neuran Academy خوش آمدید 🚀\nلطفا یکی از گزینه‌ها را انتخاب کنید:", reply_markup=reply_markup)

    # If the user is admin, send an extra admin-only inline button (only visible to admin)
    if user.id == ADMIN_ID:
        admin_kb = InlineKeyboardMarkup([[InlineKeyboardButton("📣 ارسال پیام همگانی", callback_data="admin_broadcast")]])
        await update.message.reply_text("منوی ادمین:", reply_markup=admin_kb)


# When user presses "دریافت اشتراک"
async def send_exchange_choices(chat_id, bot, message=None):
    kb = InlineKeyboardMarkup(
        [[InlineKeyboardButton(name, callback_data=f"exchange:{name}")] for name in EXCHANGE_LINKS.keys()]
    )
    if message:
        await bot.send_message(chat_id, "لطفا یکی از صرافی‌ها را انتخاب کنید:", reply_markup=kb)
    else:
        return kb


async def message_text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    user = update.effective_user
    uid = user.id

    # Admin broadcast flow: if admin set waiting flag, next text is broadcast content
    if user.id == ADMIN_ID and context.user_data.get("waiting_broadcast"):
        broadcast_text = text
        users = load_users()
        sent = 0
        for target_id in list(users.keys()):
            try:
                await context.bot.send_message(int(target_id), broadcast_text)
                sent += 1
            except Exception:
                pass
        context.user_data["waiting_broadcast"] = False
        await update.message.reply_text(f"پیام برای {sent} کاربر ارسال شد ✅")
        return

    # If user is entering UID (stateful)
    if context.user_data.get("waiting_for_uid"):
        exchange = context.user_data.get("exchange", "صرافی")
        entered_uid = text
        add_or_update_user(uid, username=user.username or "", exchange=exchange, uid=entered_uid, approved=False)

        # send to group for admin to review
        group_msg = (
            f"درخواست عضویت جدید 🔔\n"
            f"صرافی: {exchange}\n"
            f"UID: {entered_uid}\n"
            f"یوزر: @{user.username if user.username else 'ندارد'}\n"
            f"تله آیدی: {uid}"
        )
        try:
            await context.bot.send_message(GROUP_ID, group_msg)
            await update.message.reply_text("UID شما برای بررسی به ادمین ارسال شد. منتظر تایید بمانید.")
        except Exception as e:
            await update.message.reply_text("خطا در ارسال به گروه بررسی. لطفا مطمئن شوید ربات عضو گروه است و GROUP_ID درست است.")
            logger.exception(e)

        context.user_data["waiting_for_uid"] = False
        return

    # Menu buttons handling (ReplyKeyboard)
    if text == BTN_SUBS:
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(name, callback_data=f"exchange:{name}")] for name in EXCHANGE_LINKS.keys()])
        await update.message.reply_text("لطفا یکی از صرافی‌ها را انتخاب کنید:", reply_markup=kb)
        return

    if text == BTN_SUPPORT:
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("مراجعه به پشتیبانی", url="https://t.me/AIireza_1383")]])
        await update.message.reply_text("برای پشتیبانی روی دکمه زیر بزنید:", reply_markup=kb)
        return

    if text == BTN_JOIN_ACADEMY:
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("رفتن به کانال NEURAN Academy", url=CHANNEL_LINK)]])
        await update.message.reply_text("برای عضویت در کانال رسمی:", reply_markup=kb)
        return

    if text == BTN_BONUS:
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("تماس با پشتیبانی", url="https://t.me/AIireza_1383")]])
        await update.message.reply_text("برای دریافت بونس ویژه لطفاً با پشتیبانی تماس بگیرید:", reply_markup=kb)
        return

    if text == BTN_PROFILE:
        users = load_users()
        entry = users.get(str(uid))
        if not entry:
            await update.message.reply_text("اطلاعاتی برای شما ثبت نشده است. لطفاً ابتدا دریافت اشتراک را انجام دهید.")
            return
        exchange = entry.get("exchange", "-")
        user_uid = entry.get("uid", "-")
        approved = entry.get("approved", False)
        approved_text = "تایید شده ✅" if approved else "تایید نشده ❌\nشما باید اول اشتراک تهیه کنید."
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("پشتیبانی", url="https://t.me/AIireza_1383")]])
        await update.message.reply_text(f"📊 مشخصات حساب شما:\nصرافی: {exchange}\nUID: {user_uid}\nوضعیت: {approved_text}", reply_markup=kb)
        return

    # fallback - if nothing matched
    await update.message.reply_text("متوجه نشدم. لطفاً از منوی اصلی یکی از گزینه‌ها را انتخاب کنید یا /start را بزنید.")


async def callback_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    # Select exchange
    if data.startswith("exchange:"):
        exchange = data.split(":", 1)[1]
        context.user_data["exchange"] = exchange

        # edit original message to remove long list and show two new buttons
        try:
            await query.edit_message_text(f"صرافی انتخاب شده: {exchange}")
        except Exception:
            pass

        kb = InlineKeyboardMarkup(
            [
                [InlineKeyboardButton(BTN_HAVE_ACCOUNT, callback_data="have_account")],
                [InlineKeyboardButton(BTN_NEED_ACCOUNT, callback_data="need_account")],
            ]
        )
        await query.message.reply_text("آیا از قبل در این صرافی حساب دارید یا خیر؟", reply_markup=kb)
        return

    # User already has account -> ask for UID
    if data == "have_account":
        exchange = context.user_data.get("exchange", "صرافی")
        context.user_data["waiting_for_uid"] = True
        await query.message.reply_text(f"لطفا UID صرافی ({exchange}) خود را وارد کنید تا ادمین تایید کند و عضویت در کانال VIP برای شما آزاد شود.")
        return

    # User needs to create account -> show URL buttons (these open links)
    if data == "need_account":
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(name, url=link)] for name, link in EXCHANGE_LINKS.items()])
        await query.message.reply_text("برای ساخت حساب یکی از لینک‌های زیر را باز کنید:", reply_markup=kb)
        return

    # Admin broadcast button pressed
    if data == "admin_broadcast":
        if query.from_user.id != ADMIN_ID:
            await query.answer("شما دسترسی لازم را ندارید.", show_alert=True)
            return
        context.user_data["waiting_broadcast"] = True
        await query.message.reply_text("لطفا متن پیام همگانی را ارسال کنید. (متن را در همین چت ارسال کنید)")
        return


# Group approval handler: admin replies to the bot's group message with exactly 'تایید'
async def group_approval_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if msg.chat.id != GROUP_ID:
        return
    if not msg.reply_to_message:
        return
    if msg.text is None:
        return
    if msg.text.strip() != "تایید":
        return
    if msg.from_user.id != ADMIN_ID:
        return

    replied_text = msg.reply_to_message.text or ""
    m = re.search(r"تله آیدی:\s*(\d+)", replied_text)
    if not m:
        await msg.reply_text("نمی‌توانم آیدی کاربر را از پیام پیدا کنم. متن ارسالی باید شامل 'تله آیدی: <عدد>' باشد.")
        return
    target_id = int(m.group(1))

    # mark approved
    add_or_update_user(target_id, approved=True)

    # notify the user with a join button
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("پیوستن به کانال VIP", url=CHANNEL_LINK)]])
    try:
        await context.bot.send_message(target_id, "تبریک 🎉 حساب شما توسط ادمین تایید شد. اکنون میتوانید به کانال VIP بپیوندید 🚀", reply_markup=kb)
        await msg.reply_text("اعلان تایید برای کاربر ارسال شد ✅")
    except Exception as e:
        await msg.reply_text("خطا: ارسال پیام به کاربر انجام نشد. کاربر ممکن است ربات را استارت نکرده باشد یا گزینه‌های حریم خصوصی مانع شده باشد.")
        logger.exception(e)


# ============== MAIN ==============
def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(callback_query_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_text_handler))
    # approval must run after other text handlers - it's specific to group replies
    app.add_handler(MessageHandler(filters.Regex(r"^تایید$") & filters.Chat(GROUP_ID), group_approval_handler))

    # run the bot
    logger.info("Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()

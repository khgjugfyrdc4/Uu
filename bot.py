# -*- coding: utf-8 -*-
"""
یوزربات شخصی سروش + ورود از طریق چت با ربات (توکن)
فقط برای اکانت خودت.

نصب لازم:
  pip install attapy samyarpy

دو تا کتابخونه:
  attapy   -> برای چت با ربات (توکن): شماره/کد رو ازت می‌گیره
  samyarpy -> برای خودِ یوزربات (اکانت تو): بعد از ورود، قابلیت‌ها روشن میشن

روند:
  1) اسکریپت رو اجرا کن
  2) تو پیوی همون ربات (با توکن پایین) /start بزن
     - اگه قبلاً وارد شده بودی: میگه "روشن هست"
     - اگه نه: شماره‌تو با +98 بفرست، بعد کدی که سروش میفرسته رو بده
  3) بعد از ورود موفق، دستورهای زیر از اکانت خودت کار می‌کنن:
     ساعت روشن/خاموش | منشی روشن/خاموش | ری‌اکشن روشن/خاموش
     دوست/دشمن/سکوت/حذف لیست (روی پیام طرف ریپلای کن) | بلاک (توی پیوی)
     فرمت <متن> | سیستم | فال | خروج (سلف رو کامل از اکانت خارج میکنه)
     پینگ | حساب <عبارت ریاضی> | رمز [طول] | مورس <متن>
     یادداشت <متن> | یادداشت‌ها | حذف یادداشت <شماره>
     پین (ریپلای رو پیام) | آنپین | حذف <تعداد> (حذف آخرین پیام‌های خودت تو همون چت)
     تاریخ

فقط صاحب اولیه (اولین کسی که با موفقیت /start بزنه و وارد بشه)
میتونه از این ربات لاگین/استفاده کنه؛ بقیه هیچ جوابی نمیگیرن.
"""
import asyncio
import ast
import json
import operator
import os
import random
import secrets
import string
import time
import re
import uuid
import base64
import hashlib
from datetime import datetime, timedelta, timezone

from attapy import Robot
from samyarpy import SoroushClient, events
from samyarpy.sessions import StringSession
from samyarpy.tl import functions
from samyarpy.errors import SessionPasswordNeededError, PhoneCodeInvalidError

VERSION = "v6-2026-12-03"
START_TIME = time.time()
BOT_TOKEN = "70129166:yLXt-TWDLTrPRjPSImFH-CK338x-G8cTtng"
IRAN = timezone(timedelta(hours=3, minutes=30))

try:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE_DIR = os.getcwd()

SESSION_FILE = os.path.join(BASE_DIR, "session.txt")
DATA_FILE = os.path.join(BASE_DIR, "my_data.json")

DEFAULT_DATA = {
    "friends": [], "enemies": [], "muted": [],
    "clock_on": False, "secretary_on": False, "react_on": False,
    "base_name": "", "owner_chat_id": None,
    "notes": [],
}


def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            for k, v in DEFAULT_DATA.items():
                d.setdefault(k, v)
            return d
        except Exception:
            pass
    return dict(DEFAULT_DATA)


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(DATA, f, ensure_ascii=False)


DATA = load_data()

bot = Robot(BOT_TOKEN)

saved = open(SESSION_FILE).read().strip() if os.path.exists(SESSION_FILE) else ""
user = SoroushClient(StringSession(saved))

login_state = {}   # chat_id -> {"step": "phone"/"code"/"password", ...}
clock_task = None

ENEMY_REPLIES = [
    "فعلاً وقتم برای این بحث نیست 😌",
    "حرفات رو شنیدم، ولی نظرم عوض نشد.",
    "با آرامش جواب می‌دم: نه 🌿",
    "اگه حرف حسابی داری بگو، وگرنه شب خوش 🌙",
    "ممنون که وقت گذاشتی؛ من سرگرم کارهای مهم‌ترم.",
]
SECRETARY_REPLY = "🤫 الان در دسترس نیستم، بعداً جواب می‌دم."
FORTUNES = [
    "امروز روز خوبیه برای شروع یه کار جدید 🌟",
    "یکم صبر کن، جواب سوالت نزدیکه 🔮",
    "با یکی که مدت‌هاست حرف نزدی تماس بگیر ☎️",
    "امروز حواست به خرج‌هات باشه 💸",
    "یه خبر خوب تو راهه 📩",
]
LINE = "━━━━━━━━━━━━━━━━━━"
HELP_PAGES = {
    1: ("⚙️", "تنظیمات و افراد", [
        "**ساعت روشن** / **ساعت خاموش** ← ساعت کنار اسم ⏰",
        "**منشی روشن** / **منشی خاموش** ← جواب خودکار 🤫",
        "**ریاکشن روشن** / **ریاکشن خاموش** ← ری‌اکشن 👍",
        "**سیستم** ← وضعیت همه‌چیز 📊",
        "**خروج سلف** ← خروج از اکانت 🚪",
        "**دوست** ❤️ | **دشمن** 💢 | **سکوت** 🔇 | **حذف لیست** 🗑 (ریپلای)",
        "**بلاک** ← بلاک (داخل پیوی) 🚫",
        "**لیست دوست** | **لیست دشمن** | **لیست سکوت** | **لیست ها**",
        "**آیدی** ← آیدی چت و طرف 🆔",
        "**تنظیم بیو** `متن` ← تغییر بیوگرافی",
    ]),
    2: ("🗒", "یادداشت و پیام", [
        "**یادداشت** `متن` ← ذخیره",
        "**یادداشت ها** ← نمایش همه",
        "**حذف یادداشت** `شماره` | **پاک یادداشت ها**",
        "**جستجوی یادداشت** `کلمه`",
        "**ویرایش یادداشت** `شماره متن جدید`",
        "**پین** 📌 | **آنپین** 🧹 (ریپلای)",
        "**حذف** `تعداد` ← حذف آخرین پیام‌های خودت",
        "**تکرار** `تعداد` `متن` ← حداکثر ۱۰",
        "**ذخیره** (ریپلای) ← Saved Messages 💾",
        "**آمار** ← آمار ۲۰۰ پیام آخر چت 📊",
    ]),
    3: ("🛠", "ابزارها", [
        "**پینگ** 🏓 | **تاریخ** 📅 | **آپتایم** ⏱",
        "**حساب** `عبارت` ← ماشین‌حساب 🧮",
        "**رمز** `طول` ← رمز تصادفی 🔑",
        "**مورس** `متن` | **فرمت** `متن` (فونت انگلیسی)",
        "**معکوس** `متن` | **شمار** `متن`",
        "**بزرگ** `متن` | **کوچک** `متن` (انگلیسی)",
        "**هش** `متن` | **بیس64** `متن` | **دیکد64** `متن`",
        "**یوآیدی** ← شناسه‌ی یکتا | **رنگ تصادفی** 🎨",
        "**بولد** `متن` | **ایتالیک** `متن` | **مونو** `متن`",
        "**خط خورده** `متن` | **کشیده** `متن`",
        "**اعداد فارسی** `متن` | **اعداد انگلیسی** `متن`",
    ]),
    4: ("📆", "زمان و تبدیل", [
        "**شمسی** ← تاریخ شمسی امروز",
        "**میلادی** `1405 9 12` ← شمسی به میلادی",
        "**محاسبه سن** `1375 5 12` 🎂",
        "**ساعت جهان** ← ساعت شهرهای مهم 🌍",
        "**دما** `30 c` ← c / f / k 🌡",
        "**تبدیل** `10 km mi` ← طول، وزن، حجم، داده، سرعت",
        "**باینری** `10` | **هگز** `255` | **دسیمال** `0xff`",
        "**حروف** `1234` ← عدد به حروف فارسی",
    ]),
    5: ("💰", "محاسبات و یادآور", [
        "**درصد** `20 از 500` 💯",
        "**تخفیف** `1000000 20` 🏷",
        "**تقسیم** `300000 4` 🧾",
        "**بدنی** `وزن قد` ← BMI ⚖️",
        "**یادآوری** `10 دقیقه متن` ⏰ (ثانیه / دقیقه / ساعت)",
        "**یادآوری ها** | **لغو یادآوری**",
        "**شمارش معکوس** `5` ← شمارش زنده ⏳",
    ]),
    6: ("🎮", "بازی", [
        "**بازی سنگ** | **بازی کاغذ** | **بازی قیچی** ✂️",
        "**حدس عدد** ← شروع | **حدس** `50` | **پایان حدس** 🔢",
        "**تاس** | **تاس** `3` 🎲",
        "**سکه** 🪙 | **اسلات** 🎰 | **کارت بازی** 🃏",
        "**عدد** `1 100` | **انتخاب** `الف | ب | ج`",
        "**قرعه** `2 علی رضا مینا` 🎉",
        "**جرات حقیقت** 😈",
        "**معما** 🧩 ← بعدش **جواب معما**",
    ]),
    7: ("🔮", "فال و سرگرمی", [
        "**فال** 🔮 | **فال قهوه** ☕ | **فال تاروت** 🃏",
        "**توپ جادو** `سوال` 🎱",
        "**عشقسنج** `علی مینا` 💘",
        "**شانس امروز** 🍀 | **ضریب هوشی** 🧠 | **لقب من** 👑",
        "**جوک** 😂 | **انگیزه** 💪",
        "**ضرب‌المثل** 📜 | **دانستنی** 💡",
        "**چی بخورم** 🍽 | **بیکارم** 🥱",
        "**تایپ** `متن` ← متن با انیمیشن تایپ ⌨️",
    ]),
}


def help_menu():
    lines = ["✨ **راهنمای سلف** ✨", LINE, ""]
    keys = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣"]
    for i, (emo, title, _) in HELP_PAGES.items():
        lines.append(f"{keys[i - 1]} {emo} **{title}**")
        lines.append(f"      ↳ `راهنما {i}`")
    lines += ["", LINE, "👆 روی هر دستور بزن، کپی کن و بفرست"]
    return "\n".join(lines)


def help_page(n):
    emo, title, items = HELP_PAGES[n]
    body = "\n".join("▫️ " + it for it in items)
    return f"{emo} **{title}** {emo}\n{LINE}\n\n{body}\n\n{LINE}\n🔙 منو: `راهنما`"


FANCY_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "𝒶𝒷𝒸𝒹𝑒𝒻𝑔𝒽𝒾𝒿𝓀𝓁𝓂𝓃𝑜𝓅𝓆𝓇𝓈𝓉𝓊𝓋𝓌𝓍𝓎𝓏𝒜𝐵𝒞𝒟𝐸𝐹𝒢𝐻𝐼𝒥𝒦𝐿𝑀𝒩𝒪𝒫𝒬𝑅𝒮𝒯𝒰𝒱𝒲𝒳𝒴𝒵",
)


MORSE = {
    'a': '.-', 'b': '-...', 'c': '-.-.', 'd': '-..', 'e': '.', 'f': '..-.',
    'g': '--.', 'h': '....', 'i': '..', 'j': '.---', 'k': '-.-', 'l': '.-..',
    'm': '--', 'n': '-.', 'o': '---', 'p': '.--.', 'q': '--.-', 'r': '.-.',
    's': '...', 't': '-', 'u': '..-', 'v': '...-', 'w': '.--', 'x': '-..-',
    'y': '-.--', 'z': '--..', '0': '-----', '1': '.----', '2': '..---',
    '3': '...--', '4': '....-', '5': '.....', '6': '-....', '7': '--...',
    '8': '---..', '9': '----.', ' ': '/',
}

SAFE_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg, ast.UAdd: operator.pos, ast.FloorDiv: operator.floordiv,
}


def safe_eval(expr):
    node = ast.parse(expr, mode="eval").body

    def _eval(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in SAFE_OPS:
            return SAFE_OPS[type(n.op)](_eval(n.left), _eval(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in SAFE_OPS:
            return SAFE_OPS[type(n.op)](_eval(n.operand))
        raise ValueError("عبارت نامعتبر")

    return _eval(node)


def iran_now():
    return datetime.now(IRAN)


def is_friend(uid):
    return uid in DATA["friends"]


def is_enemy(uid):
    return uid in DATA["enemies"]


def is_muted(uid):
    return uid in DATA["muted"]


def remove_from_all_lists(uid):
    for key in ("friends", "enemies", "muted"):
        if uid in DATA[key]:
            DATA[key].remove(uid)


async def clock_loop():
    last = None
    while True:
        t = iran_now().strftime("%H:%M")
        if t != last:
            try:
                await user(functions.account.UpdateProfileRequest(
                    first_name=DATA["base_name"] + " | " + t))
                last = t
            except Exception as e:
                print("name error:", e)
        await asyncio.sleep(60 - iran_now().second + 0.5)


async def user_logged_in():
    try:
        if not user.is_connected():
            await user.connect()
        return await user.is_user_authorized()
    except Exception:
        return False


def is_owner(chat_id):
    return DATA["owner_chat_id"] is None or DATA["owner_chat_id"] == chat_id


# ================= توابع کمکی دستورهای جدید =================
REMINDERS = {}
_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_TO_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa2en(s):
    return s.translate(_FA_DIGITS)


def fmt_num(x, nd=2):
    if isinstance(x, float):
        t = f"{x:,.{nd}f}".rstrip("0").rstrip(".")
        return t or "0"
    return f"{x:,}"


def gregorian_to_jalali(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + (365 * gy) + ((gy2 + 3) // 4) - ((gy2 + 99) // 100) + ((gy2 + 399) // 400) + gd + g_d_m[gm - 1]
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + days // 31
        jd = 1 + days % 31
    else:
        jm = 7 + (days - 186) // 30
        jd = 1 + (days - 186) % 30
    return jy, jm, jd


def jalali_to_gregorian(jy, jm, jd):
    jy += 1595
    days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd
    days += (jm - 1) * 31 if jm < 7 else ((jm - 7) * 30) + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)
    sal_a = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 13 and gd > sal_a[gm]:
        gd -= sal_a[gm]
        gm += 1
    return gy, gm, gd


JALALI_MONTHS = ["", "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
                 "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
WEEKDAYS_FA = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]

_ONES = ["", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه"]
_TEENS = ["ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده"]
_TENS = ["", "", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود"]
_HUNDS = ["", "صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد"]
_SCALES = ["", "هزار", "میلیون", "میلیارد", "تریلیون", "کوادریلیون"]


def _three_words(n):
    parts = []
    h, r = divmod(n, 100)
    if h:
        parts.append(_HUNDS[h])
    if r >= 20:
        t, o = divmod(r, 10)
        parts.append(_TENS[t])
        if o:
            parts.append(_ONES[o])
    elif r >= 10:
        parts.append(_TEENS[r - 10])
    elif r:
        parts.append(_ONES[r])
    return " و ".join(parts)


def num_words(n):
    if n == 0:
        return "صفر"
    if n < 0:
        return "منفی " + num_words(-n)
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    if len(groups) > len(_SCALES):
        return None
    out = []
    for i in range(len(groups) - 1, -1, -1):
        if groups[i]:
            w = _three_words(groups[i])
            out.append(w + (" " + _SCALES[i] if _SCALES[i] else ""))
    return " و ".join(out)


_UNITS = {
    "length": {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000, "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344},
    "mass": {"mg": 0.000001, "g": 0.001, "kg": 1, "t": 1000, "oz": 0.028349523125, "lb": 0.45359237},
    "volume": {"ml": 0.001, "l": 1, "gal": 3.785411784, "cup": 0.2365882365},
    "data": {"b": 1, "kb": 1024, "mb": 1024 ** 2, "gb": 1024 ** 3, "tb": 1024 ** 4},
    "speed": {"ms": 1, "kmh": 1 / 3.6, "mph": 0.44704},
}


def convert_units(val, a, b):
    a, b = a.lower(), b.lower()
    for cat in _UNITS.values():
        if a in cat and b in cat:
            return val * cat[a] / cat[b]
    return None


async def put(event, txt):
    """متن رو جای پیام خودت ویرایش می‌کنه (اگه نشد ریپلای میده)"""
    try:
        await event.edit(txt)
    except Exception:
        await event.reply(txt)


async def _reminder_task(chat_id, delay, text, rid):
    try:
        await asyncio.sleep(delay)
        await user.send_message(chat_id, f"⏰ **یادآوری:**\n{text}")
    except asyncio.CancelledError:
        raise
    except Exception as e:
        print("reminder error:", repr(e))
    finally:
        REMINDERS.pop(rid, None)



GUESS = {}          # chat_id -> [عدد مخفی, تعداد حدس]
LAST_RIDDLE = {}    # chat_id -> جواب آخرین معما

JOKES = [
    "کامپیوترم اینقدر کنده که هنوز داره به سؤال «شما ربات نیستید؟» فکر می‌کنه 😄",
    "باتری گوشیم شد ۱٪؛ دو تا گزینه داشتم: شارژ کنم یا با ترس زندگی کنم 🔋",
    "ساعت ۳ شب: «فردا زود می‌خوابم». ساعت ۳:۰۱: «فقط یه ویدیوی دیگه...» 📱",
    "رژیم گرفتم! دیروز نصف کیک رو خوردم، نصف دیگه‌ش رو هم فردا 🍰",
    "معلم: فاصله‌ی زمین تا خورشید چقدره؟ شاگرد: آقا ما هنوز تا مدرسه نرسیدیم، خورشید که جای خود داره 😅",
    "به آقای مهندس میگن چرا دیر اومدی؟ میگه ترافیک بود. میگن همه که ترافیک بودن! میگه آره، ولی من بیشتر توش بودم 🚗",
    "صبح با خودم عهد بستم امروز حوصله‌م سر نره؛ تا ظهر هم پای عهدم بودم... بعدش خوابیدم 😴",
    "WiFi: «من فقط ۲ تا خط دارم.» گوشی: «من پیام خوندم و جواب ندادم.» دل: «من همه‌ش ضعیفم.» 📶",
]
QUOTES = [
    "هر روز یه قدم کوچیک، آخرش میشه یه مسیر بزرگ 🚶",
    "سخت‌ترین قسمت کار، شروع کردنه؛ بقیه‌ش عادته 💪",
    "اشتباه کردن یعنی داری تلاش می‌کنی، نه اینکه شکست خوردی 🌱",
    "امروز بهتر از دیروز، همین کافیه ✨",
    "کسی که صبر می‌کنه، زمانش رو هم با خودش همراه می‌کنه ⏳",
    "منتظر انگیزه نباش؛ شروع کن تا انگیزه خودش بیاد 🔥",
    "آروم ولی ثابت، از تند و نامنظم جلوتره 🐢",
    "تو از چیزی که فکر می‌کنی تواناتری 🌟",
]
RIDDLES = [
    ("چیه که هرچی ازش برداری بزرگ‌تر میشه؟", "چاله 🕳"),
    ("چیه که پا نداره ولی راه میره؟", "ساعت ⏰"),
    ("چیه که دندون داره ولی چیزی نمی‌خوره؟", "شانه"),
    ("چیه که همیشه جلوته ولی نمی‌تونی ببینیش؟", "آینده 🔮"),
    ("چیه که با اسم بردنش از بین میره؟", "سکوت 🤫"),
    ("چیه که سر داره ولی مو نداره؟", "سنجاق / میخ 📌"),
    ("چیه که هرچی بیشتر خشک کنی، خیس‌تر میشه؟", "حوله 🧻"),
    ("چیه که شکسته میشه ولی هیچ‌وقت دست بهش نخورده؟", "قول 🤝"),
]
TRUTHS = [
    "آخرین دروغی که گفتی چی بود؟",
    "بزرگ‌ترین ترست چیه؟",
    "چه عادتی داری که از بقیه قایمش می‌کنی؟",
    "آخرین باری که از ته دل خندیدی کی بود؟",
    "اگه یه روز نامرئی بودی، اول چه کاری می‌کردی؟",
]
DARES = [
    "یه جمله‌ی خوشگل برای آخرین مخاطبت بفرست 💬",
    "تا ۱ دقیقه فقط با ایموجی حرف بزن 😎",
    "یه سلفی بامزه بگیر و بفرست 🤳",
    "ده تا شنا برو و بعدش بگو چند تا شد 💪",
    "یه شعر دو خطی همین الان بساز 📜",
]
TAROT = [
    ("🃏 دیوانه", "شروع تازه و جرأت ریسک"),
    ("🎩 شعبده‌باز", "توانایی و ابتکار؛ همه‌چیز دستته"),
    ("🌙 کاهنه", "به شهودت اعتماد کن"),
    ("👑 امپراتور", "نظم و تصمیم‌گیری محکم"),
    ("💞 عاشقان", "انتخابی مهم تو راهه"),
    ("🛡 ارابه", "پیروزی با اراده"),
    ("🦁 قدرت", "با آرامش از پس مشکل برمیای"),
    ("⭐ ستاره", "امید و آرامش بعد از سختی"),
    ("🌑 ماه", "همه‌چیز واضح نیست؛ عجله نکن"),
    ("☀️ خورشید", "شادی و موفقیت"),
    ("🎡 چرخ شانس", "تغییر در راهه"),
    ("🌍 جهان", "تکمیل یه مرحله و شروع بعدی"),
]
COFFEE = [
    "☕ یه خبر خوب از راه دور تو راهه.",
    "☕ به‌زودی با یه دوست قدیمی ارتباط می‌گیری.",
    "☕ تو کارت گره‌ای هست که با صبر باز میشه.",
    "☕ یه فرصت جدید دم در منتظره؛ در رو باز کن.",
    "☕ پولی که خرج می‌کنی برمی‌گرده، ولی حواست به خرج‌ها باشه.",
    "☕ سفر کوتاهی تو افقه.",
]
BALL = ["بله قطعاً ✅", "احتمالش زیاده 👍", "نمی‌دونم، بعداً بپرس 🤔", "به نظرم نه ❌",
        "اصلاً روش حساب نکن 🚫", "همه نشونه‌ها میگن آره ✨", "بهتره صبر کنی ⏳", "قطعاً نه 🙅"]
PROVERBS = [
    ("آب که از سر گذشت چه یک وجب چه صد وجب", "وقتی کار از کار گذشته، کم و زیادش فرقی نداره"),
    ("از ماست که بر ماست", "مشکل‌هامون بیشتر از کارهای خودمونه"),
    ("با یک گل بهار نمیشه", "با یک نشونه نمیشه به نتیجه رسید"),
    ("عجله کار شیطونه", "کار با عجله خراب میشه"),
    ("قطره قطره جمع گردد وانگهی دریا شود", "پس‌انداز و تلاش کم، کم‌کم بزرگ میشه"),
    ("کار از محکم‌کاری عیب نمی‌کنه", "احتیاط هیچ‌وقت ضرر نداره"),
]
FACTS = [
    "عسل اگه درست نگهداری بشه، عملاً خراب نمیشه 🍯",
    "هشت‌پا سه تا قلب داره 🐙",
    "یه روز روی زهره از یه سالش طولانی‌تره 🪐",
    "از نظر گیاه‌شناسی، موز جزو توت‌هاست 🍌",
    "قلب میگو تو سرشه 🦐",
    "زرافه هم مثل آدم ۷ تا مهره‌ی گردن داره 🦒",
    "نور خورشید حدود ۸ دقیقه طول می‌کشه تا به زمین برسه ☀️",
    "کوالاها هم مثل آدم اثر انگشت دارن 🐨",
]
FOODS = ["چلوکباب", "قورمه‌سبزی", "قیمه", "آبگوشت", "کوکو سبزی", "عدس‌پلو", "کباب ترکی", "زرشک‌پلو با مرغ",
         "املت", "کشک بادمجون", "فسنجون", "اش رشته", "پیتزا", "ماکارونی", "سوپ جو", "کتلت"]
ACTIVITIES = ["یه فیلم ببین 🎬", "یه قدم تو خیابون بزن 🚶", "یه دوست قدیمی رو پیام بده 💬",
              "اتاقت رو مرتب کن 🧹", "یه چیز جدید یاد بگیر 📚", "یه آهنگ جدید پیدا کن 🎧",
              "یه نقاشی ساده بکش 🎨", "یه لیوان چای دم کن ☕", "ده دقیقه ورزش کن 🏃"]
NICK_A = ["شجاع", "خنگول", "افسانه‌ای", "بامزه", "خوابالو", "نابغه", "شیطون", "باحال", "مهربون", "تنبل"]
NICK_B = ["پنگوئن", "شیر", "گربه", "دایناسور", "قهرمان", "ماهی", "خرس", "ببر", "پاندا", "روباه"]
SLOTS = ["🍒", "🍋", "🔔", "⭐", "💎", "7️⃣"]
CARD_RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
CARD_SUITS = ["♠️", "♥️", "♦️", "♣️"]


# ================= چت لاگین با ربات (توکن) =================
@bot.on_message(commands=["start"])
async def start(message):
    try:
        await handle_start(message)
    except Exception as e:
        await message.reply(f"⚠️ خطای داخلی:\n{type(e).__name__}: {e}")


async def handle_start(message):
    try:
        print("MSG-API:", [n for n in dir(message) if not n.startswith("_")])
    except Exception:
        pass
    chat_id = message.chat_id
    if not is_owner(chat_id):
        return  # این ربات فقط برای صاحبش کار می‌کنه، به بقیه جواب نمیده
    if DATA["owner_chat_id"] is None:
        DATA["owner_chat_id"] = chat_id
        save_data()
    if await user_logged_in():
        await message.reply("✅ یوزربات از قبل روشن و وصل است.")
        return
    login_state[chat_id] = {"step": "phone"}
    await message.reply("شماره‌ت رو با کد کشور بفرست (مثلا +989123456789)")


@bot.on_message()
async def on_text(message):
    try:
        await handle_on_text(message)
    except Exception as e:
        await message.reply(f"⚠️ خطای داخلی:\n{type(e).__name__}: {e}")


async def handle_on_text(message):
    chat_id = message.chat_id
    if not is_owner(chat_id):
        return
    text = (message.text or "").strip()
    st = login_state.get(chat_id)
    if not st:
        return

    if st["step"] == "phone":
        phone = text
        try:
            if not user.is_connected():
                await user.connect()
            sent = await user.send_code_request(phone)
            st["phone"] = phone
            st["phone_code_hash"] = getattr(sent, "phone_code_hash", None)
            st["step"] = "code"
            await message.reply("کد ورودی که گرفتی رو بفرست")
        except Exception as e:
            await message.reply(f"خطا توی ارسال کد: {e}")
        return

    if st["step"] == "code":
        code = text
        try:
            await user.sign_in(phone=st["phone"], code=code,
                                phone_code_hash=st.get("phone_code_hash"))
            await finish_login(message, chat_id)
        except SessionPasswordNeededError:
            st["step"] = "password"
            await message.reply("حساب رمز دومرحله‌ای داره، رمزو بفرست")
        except PhoneCodeInvalidError:
            await message.reply("کد اشتباهه، دوباره بفرست")
        except Exception as e:
            await message.reply(f"خطا توی ورود: {e}")
        return

    if st["step"] == "password":
        password = text
        try:
            await user.sign_in(password=password)
            await finish_login(message, chat_id)
        except Exception as e:
            await message.reply(f"رمز اشتباهه یا خطا: {e}")
        return


async def finish_login(message, chat_id):
    global clock_task
    with open(SESSION_FILE, "w") as f:
        f.write(user.session.save())
    me = await user.get_me()
    DATA["base_name"] = DATA["base_name"] or me.first_name
    save_data()
    login_state.pop(chat_id, None)
    await message.reply(f"✅ با موفقیت وارد شدی: {me.first_name}")
    if DATA["clock_on"] and not (clock_task and not clock_task.done()):
        clock_task = asyncio.ensure_future(clock_loop())


# ================= دستورهای خودت (از اکانت خودت) =================
@user.on(events.NewMessage(outgoing=True))
async def my_commands(event):
    try:
        await handle_my_commands(event)
    except Exception as e:
        # به‌جای این‌که ارور فقط تو ترمینال گم بشه، همینجا تو چت نشونش میدیم
        try:
            await event.reply(f"⚠️ خطای داخلی:\n{type(e).__name__}: {e}")
        except Exception:
            print("my_commands error (و حتی ریپلای هم نشد):", repr(e))


async def handle_my_commands(event):
    global clock_task
    text = (event.raw_text or "").strip()
    text = (text.replace("ي", "ی").replace("ك", "ک")
                .replace("\u200f", "").replace("\u200e", "").strip())

    if text == "ساعت روشن":
        if clock_task and not clock_task.done():
            await event.reply("⏰ ساعت از قبل روشنه")
            return
        me = await user.get_me()
        DATA["base_name"] = me.first_name
        DATA["clock_on"] = True
        save_data()
        clock_task = asyncio.ensure_future(clock_loop())
        await event.reply("✅ ساعت روشن شد: " + iran_now().strftime("%H:%M"))
        return

    if text == "ساعت خاموش":
        if clock_task:
            clock_task.cancel()
            clock_task = None
            await user(functions.account.UpdateProfileRequest(first_name=DATA["base_name"]))
        DATA["clock_on"] = False
        save_data()
        await event.reply("⏹ ساعت خاموش شد")
        return

    if text == "منشی روشن":
        DATA["secretary_on"] = True
        save_data()
        await event.reply("🤫 منشی روشن شد")
        return

    if text == "منشی خاموش":
        DATA["secretary_on"] = False
        save_data()
        await event.reply("🔔 منشی خاموش شد")
        return

    if text in ("ری‌اکشن روشن", "ریاکشن روشن"):
        DATA["react_on"] = True
        save_data()
        await event.reply("✅ ری‌اکشن خودکار روشن شد")
        return

    if text in ("ری‌اکشن خاموش", "ریاکشن خاموش"):
        DATA["react_on"] = False
        save_data()
        await event.reply("⏹ ری‌اکشن خودکار خاموش شد")
        return

    if text in ("دوست", "دشمن", "سکوت", "حذف لیست"):
        reply_msg = await event.get_reply_message()
        if not reply_msg:
            await event.reply("باید روی پیام طرف ریپلای کنی")
            return
        target = reply_msg.sender_id
        remove_from_all_lists(target)
        if text == "دوست":
            DATA["friends"].append(target)
            msg = "❤️ به لیست دوست‌ها اضافه شد"
        elif text == "دشمن":
            DATA["enemies"].append(target)
            msg = "💢 به لیست دشمن‌ها اضافه شد"
        elif text == "سکوت":
            DATA["muted"].append(target)
            msg = "🔇 بی‌صدا شد"
        else:
            msg = "🗑 از همه‌ی لیست‌ها پاک شد"
        save_data()
        await event.reply(msg)
        return

    if text == "بلاک" and event.is_private:
        try:
            await user(functions.contacts.BlockRequest(id=event.chat_id))
            await event.reply("🚫 کاربر بلاک شد")
        except Exception as e:
            await event.reply(f"خطا: {e}")
        return

    if text.startswith("فرمت "):
        content = text[len("فرمت "):]
        await event.reply(content.translate(FANCY_MAP))
        return

    if text == "فال":
        await event.reply(random.choice(FORTUNES))
        return

    if text in ("خروج سلف", "خروج", "لاگ اوت"):
        await event.reply("🚪 در حال خروج از اکانت...")
        if clock_task:
            clock_task.cancel()
            clock_task = None
        DATA["clock_on"] = False
        save_data()
        try:
            await user.log_out()
        except Exception as e:
            print("logout error:", e)
        if os.path.exists(SESSION_FILE):
            os.remove(SESSION_FILE)
        print("خارج شدی. برای ورود دوباره اسکریپت رو ری‌استارت کن و /start رو به ربات بزن.")
        os._exit(0)

    # --- پینگ ---
    if text == "پینگ":
        t0 = time.monotonic()
        msg = await event.reply("در حال سنجش...")
        dt = (time.monotonic() - t0) * 1000
        await msg.edit(f"🏓 پونگ! {dt:.0f} میلی‌ثانیه")
        return

    # --- ماشین‌حساب ---
    if text.startswith("حساب "):
        expr = text[len("حساب "):]
        try:
            result = safe_eval(expr)
            await event.reply(f"🧮 نتیجه: {result}")
        except Exception:
            await event.reply("عبارت نامعتبره؛ فقط از + - * / % ** استفاده کن")
        return

    # --- رمز تصادفی ---
    if text.startswith("رمز"):
        parts = text.split()
        length = 12
        if len(parts) > 1 and parts[1].isdigit():
            length = max(4, min(64, int(parts[1])))
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        await event.reply(f"🔑 رمز تصادفی:\n`{pw}`")
        return

    # --- مورس ---
    if text.startswith("مورس "):
        content = text[len("مورس "):].lower()
        coded = " ".join(MORSE.get(ch, "?") for ch in content)
        await event.reply(coded)
        return

    # --- یادداشت‌ها ---
    if text.startswith("یادداشت "):
        note = text[len("یادداشت "):]
        DATA["notes"].append(note)
        save_data()
        await event.reply(f"🗒 یادداشت {len(DATA['notes'])} ذخیره شد")
        return

    if text == "یادداشت‌ها" or text == "یادداشتها":
        if not DATA["notes"]:
            await event.reply("یادداشتی نداری")
        else:
            lines = [f"{i+1}. {n}" for i, n in enumerate(DATA["notes"])]
            await event.reply("🗒 یادداشت‌ها:\n" + "\n".join(lines))
        return

    if text.startswith("حذف یادداشت "):
        idx = text[len("حذف یادداشت "):].strip()
        if idx.isdigit() and 1 <= int(idx) <= len(DATA["notes"]):
            DATA["notes"].pop(int(idx) - 1)
            save_data()
            await event.reply("🗑 حذف شد")
        else:
            await event.reply("شماره‌ی یادداشت درست نیست")
        return

    # --- پین / آنپین پیام (روی پیام طرف ریپلای کن) ---
    if text == "پین":
        reply_msg = await event.get_reply_message()
        if not reply_msg:
            await event.reply("باید روی یه پیام ریپلای کنی")
            return
        try:
            await reply_msg.pin()
            await event.reply("📌 پین شد")
        except Exception as e:
            await event.reply(f"خطا: {e}")
        return

    if text == "آنپین":
        try:
            await user.unpin_message(event.chat_id)
            await event.reply("🧹 آنپین شد")
        except Exception as e:
            await event.reply(f"خطا: {e}")
        return

    # --- حذف آخرین پیام‌های خودم در همین چت ---
    if text.startswith("حذف "):
        n = text[len("حذف "):].strip()
        if n.isdigit():
            n = int(n)
            try:
                deleted = 0
                async for m in user.iter_messages(event.chat_id, limit=n + 1):
                    if m.out:
                        await m.delete()
                        deleted += 1
                        if deleted >= n:
                            break
            except Exception as e:
                await event.reply(f"خطا: {e}")
            return

    # ===== دستورهای جدید =====
    mh = re.fullmatch(r"(?:کمک|راهنما|help|منو)(?: ([1-9]))?", fa2en(text))
    if mh:
        n = int(mh.group(1)) if mh.group(1) else 0
        if n in HELP_PAGES:
            await event.reply(help_page(n))
        elif n == 0:
            await event.reply(help_menu())
        return

    if text in ("لیست دوست", "لیست دشمن", "لیست سکوت", "لیست ها", "لیستها", "لیست‌ها"):
        groups = {
            "لیست دوست": [("❤️ **دوست‌ها**", "friends")],
            "لیست دشمن": [("💢 **دشمن‌ها**", "enemies")],
            "لیست سکوت": [("🔇 **بی‌صداها**", "muted")],
        }.get(text, [("❤️ **دوست‌ها**", "friends"), ("💢 **دشمن‌ها**", "enemies"), ("🔇 **بی‌صداها**", "muted")])
        out = []
        for title, key in groups:
            ids = DATA[key]
            block = f"{title} ({len(ids)})"
            if not ids:
                block += "\n▫️ خالیه"
            for i, uid in enumerate(ids, 1):
                name = str(uid)
                try:
                    ent = await user.get_entity(uid)
                    name = (getattr(ent, "first_name", None) or getattr(ent, "title", None) or str(uid)) + f" (`{uid}`)"
                except Exception:
                    name = f"`{uid}`"
                block += f"\n{i}. {name}"
            out.append(block)
        await event.reply("\n\n".join(out))
        return

    if text == "آیدی":
        lines = ["🆔 **آیدی‌ها**", f"▫️ چت: `{event.chat_id}`", f"▫️ فرستنده: `{event.sender_id}`"]
        rm = await event.get_reply_message()
        if rm:
            lines.append(f"▫️ طرف ریپلای‌شده: `{rm.sender_id}`")
        await event.reply("\n".join(lines))
        return

    if text == "تاس":
        await event.reply(f"🎲 **{random.randint(1, 6)}**")
        return

    if text == "سکه":
        await event.reply("🪙 **" + random.choice(["شیر", "خط"]) + "**")
        return

    if text.startswith("عدد "):
        parts = text.split()
        if len(parts) == 3 and parts[1].lstrip("-").isdigit() and parts[2].lstrip("-").isdigit():
            a, b = int(parts[1]), int(parts[2])
            if a > b:
                a, b = b, a
            await event.reply(f"🔢 **{random.randint(a, b)}**")
        else:
            await event.reply("فرمت: عدد 1 100")
        return

    if text.startswith("انتخاب "):
        opts = [o.strip() for o in text[len("انتخاب "):].split("|") if o.strip()]
        if len(opts) < 2:
            await event.reply("فرمت: انتخاب گزینه۱ | گزینه۲ | گزینه۳")
        else:
            await event.reply("🎯 **" + random.choice(opts) + "**")
        return

    if text.startswith("معکوس "):
        await event.reply(text[len("معکوس "):][::-1])
        return

    if text.startswith("شمار "):
        content = text[len("شمار "):]
        await event.reply(
            "🔠 **شمارش**\n"
            f"▫️ حروف: **{len(content)}**\n"
            f"▫️ بدون فاصله: **{len(content.replace(' ', ''))}**\n"
            f"▫️ کلمه‌ها: **{len(content.split())}**"
        )
        return

    if text.startswith("بزرگ "):
        await event.reply(text[len("بزرگ "):].upper())
        return

    if text.startswith("کوچک "):
        await event.reply(text[len("کوچک "):].lower())
        return

    if text.startswith("تکرار "):
        parts = text.split(None, 2)
        if len(parts) == 3 and parts[1].isdigit():
            n = max(1, min(10, int(parts[1])))
            for _ in range(n):
                await event.respond(parts[2])
                await asyncio.sleep(0.7)
        else:
            await event.reply("فرمت: تکرار 3 سلام")
        return

    if text in ("پاک یادداشت ها", "پاک یادداشتها", "پاک یادداشت‌ها"):
        DATA["notes"] = []
        save_data()
        await event.reply("🗑 همه‌ی یادداشت‌ها پاک شد")
        return

    if text == "آپتایم":
        sec = int(time.time() - START_TIME)
        h, rem = divmod(sec, 3600)
        m, sc = divmod(rem, 60)
        await event.reply(f"⏱ **آپتایم:** {h} ساعت و {m} دقیقه و {sc} ثانیه")
        return

    # ===== دستورهای جدید (صفحه ۲) =====
    tn = fa2en(text)

    # --- تاریخ و زمان ---
    if text == "شمسی":
        now = iran_now()
        jy, jm, jd = gregorian_to_jalali(now.year, now.month, now.day)
        await event.reply(
            "📆 **تاریخ شمسی**\n"
            f"▫️ {WEEKDAYS_FA[now.weekday()]} {jd} {JALALI_MONTHS[jm]} {jy}\n"
            f"▫️ عددی: {jy}/{jm:02d}/{jd:02d}\n"
            f"▫️ ساعت: {now.strftime('%H:%M:%S')}"
        )
        return

    m = re.fullmatch(r"میلادی (\d{4}) (\d{1,2}) (\d{1,2})", tn)
    if m:
        jy, jm, jd = map(int, m.groups())
        if 1 <= jm <= 12 and 1 <= jd <= 31:
            gy, gm, gd = jalali_to_gregorian(jy, jm, jd)
            await event.reply(f"📅 **میلادی:** {gy}-{gm:02d}-{gd:02d}")
        else:
            await event.reply("تاریخ شمسی درست نیست")
        return

    m = re.fullmatch(r"محاسبه سن (\d{4}) (\d{1,2}) (\d{1,2})", tn)
    if m:
        from datetime import date
        jy, jm, jd = map(int, m.groups())
        try:
            gy, gm, gd = jalali_to_gregorian(jy, jm, jd)
            b = date(gy, gm, gd)
            t = iran_now().date()
            years = t.year - b.year - ((t.month, t.day) < (b.month, b.day))
            try:
                nxt = b.replace(year=b.year + years + 1)
            except ValueError:
                nxt = date(b.year + years + 1, 3, 1)
            await event.reply(
                "🎂 **محاسبه سن**\n"
                f"▫️ سن: **{years}** سال\n"
                f"▫️ تعداد روز زندگی: **{fmt_num((t - b).days)}**\n"
                f"▫️ تا تولد بعدی: **{(nxt - t).days}** روز"
            )
        except Exception:
            await event.reply("تاریخ تولد درست نیست")
        return

    if text in ("ساعت جهان", "ساعت جهانی"):
        cities = [("🇮🇷 تهران", "Asia/Tehran", 3.5), ("🇦🇪 دبی", "Asia/Dubai", 4),
                  ("🇷🇺 مسکو", "Europe/Moscow", 3), ("🇹🇷 استانبول", "Europe/Istanbul", 3),
                  ("🇬🇧 لندن", "Europe/London", 0), ("🇩🇪 برلین", "Europe/Berlin", 1),
                  ("🇺🇸 نیویورک", "America/New_York", -5), ("🇺🇸 لس‌آنجلس", "America/Los_Angeles", -8),
                  ("🇯🇵 توکیو", "Asia/Tokyo", 9), ("🇨🇳 پکن", "Asia/Shanghai", 8)]
        utc_now = datetime.now(timezone.utc)
        lines = ["🌍 **ساعت جهان**"]
        for name, tz, off in cities:
            try:
                from zoneinfo import ZoneInfo
                t = utc_now.astimezone(ZoneInfo(tz))
            except Exception:
                t = utc_now + timedelta(hours=off)
            lines.append(f"▫️ {name}: **{t.strftime('%H:%M')}**")
        await event.reply("\n".join(lines))
        return

    # --- تبدیل‌ها ---
    m = re.fullmatch(r"دما (-?\d+(?:\.\d+)?) ?([cfkCFK])", tn)
    if m:
        v, u = float(m.group(1)), m.group(2).lower()
        c = v if u == "c" else (v - 32) * 5 / 9 if u == "f" else v - 273.15
        await event.reply(
            "🌡 **تبدیل دما**\n"
            f"▫️ سانتی‌گراد: **{fmt_num(c)}**\n"
            f"▫️ فارنهایت: **{fmt_num(c * 9 / 5 + 32)}**\n"
            f"▫️ کلوین: **{fmt_num(c + 273.15)}**"
        )
        return

    m = re.fullmatch(r"تبدیل (-?\d+(?:\.\d+)?) (\w+) (\w+)", tn)
    if m:
        v = float(m.group(1))
        r = convert_units(v, m.group(2), m.group(3))
        if r is None:
            await event.reply("واحدها درست نیستن.\nمثال: تبدیل 10 km mi\nواحدها: mm cm m km in ft yd mi | mg g kg t oz lb | ml l gal cup | b kb mb gb tb | ms kmh mph")
        else:
            await event.reply(f"🔄 **{fmt_num(v)} {m.group(2)}** = **{fmt_num(r, 4)} {m.group(3)}**")
        return

    m = re.fullmatch(r"باینری (\d+)", tn)
    if m:
        await event.reply(f"💻 **باینری:** `{bin(int(m.group(1)))[2:]}`")
        return

    m = re.fullmatch(r"هگز (\d+)", tn)
    if m:
        await event.reply(f"💻 **هگز:** `{hex(int(m.group(1)))[2:].upper()}`")
        return

    m = re.fullmatch(r"دسیمال (0[bBxXoO][0-9a-fA-F]+)", tn)
    if m:
        try:
            await event.reply(f"💻 **دسیمال:** `{int(m.group(1), 0)}`")
        except ValueError:
            await event.reply("عدد درست نیست")
        return

    m = re.fullmatch(r"حروف (-?\d+)", tn)
    if m:
        w = num_words(int(m.group(1)))
        await event.reply("🔤 " + (w if w else "عدد خیلی بزرگه"))
        return

    if text.startswith("اعداد فارسی "):
        await put(event, fa2en(text[len("اعداد فارسی "):]).translate(_TO_FA))
        return

    if text.startswith("اعداد انگلیسی "):
        await put(event, fa2en(text[len("اعداد انگلیسی "):]))
        return

    # --- محاسبات ---
    m = re.fullmatch(r"درصد (\d+(?:\.\d+)?) (?:از )?(\d+(?:\.\d+)?)", tn)
    if m:
        p, n = float(m.group(1)), float(m.group(2))
        await event.reply(f"💯 **{fmt_num(p)}٪** از **{fmt_num(n)}** = **{fmt_num(n * p / 100)}**")
        return

    m = re.fullmatch(r"تخفیف (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)", tn)
    if m:
        price, off = float(m.group(1)), float(m.group(2))
        saved_amt = price * off / 100
        await event.reply(
            "🏷 **تخفیف**\n"
            f"▫️ قیمت اصلی: {fmt_num(price)}\n"
            f"▫️ مبلغ تخفیف: {fmt_num(saved_amt)}\n"
            f"▫️ قیمت نهایی: **{fmt_num(price - saved_amt)}**"
        )
        return

    m = re.fullmatch(r"تقسیم (\d+(?:\.\d+)?) (\d+)", tn)
    if m and int(m.group(2)) > 0:
        total, k = float(m.group(1)), int(m.group(2))
        await event.reply(f"🧾 **سهم هر نفر:** {fmt_num(total / k)}\n(کل {fmt_num(total)} بین {k} نفر)")
        return

    m = re.fullmatch(r"بدنی (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)", tn)
    if m:
        w, h = float(m.group(1)), float(m.group(2))
        if 20 <= w <= 400 and 80 <= h <= 260:
            bmi = w / ((h / 100) ** 2)
            cat = ("کم‌وزن" if bmi < 18.5 else "نرمال" if bmi < 25 else "اضافه‌وزن" if bmi < 30 else "چاق")
            await event.reply(f"⚖️ **BMI:** {bmi:.1f}\n▫️ وضعیت: **{cat}**")
        else:
            await event.reply("فرمت: بدنی وزن(کیلو) قد(سانتی‌متر)\nمثال: بدنی 70 175")
        return

    # --- یادآور ---
    m = re.fullmatch(r"یاد[آا]وری (\d+) (ثانیه|دقیقه|ساعت|ث|د|س) (.+)", tn, flags=re.S)
    if m:
        n = int(m.group(1))
        mult = {"ثانیه": 1, "ث": 1, "دقیقه": 60, "د": 60, "ساعت": 3600, "س": 3600}[m.group(2)]
        delay = n * mult
        if delay < 1 or delay > 86400:
            await event.reply("زمان باید بین ۱ ثانیه تا ۲۴ ساعت باشه")
            return
        rid = secrets.token_hex(3)
        task = asyncio.ensure_future(_reminder_task(event.chat_id, delay, m.group(3), rid))
        REMINDERS[rid] = (task, m.group(3), time.time() + delay)
        await event.reply(f"✅ یادآوری ثبت شد ({n} {m.group(2)} دیگه)")
        return

    if tn in ("یادآوری ها", "یاداوری ها", "یادآوریها", "یادآوری‌ها"):
        if not REMINDERS:
            await event.reply("⏰ یادآوری فعالی نداری")
        else:
            lines = ["⏰ **یادآورهای فعال**"]
            for i, (task, txt, due) in enumerate(REMINDERS.values(), 1):
                left = max(0, int(due - time.time()))
                lines.append(f"{i}. {txt[:40]} — **{left // 60}** دقیقه و **{left % 60}** ثانیه دیگه")
            await event.reply("\n".join(lines))
        return

    if text in ("لغو یادآوری", "لغو یاداوری"):
        n = len(REMINDERS)
        for task, _, _ in list(REMINDERS.values()):
            task.cancel()
        REMINDERS.clear()
        await event.reply(f"🗑 {n} یادآوری لغو شد")
        return

    # --- یادداشت پیشرفته ---
    if text.startswith("جستجوی یادداشت "):
        q = text[len("جستجوی یادداشت "):].strip()
        found = [f"{i + 1}. {n}" for i, n in enumerate(DATA["notes"]) if q in n]
        await event.reply("🔎 **نتیجه:**\n" + "\n".join(found) if found else "چیزی پیدا نشد")
        return

    m = re.fullmatch(r"ویرایش یادداشت (\d+) (.+)", text, flags=re.S)
    if m:
        idx = int(fa2en(m.group(1)))
        if 1 <= idx <= len(DATA["notes"]):
            DATA["notes"][idx - 1] = m.group(2)
            save_data()
            await event.reply(f"✏️ یادداشت {idx} ویرایش شد")
        else:
            await event.reply("شماره‌ی یادداشت درست نیست")
        return

    if text == "ذخیره":
        rm = await event.get_reply_message()
        if not rm:
            await event.reply("باید روی یه پیام ریپلای کنی")
            return
        try:
            await rm.forward_to("me")
        except Exception:
            try:
                await user.send_message("me", rm.raw_text or rm.text or "(بدون متن)")
            except Exception as e:
                await event.reply(f"خطا: {e}")
                return
        await event.reply("💾 تو Saved Messages ذخیره شد")
        return

    # --- رمز و کد ---
    if text.startswith("هش "):
        data = text[len("هش "):].encode("utf-8")
        await event.reply(
            "🔐 **هش**\n"
            f"▫️ md5: `{hashlib.md5(data).hexdigest()}`\n"
            f"▫️ sha1: `{hashlib.sha1(data).hexdigest()}`\n"
            f"▫️ sha256: `{hashlib.sha256(data).hexdigest()}`"
        )
        return

    if tn.startswith("بیس64 "):
        await event.reply("`" + base64.b64encode(text[len("بیس64 "):].encode("utf-8")).decode() + "`")
        return

    if tn.startswith("دیکد64 "):
        try:
            await event.reply(base64.b64decode(tn[len("دیکد64 "):].strip()).decode("utf-8"))
        except Exception:
            await event.reply("متن base64 درست نیست")
        return

    if text == "یوآیدی":
        await event.reply(f"🆔 `{uuid.uuid4()}`")
        return

    # --- استایل متن ---
    if text.startswith("بولد "):
        await put(event, f"**{text[len('بولد '):]}**")
        return

    if text.startswith("ایتالیک "):
        await put(event, f"__{text[len('ایتالیک '):]}__")
        return

    if text.startswith("مونو "):
        await put(event, f"`{text[len('مونو '):]}`")
        return

    if text.startswith("خط خورده "):
        body = text[len("خط خورده "):]
        await put(event, "".join(ch + "\u0336" if not ch.isspace() else ch for ch in body))
        return

    if text.startswith("کشیده "):
        body = text[len("کشیده "):]
        await put(event, " ".join("ـ".join(w) for w in body.split(" ")))
        return

    # --- متفرقه ---
    if text == "آمار":
        mine = theirs = 0
        try:
            async for mm in user.iter_messages(event.chat_id, limit=200):
                if mm.out:
                    mine += 1
                else:
                    theirs += 1
        except Exception as e:
            await event.reply(f"خطا: {e}")
            return
        total = mine + theirs
        pct = (mine * 100 / total) if total else 0
        await event.reply(
            "📊 **آمار ۲۰۰ پیام آخر**\n"
            f"▫️ پیام‌های تو: **{mine}**\n"
            f"▫️ پیام‌های طرف مقابل: **{theirs}**\n"
            f"▫️ سهم تو: **{pct:.0f}٪**"
        )
        return

    if text.startswith("قرعه "):
        parts = text.split()[1:]
        k = 1
        if parts and fa2en(parts[0]).isdigit():
            k = int(fa2en(parts[0]))
            parts = parts[1:]
        if len(parts) >= 2 and 1 <= k <= len(parts):
            winners = random.sample(parts, k)
            await event.reply("🎉 **برنده" + ("‌ها" if k > 1 else "") + ":**\n" + "\n".join(f"🏆 {w}" for w in winners))
        else:
            await event.reply("فرمت: قرعه 2 علی رضا مینا سارا")
        return

    if text.startswith("تنظیم بیو "):
        bio = text[len("تنظیم بیو "):].strip()
        if len(bio) > 70:
            await event.reply("بیو حداکثر ۷۰ کاراکتر")
            return
        try:
            await user(functions.account.UpdateProfileRequest(about=bio))
            await event.reply("✅ بیو عوض شد")
        except Exception as e:
            await event.reply(f"خطا: {e}")
        return

    # ===== سرگرمی =====
    if text == "جوک":
        await event.reply("😂 " + random.choice(JOKES))
        return

    if text == "انگیزه":
        await event.reply("💪 **" + random.choice(QUOTES) + "**")
        return

    if text in ("جرات حقیقت", "جرأت حقیقت", "جرات یا حقیقت", "جرأت یا حقیقت"):
        if random.random() < 0.5:
            await event.reply("🤔 **حقیقت:**\n" + random.choice(TRUTHS))
        else:
            await event.reply("😈 **جرأت:**\n" + random.choice(DARES))
        return

    if text in ("بازی سنگ", "بازی کاغذ", "بازی قیچی"):
        mine = {"بازی سنگ": "سنگ", "بازی کاغذ": "کاغذ", "بازی قیچی": "قیچی"}[text]
        em = {"سنگ": "🪨", "کاغذ": "📄", "قیچی": "✂️"}
        bot_pick = random.choice(list(em))
        beats = {"سنگ": "قیچی", "کاغذ": "سنگ", "قیچی": "کاغذ"}
        if mine == bot_pick:
            res = "🤝 **مساوی!**"
        elif beats[mine] == bot_pick:
            res = "🎉 **تو بردی!**"
        else:
            res = "😎 **من بردم!**"
        await event.reply(f"{em[mine]} تو: **{mine}**\n{em[bot_pick]} من: **{bot_pick}**\n\n{res}")
        return

    if text == "حدس عدد":
        GUESS[event.chat_id] = [random.randint(1, 100), 0]
        await event.reply("🔢 یه عدد بین **۱ تا ۱۰۰** انتخاب کردم!\nبا `حدس 50` حدس بزن. برای تموم کردن: `پایان حدس`")
        return

    if text == "پایان حدس" and event.chat_id in GUESS:
        num = GUESS.pop(event.chat_id)[0]
        await event.reply(f"🏳️ بازی تموم شد. عدد **{num}** بود")
        return

    m = re.fullmatch(r"حدس (\d+)", tn)
    if m and event.chat_id in GUESS:
        g = int(m.group(1))
        st = GUESS[event.chat_id]
        st[1] += 1
        if g == st[0]:
            GUESS.pop(event.chat_id)
            await event.reply(f"🎉 **درسته!** عدد {g} بود\nتعداد حدس‌ها: **{st[1]}**")
        elif g < st[0]:
            await event.reply("⬆️ **بزرگ‌تره**")
        else:
            await event.reply("⬇️ **کوچیک‌تره**")
        return

    m = re.fullmatch(r"تاس (\d+)", tn)
    if m:
        k = max(1, min(10, int(m.group(1))))
        rolls = [random.randint(1, 6) for _ in range(k)]
        await event.reply("🎲 " + " ".join(f"**{r}**" for r in rolls) + f"\n▫️ جمع: **{sum(rolls)}**")
        return

    if text == "اسلات":
        r = [random.choice(SLOTS) for _ in range(3)]
        if len(set(r)) == 1:
            verdict = "🎉 **جکپات!!!**"
        elif len(set(r)) == 2:
            verdict = "😮 **نزدیک بود!**"
        else:
            verdict = "😅 **این دفعه نشد**"
        await event.reply("🎰 ┃ " + " ┃ ".join(r) + " ┃\n\n" + verdict)
        return

    if text == "کارت بازی":
        await event.reply(f"🃏 **{random.choice(CARD_RANKS)}** {random.choice(CARD_SUITS)}")
        return

    if text == "معما":
        q, a = random.choice(RIDDLES)
        LAST_RIDDLE[event.chat_id] = a
        await event.reply(f"🧩 **معما:**\n{q}\n\nبرای جواب: `جواب معما`")
        return

    if text == "جواب معما":
        a = LAST_RIDDLE.get(event.chat_id)
        await event.reply(f"✅ **جواب:** {a}" if a else "اول `معما` رو بزن")
        return

    if text == "فال قهوه":
        await event.reply("☕ **فال قهوه**\n\n" + random.choice(COFFEE))
        return

    if text == "فال تاروت":
        name, meaning = random.choice(TAROT)
        await event.reply(f"🔮 **فال تاروت**\n\n{name}\n▫️ {meaning}")
        return

    if text.startswith("توپ جادو "):
        await event.reply("🎱 " + random.choice(BALL))
        return

    if text.startswith("عشقسنج "):
        names = text.split()[1:]
        if len(names) == 2:
            key = "|".join(sorted(n.lower() for n in names))
            pct = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16) % 101
            hearts = pct // 10
            await event.reply(
                f"💘 **عشقسنج**\n{names[0]} ❤️ {names[1]}\n\n"
                + "💗" * hearts + "🤍" * (10 - hearts) + f"\n**{pct}٪**"
            )
        else:
            await event.reply("فرمت: عشقسنج علی مینا")
        return

    if text == "شانس امروز":
        pct = random.randint(1, 100)
        bars = pct // 10
        await event.reply("🍀 **شانس امروزت**\n" + "🟩" * bars + "⬜" * (10 - bars) + f"\n**{pct}٪**")
        return

    if text == "ضریب هوشی":
        await event.reply(f"🧠 **ضریب هوشی امروزت:** {random.randint(70, 160)}\n(کاملاً علمی! 😎)")
        return

    if text == "لقب من":
        await event.reply(f"👑 لقب تو: **{random.choice(NICK_B)} {random.choice(NICK_A)}**")
        return

    if text in ("ضرب‌المثل", "ضرب المثل", "ضربالمثل"):
        pv, meaning = random.choice(PROVERBS)
        await event.reply(f"📜 **{pv}**\n▫️ یعنی: {meaning}")
        return

    if text == "دانستنی":
        await event.reply("💡 **می‌دونستی؟**\n" + random.choice(FACTS))
        return

    if text == "چی بخورم":
        await event.reply("🍽 پیشنهاد من: **" + random.choice(FOODS) + "**")
        return

    if text == "بیکارم":
        await event.reply("🥱 " + random.choice(ACTIVITIES))
        return

    if text == "رنگ تصادفی":
        r, g, b = (random.randint(0, 255) for _ in range(3))
        await event.reply(f"🎨 **رنگ تصادفی**\n▫️ HEX: `#{r:02X}{g:02X}{b:02X}`\n▫️ RGB: `{r}, {g}, {b}`")
        return

    if text.startswith("تایپ "):
        body = text[len("تایپ "):][:80]
        if body:
            steps = min(8, len(body))
            try:
                for i in range(1, steps + 1):
                    cut = len(body) * i // steps
                    await event.edit(body[:cut] + ("▌" if i < steps else ""))
                    await asyncio.sleep(0.6)
            except Exception as e:
                print("typing error:", repr(e))
        return

    m = re.fullmatch(r"شمارش معکوس (\d{1,2})", tn)
    if m:
        n = max(1, min(10, int(m.group(1))))
        try:
            for i in range(n, 0, -1):
                await event.edit(f"⏳ **{i}**")
                await asyncio.sleep(1)
            await event.edit("🚀 **تمام!**")
        except Exception as e:
            print("countdown error:", repr(e))
        return

    # --- تاریخ/ساعت ایران ---
    if text == "تاریخ":
        await event.reply("📅 " + iran_now().strftime("%Y-%m-%d %H:%M:%S"))
        return

    if text == "سیستم":
        info = (
            "📊 وضعیت:\n"
            f"ساعت: {'روشن' if DATA['clock_on'] else 'خاموش'}\n"
            f"منشی: {'روشن' if DATA['secretary_on'] else 'خاموش'}\n"
            f"ری‌اکشن خودکار: {'روشن' if DATA['react_on'] else 'خاموش'}\n"
            f"دوست‌ها: {len(DATA['friends'])}\n"
            f"دشمن‌ها: {len(DATA['enemies'])}\n"
            f"بی‌صداها: {len(DATA['muted'])}\n"
            f"زمان ایران: {iran_now().strftime('%H:%M:%S')}"
        )
        await event.reply(info)
        return


@user.on(events.NewMessage(incoming=True))
async def incoming_handler(event):
    try:
        await handle_incoming(event)
    except Exception as e:
        print("incoming_handler error:", repr(e))


async def handle_incoming(event):
    if not event.is_private:
        return
    sender = event.sender_id
    if is_muted(sender):
        return

    if DATA["react_on"]:
        try:
            await event.react("👍")
        except Exception as e:
            print("react error:", e)

    if is_enemy(sender):
        await event.reply(random.choice(ENEMY_REPLIES))
        return

    if is_friend(sender):
        return

    if DATA["secretary_on"]:
        await event.reply(SECRETARY_REPLY)


# ================= اجرا =================
async def main():
    bot_task = await bot.start_polling()
    print("ربات ورود روشنه، منتظر /start توی پیویش هست...")
    try:
        print("BOT-API:", [n for n in dir(bot) if not n.startswith("_")])
    except Exception:
        pass

    await user.connect()
    if await user.is_user_authorized():
        me = await user.get_me()
        DATA["base_name"] = DATA["base_name"] or me.first_name
        print("یوزربات از قبل لاگینه:", me.first_name)
        global clock_task
        if DATA["clock_on"]:
            clock_task = asyncio.ensure_future(clock_loop())
        try:
            await user.send_message("me", f"✅ اسکریپت روشن شد ({VERSION}).\nبرای تست بنویس: پینگ")
        except Exception as e:
            print("startup notify error:", repr(e))

    await asyncio.gather(bot_task, user.run_until_disconnected())


asyncio.run(main())

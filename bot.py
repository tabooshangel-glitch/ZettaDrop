import secrets
import hashlib
import hmac
import json
import time
import telebot
import sqlite3
import datetime
import os
import uuid
import requests
import threading
from urllib.parse import urlencode, parse_qsl
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from flask import Flask, request, jsonify, send_from_directory
# 🔑 التوكن السري الخاص بالبوت
TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)


@app.route("/assets/models/<path:filename>")
def serve_3d_models(filename):
    models_folder = os.path.join(
        app.root_path,
        "assets",
        "models"
    )

    return send_from_directory(models_folder, filename)



CLEANADS_PLACEMENT_ID = "YOUR_CLEANADS_PLACEMENT_ID"

CLEANADS_CALLBACK_SECRET = os.getenv(
    "CLEANADS_CALLBACK_SECRET",
    "YOUR_CLEANADS_SECRET"
)
TADS_WIDGET_ID = "YOUR_TADS_WIDGET_ID"

TADS_SECRET = os.getenv(
    "TADS_SECRET",
    "YOUR_TADS_SECRET"
)

ADLOOP_ID = "YOUR_ADLOOP_ID"

ADLOOP_SECRET = os.getenv(
    "ADLOOP_SECRET",
    "YOUR_ADLOOP_SECRET"
)

# HIVIEWS CONFIGURATION

HIVIEWS_API_URL = "https://hiviews.net/sendMessage"

HIVIEWS_API_KEY = "YOUR_HIVIEWS_API_KEY"

def validate_telegram_data(init_data):
    if not TOKEN or not init_data:
        return None

    try:
        data = dict(parse_qsl(init_data, keep_blank_values=True))

        received_hash = data.pop("hash", None)
        if not received_hash:
            return None

        data_check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(data.items())
        )

        # Correct Telegram Mini App HMAC validation
        secret_key = hmac.new(
            b"WebAppData",
            TOKEN.encode("utf-8"),
            hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            return None

        auth_date = int(data.get("auth_date", 0))

        if time.time() - auth_date > 86400 or auth_date > time.time() + 60:
            return None

        user = json.loads(data.get("user", "{}"))

        if not user.get("id"):
            return None

        return user

    except (ValueError, TypeError, json.JSONDecodeError):
        return None

# 📢 المعرفات الحقيقية لقنوات التليجرام المخفية الهوية لمنع ثغرة الدخول والخروج
CHANNEL_NEWS_ID = "@Zettadropnews"  
CHANNEL_PROOFS_ID = "@Zettadropproofs"  

# 💾 تأسيس قاعدة البيانات وهندسة جداول الحماية وسجل السحب المتصفر تلقائياً

def init_db():
    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            points INTEGER DEFAULT 0,
            referred_by INTEGER DEFAULT 0,
            joined_news INTEGER DEFAULT 0,
            joined_proofs INTEGER DEFAULT 0
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS withdrawals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            address TEXT,
            network TEXT,
            points INTEGER,
            status TEXT DEFAULT 'PENDING',
            date_text TEXT,
            rejection_reason TEXT,
            processed_at TEXT
        )
    ''')

    # Safely add new columns to existing databases
    cursor.execute("PRAGMA table_info(withdrawals)")
    existing_columns = [row[1] for row in cursor.fetchall()]

    if "rejection_reason" not in existing_columns:
        cursor.execute("ALTER TABLE withdrawals ADD COLUMN rejection_reason TEXT")

    if "processed_at" not in existing_columns:
        cursor.execute("ALTER TABLE withdrawals ADD COLUMN processed_at TEXT")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ad_logs (
            user_id INTEGER,
            platform TEXT,
            click_index INTEGER DEFAULT 0,
            last_click_time TEXT,
            PRIMARY KEY (user_id, platform)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS spin_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            reward INTEGER NOT NULL,
            spun_at INTEGER NOT NULL,
            doubled INTEGER DEFAULT 0
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reward_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            source TEXT NOT NULL,
            points INTEGER NOT NULL,
            event_key TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS adsgram_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            block_id TEXT NOT NULL,
            event_key TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'PENDING',
            points INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            rewarded_at TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS richads_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            ad_unit_id TEXT,
            event_key TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'PENDING',
            points INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            rewarded_at TEXT
        )
    ''')    

    # 🎮 نظام محاولات الألعاب المستقلة
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS arcade_attempts (
            user_id INTEGER NOT NULL,
            game_id TEXT NOT NULL,
            attempts_left INTEGER NOT NULL DEFAULT 3,
            reset_at INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, game_id)
        )
    ''')

    conn.commit()
    conn.close()


init_db()

@app.route('/')
def serve_index():
    return send_from_directory(os.getcwd(), 'index.html')

@app.route('/style.css')
def serve_css():
    return send_from_directory(os.getcwd(), 'style.css')

def send_hiviews_welcome_ad(message):

    if message.chat.type != "private":
        return

    if HIVIEWS_API_KEY == "YOUR_HIVIEWS_API_KEY":
        return

    try:

        response = requests.post(
            HIVIEWS_API_URL,
            headers={
                "Authorization": HIVIEWS_API_KEY,
                "Content-Type": "application/json"
            },
            json={
                "UserId": message.from_user.id,
                "MessageId": message.message_id,
                "UserFirstName": message.from_user.first_name,
                "StartPlace": True
            },
            timeout=5
        )

        response_text = response.text.strip()

        if response.status_code == 200:
            print("HiViews response:", response_text)

        elif response_text == "No posts found for this user":
            print("HiViews: No ad available right now.")

        else:
            print(
                "HiViews error:",
                response.status_code,
                response_text
            )

    except requests.RequestException as e:

        print("HiViews request failed:", e)

@bot.message_handler(commands=['start'])
def welcome(message):

    send_hiviews_welcome_ad(message)

    user_id = message.from_user.id
   
    user_name = message.from_user.first_name if message.from_user.first_name else "Cosmo_User"  

    referred_by = 0
    command_text = message.text.split()
    if len(command_text) > 1:
        try:
            referred_by = int(command_text[1])
            if referred_by == user_id:
                referred_by = 0
        except ValueError:
            referred_by = 0

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    user_exists = cursor.fetchone()
    
    if not user_exists:
        cursor.execute(
            "INSERT INTO users (user_id, username, points, referred_by) VALUES (?, ?, ?, ?)",
            (user_id, user_name, 0, referred_by)
        )

        referral_rewarded = False

        if referred_by != 0:
            cursor.execute(
                "UPDATE users SET points = points + 50 WHERE user_id = ?",
                (referred_by,)
            )

            if cursor.rowcount == 1:
                cursor.execute("""
                    INSERT OR IGNORE INTO reward_history
                    (user_id, source, points, event_key, created_at)
                    VALUES (?, 'Referral', 50, ?, datetime('now'))
                """, (referred_by, f"referral:{user_id}"))

                referral_rewarded = True

        conn.commit()

        if referral_rewarded:
            try:
                bot.send_message(
                    referred_by,
                    "🎉 New crew member joined through your link! **+50 Points** added to your balance.",
                    parse_mode="Markdown"
                )
            except Exception:
                pass
    conn.close()

    welcome_text = f"Welcome **{user_name}** to **ZettaDrop**! 💎⚡\n\nLaunch your quantum web application below to complete official tasks, watch secure targeted ads, and bridge your earnings seamlessly!"
    
    ref_link = f"https://t.me/{bot.get_me().username}?start={user_id}"
    markup = InlineKeyboardMarkup()

    params = urlencode({
        "id": user_id,
        "name": user_name,
        "ref": ref_link,
        "v": 10
    })

    web_url = f"https://zettadrop.onrender.com/?{params}"
    
    mini_app_button = InlineKeyboardButton(text="🚀 Open ZettaDrop", web_app=WebAppInfo(url=web_url))
    markup.add(mini_app_button)
    bot.send_message(message.chat.id, welcome_text, parse_mode="Markdown", reply_markup=markup)

# 📡 بوابة الواجهة الخلفية لحساب الأرباح التناقصية وقفل الوجبات كل 11 أو 3 ساعات

@app.route('/api/user', methods=['GET'])
def get_user_data():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = int(telegram_user["id"])
    username = (
        telegram_user.get("username")
        or telegram_user.get("first_name")
        or "Cosmo_User"
    )

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    # إنشاء سجل للمستخدم إذا لم يكن موجوداً
    cursor.execute("""
        INSERT OR IGNORE INTO users
        (user_id, username, points, referred_by)
        VALUES (?, ?, 0, 0)
    """, (uid, username))

    # تحديث الاسم فقط إذا كان فارغاً
    cursor.execute("""
        UPDATE users
        SET username = ?
        WHERE user_id = ? AND (username IS NULL OR username = '')
    """, (username, uid))

    conn.commit()

    cursor.execute("""
        SELECT points, username, joined_news, joined_proofs
        FROM users WHERE user_id = ?
    """, (uid,))

    user_res = cursor.fetchone()

    points, db_username, joined_news, joined_proofs = user_res

    cursor.execute(
        "SELECT username FROM users WHERE referred_by = ?",
        (uid,)
    )
    crew = [row[0] for row in cursor.fetchall()]


    cursor.execute("""
        SELECT id, network, points, status, date_text, rejection_reason
        FROM withdrawals
        WHERE user_id = ?
        ORDER BY id DESC
    """, (uid,))

    history = [
        {
            "id": r[0],
            "network": r[1],
            "points": r[2],
            "status": r[3],
            "date": r[4],
            "reason": r[5]
        }
        for r in cursor.fetchall()
    ]

    cursor.execute("""
        SELECT platform, click_index, last_click_time
        FROM ad_logs WHERE user_id = ?
    """, (uid,))

    logs = cursor.fetchall()

    ad_states = {}
    now = datetime.datetime.utcnow()

    cooldowns = {
        "AdsGram": 12,
        "RichAds": 12,
        "SpinWheel": 12
    }

    for log in logs:
        plat, idx, last_time_str = log
        last_time = datetime.datetime.fromisoformat(last_time_str)
        cd_hours = cooldowns.get(plat, 24)
        elapsed = (now - last_time).total_seconds() / 3600

        if elapsed >= cd_hours:
            ad_states[plat] = {
                "index": 0,
                "cooldown": False,
                "remaining_seconds": 0
            }
        else:
            rem_seconds = int((cd_hours - elapsed) * 3600)
            ad_states[plat] = {
                "index": idx,
                "cooldown": True,
                "remaining_seconds": rem_seconds
            }

    # GigaPub: 15 seconds between ads, 12 hours after the fifth ad

    gigapub_log = next(
        (log for log in logs if log[0] == "GigaPub"),
        None
    )

    if not gigapub_log:
        ad_states["GigaPub"] = {
            "index": 0,
            "cooldown": False,
            "remaining_seconds": 0
        }

    else:
        _, gigapub_index, gigapub_last_time = gigapub_log

        gigapub_last_time = datetime.datetime.fromisoformat(
            gigapub_last_time
        )

        elapsed = (
            now - gigapub_last_time
        ).total_seconds()

        if gigapub_index >= 5:

            remaining = max(
                0,
                43200 - int(elapsed)
            )

            if remaining > 0:
                ad_states["GigaPub"] = {
                    "index": 5,
                    "cooldown": True,
                    "remaining_seconds": remaining
                }
            else:
                ad_states["GigaPub"] = {
                    "index": 0,
                    "cooldown": False,
                    "remaining_seconds": 0
                }

        else:

            remaining = max(
                0,
                15 - int(elapsed)
            )

            ad_states["GigaPub"] = {
                "index": gigapub_index,
                "cooldown": remaining > 0,
                "remaining_seconds": remaining
            }

    # CleanAds: 15 seconds between ads, 12 hours after the fifth ad

    cleanads_log = next(
        (log for log in logs if log[0] == "CleanAds"),
        None
    )

    if not cleanads_log:
        ad_states["CleanAds"] = {
            "index": 0,
            "cooldown": False,
            "remaining_seconds": 0
        }

    else:
        _, cleanads_index, cleanads_last_time = cleanads_log

        cleanads_last_time = datetime.datetime.fromisoformat(
            cleanads_last_time
        )

        elapsed = (
            now - cleanads_last_time
        ).total_seconds()

        if cleanads_index >= 5:

            remaining = max(
                0,
                43200 - int(elapsed)
            )

            if remaining > 0:
                ad_states["CleanAds"] = {
                    "index": 5,
                    "cooldown": True,
                    "remaining_seconds": remaining
                }
            else:
                ad_states["CleanAds"] = {
                    "index": 0,
                    "cooldown": False,
                    "remaining_seconds": 0
                }

        else:

            remaining = max(
                0,
                15 - int(elapsed)
            )

            ad_states["CleanAds"] = {
                "index": cleanads_index,
                "cooldown": remaining > 0,
                "remaining_seconds": remaining
            }   

    # TADS: 15 seconds between ads, 12 hours after the fifth ad

    tads_log = next(
        (log for log in logs if log[0] == "TADS"),
        None
    )

    if not tads_log:
        ad_states["TADS"] = {
            "index": 0,
            "cooldown": False,
            "remaining_seconds": 0
        }

    else:
        _, tads_index, tads_last_time = tads_log

        tads_last_time = datetime.datetime.fromisoformat(
            tads_last_time
        )

        elapsed = (
            now - tads_last_time
        ).total_seconds()

        if tads_index >= 5:

            remaining = max(
                0,
                43200 - int(elapsed)
            )

            if remaining > 0:
                ad_states["TADS"] = {
                    "index": 5,
                    "cooldown": True,
                    "remaining_seconds": remaining
                }
            else:
                ad_states["TADS"] = {
                    "index": 0,
                    "cooldown": False,
                    "remaining_seconds": 0
                }

        else:

            remaining = max(
                0,
                15 - int(elapsed)
            )

            ad_states["TADS"] = {
                "index": tads_index,
                "cooldown": remaining > 0,
                "remaining_seconds": remaining
            }                    

    # Adloop: 15 seconds between ads, 12 hours after the fifth ad

    adloop_log = next(
        (log for log in logs if log[0] == "Adloop"),
        None
    )

    if not adloop_log:
        ad_states["Adloop"] = {
            "index": 0,
            "cooldown": False,
            "remaining_seconds": 0
        }

    else:
        _, adloop_index, adloop_last_time = adloop_log

        adloop_last_time = datetime.datetime.fromisoformat(
            adloop_last_time
        )

        elapsed = (
            now - adloop_last_time
        ).total_seconds()

        if adloop_index >= 5:

            remaining = max(
                0,
                43200 - int(elapsed)
            )

            if remaining > 0:
                ad_states["Adloop"] = {
                    "index": 5,
                    "cooldown": True,
                    "remaining_seconds": remaining
                }
            else:
                ad_states["Adloop"] = {
                    "index": 0,
                    "cooldown": False,
                    "remaining_seconds": 0
                }

        else:

            remaining = max(
                0,
                15 - int(elapsed)
            )

            ad_states["Adloop"] = {
                "index": adloop_index,
                "cooldown": remaining > 0,
                "remaining_seconds": remaining
            }

    cursor.execute("""
        SELECT rewarded_at
        FROM adsgram_events
        WHERE user_id = ?
        AND status = 'REWARDED'
        AND rewarded_at >= datetime('now', '-12 hours')
        ORDER BY rewarded_at ASC
    """, (uid,))

    adsgram_rows = cursor.fetchall()
    adsgram_count = len(adsgram_rows)

    adsgram_remaining = 0

    if adsgram_count >= 5:
        oldest_reward = datetime.datetime.strptime(
            adsgram_rows[0][0], "%Y-%m-%d %H:%M:%S"
        )
        elapsed = (datetime.datetime.utcnow() - oldest_reward).total_seconds()
        adsgram_remaining = max(0, int(43200 - elapsed))

    ad_states["AdsGram"] = {
        "index": min(adsgram_count, 5),
        "cooldown": adsgram_count >= 5 and adsgram_remaining > 0,
        "remaining_seconds": adsgram_remaining
    }

    cursor.execute("""
        SELECT spun_at FROM spin_logs
        WHERE user_id = ?
        ORDER BY spun_at DESC
        LIMIT 1
    """, (uid,))

    spin_log = cursor.fetchone()
    remaining = 0

    if spin_log:
        remaining = max(
            0,
            43200 - (int(time.time()) - int(spin_log[0]))
        )

    ad_states["SpinWheel"] = {
        "index": 0,
        "cooldown": remaining > 0,
        "remaining_seconds": remaining
    }

    # إنشاء رابط إحالة خاص بالمستخدم
    bot_username = bot.get_me().username
    ref_link = f"https://t.me/{bot_username}?start={uid}"

    conn.close()

    return jsonify({
        "user_id": uid,
        "username": db_username or username,
        "points": points,
        "joined_news": joined_news,
        "joined_proofs": joined_proofs,
        "crew": crew,
        "history": history,
        "ad_states": ad_states,
        "ref_link": ref_link
    })


@app.route('/api/arcade/attempts', methods=['GET'])
def get_arcade_attempts():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = int(telegram_user["id"])
    now = int(time.time())

    games = [
        "cosmic-tunnel",
        "potion-lab",
        "saturn-cosmic-journey",
        "velocity-x",
        "star-catcher",
        "cloud-jumper"
    ]

    legacy_ids = {
        "potion-lab": "asteroid-rush",
        "saturn-cosmic-journey": "planet-defender"
    }

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    attempts_data = {}

    for game_id in games:
        old_id = legacy_ids.get(game_id)

        if old_id:
            cursor.execute("""
                SELECT attempts_left, reset_at
                FROM arcade_attempts
                WHERE user_id = ? AND game_id = ?
            """, (uid, game_id))

            current_record = cursor.fetchone()

            if current_record is None:
                cursor.execute("""
                    SELECT attempts_left, reset_at
                    FROM arcade_attempts
                    WHERE user_id = ? AND game_id = ?
                """, (uid, old_id))

                old_record = cursor.fetchone()

                if old_record:
                    cursor.execute("""
                        INSERT OR IGNORE INTO arcade_attempts
                        (user_id, game_id, attempts_left, reset_at)
                        VALUES (?, ?, ?, ?)
                    """, (uid, game_id, old_record[0], old_record[1]))

        cursor.execute("""
            INSERT OR IGNORE INTO arcade_attempts
            (user_id, game_id, attempts_left, reset_at)
            VALUES (?, ?, 3, 0)
        """, (uid, game_id))

        cursor.execute("""
            SELECT attempts_left, reset_at
            FROM arcade_attempts
            WHERE user_id = ? AND game_id = ?
        """, (uid, game_id))

        attempts_left, reset_at = cursor.fetchone()

        if attempts_left <= 0 and reset_at <= now:
            attempts_left = 3
            reset_at = 0

            cursor.execute("""
                UPDATE arcade_attempts
                SET attempts_left = 3, reset_at = 0
                WHERE user_id = ? AND game_id = ?
            """, (uid, game_id))

        attempts_data[game_id] = {
            "attempts_left": attempts_left,
            "reset_at": reset_at,
            "remaining_seconds": max(0, reset_at - now)
        }

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "games": attempts_data
    })


@app.route('/api/arcade/consume', methods=['POST'])
def consume_arcade_attempt():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    data = request.get_json(silent=True) or {}
    game_id = data.get("game_id")


    allowed_games = [
        "cosmic-tunnel",
        "potion-lab",
        "saturn-cosmic-journey",
        "velocity-x",
        "star-catcher",
        "cloud-jumper",

        # Legacy IDs - temporary compatibility
        "asteroid-rush",
        "planet-defender",
        "crystal-quest",
        "galaxy-pilot",
        "star-hunter"
    ]

    if game_id not in allowed_games:
        return jsonify({"error": "Invalid game"}), 400

    uid = int(telegram_user["id"])
    now = int(time.time())

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR IGNORE INTO arcade_attempts
        (user_id, game_id, attempts_left, reset_at)
        VALUES (?, ?, 3, 0)
    """, (uid, game_id))

    cursor.execute("""
        SELECT attempts_left, reset_at
        FROM arcade_attempts
        WHERE user_id = ? AND game_id = ?
    """, (uid, game_id))

    attempts_left, reset_at = cursor.fetchone()

    if attempts_left <= 0 and reset_at > now:
        conn.close()
        return jsonify({
            "success": False,
            "attempts_left": 0,
            "remaining_seconds": reset_at - now
        }), 403

    if attempts_left <= 0 and reset_at <= now:
        attempts_left = 3

    attempts_left -= 1

    if attempts_left == 0:
        reset_at = now + 86400
    else:
        reset_at = 0

    cursor.execute("""
        UPDATE arcade_attempts
        SET attempts_left = ?, reset_at = ?
        WHERE user_id = ? AND game_id = ?
    """, (attempts_left, reset_at, uid, game_id))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "attempts_left": attempts_left,
        "reset_at": reset_at,
        "remaining_seconds": max(0, reset_at - now)
    })

@app.route('/api/rewards', methods=['GET'])
def get_rewards_history():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = int(telegram_user["id"])

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT source, points, created_at
            FROM reward_history
            WHERE user_id = ?
            ORDER BY id DESC
        """, (uid,))

        rewards = [
            {
                "source": row[0],
                "points": row[1],
                "date": row[2]
            }
            for row in cursor.fetchall()
        ]

        return jsonify({
            "success": True,
            "rewards": rewards
        })

    finally:
        conn.close()    

@app.route('/api/adsgram/start', methods=['POST'])
def start_adsgram_session():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = int(telegram_user["id"])

    conn = sqlite3.connect("zettadrop.db", timeout=10)
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (uid,)
        )

        if not cursor.fetchone():
            conn.rollback()
            return jsonify({"error": "User not found"}), 404

        # EXPIRE OLD PENDING SESSIONS
        cursor.execute("""
            UPDATE adsgram_events
            SET status = 'EXPIRED'
            WHERE user_id = ?
            AND status = 'PENDING'
            AND created_at < datetime('now', '-10 minutes')
        """, (uid,))

        # PREVENT MULTIPLE ACTIVE SESSIONS
        cursor.execute("""
            SELECT id
            FROM adsgram_events
            WHERE user_id = ?
            AND status = 'PENDING'
            LIMIT 1
        """, (uid,))

        if cursor.fetchone():
            conn.rollback()
            return jsonify({
                "error": "An AdsGram session is already active. Please finish it or wait a few minutes."
            }), 409

        # CHECK 12-HOUR LIMIT
        cursor.execute("""
            SELECT COUNT(*)
            FROM adsgram_events
            WHERE user_id = ?
            AND status = 'REWARDED'
            AND rewarded_at >= datetime('now', '-12 hours')
        """, (uid,))

        if cursor.fetchone()[0] >= 5:
            conn.rollback()
            return jsonify({"error": "AdsGram limit reached"}), 429

        # CHECK 15-SECOND COOLDOWN
        cursor.execute("""
            SELECT rewarded_at
            FROM adsgram_events
            WHERE user_id = ?
            AND status = 'REWARDED'
            ORDER BY rewarded_at DESC
            LIMIT 1
        """, (uid,))

        last_event = cursor.fetchone()

        if last_event:
            cursor.execute("""
                SELECT (
                    strftime('%s', 'now') -
                    strftime('%s', ?)
                )
            """, (last_event[0],))

            elapsed = cursor.fetchone()[0]

            if elapsed is None:
                conn.rollback()
                return jsonify({
                    "error": "Could not verify AdsGram cooldown"
                }), 500

            if elapsed < 15:
                conn.rollback()
                return jsonify({
                    "error": "Please wait before watching another ad",
                    "remaining_seconds": 15 - elapsed
                }), 429

        # CREATE NEW SESSION
        event_key = secrets.token_urlsafe(24)

        cursor.execute("""
            INSERT INTO adsgram_events
            (user_id, block_id, event_key, status, created_at)
            VALUES (?, '60195', ?, 'PENDING', datetime('now'))
        """, (uid, event_key))

        conn.commit()

        return jsonify({
            "success": True,
            "session_id": event_key
        })

    except Exception as e:
        conn.rollback()
        print(f"AdsGram session start error: {e}")
        return jsonify({
            "error": "Could not start AdsGram session"
        }), 500

    finally:
        conn.close()


@app.route('/api/adsgram/cancel', methods=['POST'])
def cancel_adsgram_session():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({
            "error": "Invalid Telegram authentication"
        }), 401

    uid = int(telegram_user["id"])
    data = request.get_json(silent=True) or {}
    session_id = str(data.get("session_id", "")).strip()

    if not session_id:
        return jsonify({
            "error": "Missing session_id"
        }), 400

    conn = sqlite3.connect("zettadrop.db", timeout=10)
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            UPDATE adsgram_events
            SET status = 'CANCELLED'
            WHERE event_key = ?
            AND user_id = ?
            AND status = 'PENDING'
        """, (session_id, uid))

        if cursor.rowcount == 1:
            conn.commit()
            return jsonify({
                "success": True,
                "cancelled": True
            })

        conn.rollback()

        return jsonify({
            "success": False,
            "cancelled": False,
            "error": "Session not found or already processed"
        }), 409

    except Exception as e:
        conn.rollback()
        print(f"AdsGram cancellation error: {e}")
        return jsonify({
            "error": "Could not cancel AdsGram session"
        }), 500

    finally:
        conn.close()


@app.route('/api/adsgram/complete', methods=['POST'])
def complete_adsgram_session():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = int(telegram_user["id"])
    data = request.get_json(silent=True) or {}
    session_id = str(data.get("session_id", "")).strip()

    if not session_id:
        return jsonify({"error": "Missing session_id"}), 400

    rewards = [100, 75, 50, 40, 30]

    conn = sqlite3.connect("zettadrop.db", timeout=10)
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        # FIND SESSION BELONGING TO THIS USER
        cursor.execute("""
            SELECT id, status, created_at, points
            FROM adsgram_events
            WHERE event_key = ?
            AND user_id = ?
        """, (session_id, uid))

        event = cursor.fetchone()

        if not event:
            conn.rollback()
            return jsonify({
                "error": "Invalid AdsGram session"
            }), 404

        event_id, status, created_at, existing_points = event        

        # ALREADY REWARDED: PREVENT DUPLICATE REWARD
        if status == "REWARDED":
            conn.rollback()
            return jsonify({
                "success": True,
                "already_rewarded": True,
                "points_added": existing_points,
                "cooldown_seconds": 15
            })

        # ONLY PENDING SESSIONS CAN BE COMPLETED
        if status != "PENDING":
            conn.rollback()
            return jsonify({
                "error": "This AdsGram session is no longer valid"
            }), 409

        # EXPIRE SESSIONS OLDER THAN 10 MINUTES
        cursor.execute("""
            SELECT
                created_at < datetime('now', '-10 minutes')
            FROM adsgram_events
            WHERE id = ?
        """, (event_id,))

        is_expired = cursor.fetchone()[0]

        if is_expired:
            cursor.execute("""
                UPDATE adsgram_events
                SET status = 'EXPIRED'
                WHERE id = ?
                AND status = 'PENDING'
            """, (event_id,))

            conn.commit()

            return jsonify({
                "error": "AdsGram session expired. Please start again."
            }), 410

        # CHECK 12-HOUR REWARD LIMIT
        cursor.execute("""
            SELECT COUNT(*)
            FROM adsgram_events
            WHERE user_id = ?
            AND status = 'REWARDED'
            AND rewarded_at >= datetime('now', '-12 hours')
        """, (uid,))

        completed_count = cursor.fetchone()[0]

        if completed_count >= 5:
            conn.rollback()
            return jsonify({
                "error": "AdsGram limit reached"
            }), 429

        points = rewards[completed_count]

        # UPDATE SESSION FIRST
        cursor.execute("""
            UPDATE adsgram_events
            SET status = 'REWARDED',
                points = ?,
                rewarded_at = datetime('now')
            WHERE id = ?
            AND status = 'PENDING'
        """, (points, event_id))

        if cursor.rowcount != 1:
            conn.rollback()
            return jsonify({
                "error": "Session already processed"
            }), 409

        # ADD USER POINTS
        cursor.execute("""
            UPDATE users
            SET points = points + ?
            WHERE user_id = ?
        """, (points, uid))

        if cursor.rowcount != 1:
            conn.rollback()
            return jsonify({
                "error": "User not found"
            }), 404

        # SAVE REWARD HISTORY
        cursor.execute("""
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, 'AdsGram', ?, ?, datetime('now'))
        """, (uid, points, f"adsgram:{session_id}"))

        conn.commit()

        return jsonify({
            "success": True,
            "points_added": points,
            "completed_ads": completed_count + 1,
            "cooldown_seconds": 15
        })

    except Exception as e:
        conn.rollback()
        print(f"AdsGram completion error: {e}")
        return jsonify({
            "error": "AdsGram reward processing failed"
        }), 500

    finally:
        conn.close()


@app.route('/api/adloop/callback', methods=['GET'])
def adloop_callback():

    params = request.args

    user_id = params.get("user_id", "")
    impression_id = params.get("impression_id", "")
    source = params.get("source", "")
    slot = params.get("slot", "")
    ts = params.get("ts", "")
    signature = params.get("sig", "")

    if not all([
        user_id,
        impression_id,
        source,
        slot,
        ts,
        signature
    ]):
        return jsonify({"error": "Missing parameters"}), 400

    if ADLOOP_ID == "YOUR_ADLOOP_ID":
        return jsonify({"error": "Adloop ID not configured"}), 503

    if ADLOOP_SECRET == "YOUR_ADLOOP_SECRET":
        return jsonify({"error": "Adloop secret not configured"}), 503

    if slot != ADLOOP_ID:
        return jsonify({"error": "Invalid Adloop slot"}), 403

    if source not in ("adloop", "fallback", "test"):
        return jsonify({"error": "Invalid source"}), 400

    try:
        uid = int(user_id)
        timestamp = int(ts)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid user or timestamp"}), 400

    expected_signature = hmac.new(
        ADLOOP_SECRET.encode("utf-8"),
        f"{user_id}.{impression_id}.{source}.{ts}".encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(
        signature,
        expected_signature
    ):
        return jsonify({"error": "Invalid signature"}), 403

    now = datetime.datetime.utcnow()

    if abs(now.timestamp() - timestamp) > 300:
        return jsonify({"error": "Expired callback"}), 403

    # Adloop test requests must never receive points.
    if source == "test":
        return jsonify({"success": True, "test": True}), 200

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        event_key = f"adloop:{impression_id}"

        cursor.execute(
            """
            SELECT id FROM reward_history
            WHERE event_key = ?
            """,
            (event_key,)
        )

        if cursor.fetchone():
            conn.commit()
            return jsonify({
                "success": True,
                "duplicate": True
            }), 200

        cursor.execute(
            "SELECT points FROM users WHERE user_id = ?",
            (uid,)
        )

        if not cursor.fetchone():
            conn.rollback()
            return jsonify({"error": "User not found"}), 404

        cursor.execute(
            """
            SELECT click_index, last_click_time
            FROM ad_logs
            WHERE user_id = ? AND platform = 'Adloop'
            """,
            (uid,)
        )

        log = cursor.fetchone()

        click_index = log[0] if log else 0

        if log:
            last_time = datetime.datetime.fromisoformat(log[1])
            elapsed = (now - last_time).total_seconds()

            if click_index >= 5:

                remaining = max(0, 43200 - int(elapsed))

                if remaining > 0:
                    conn.rollback()
                    return jsonify({
                        "error": "Adloop 12-hour cooldown",
                        "remaining_seconds": remaining
                    }), 429

                click_index = 0

            elif click_index > 0:

                remaining = max(0, 15 - int(elapsed))

                if remaining > 0:
                    conn.rollback()
                    return jsonify({
                        "error": "Adloop cooldown",
                        "remaining_seconds": remaining
                    }), 429

        rewards = [50, 40, 30, 20, 10]

        if click_index >= len(rewards):
            conn.rollback()
            return jsonify({"error": "Adloop limit reached"}), 429

        points = rewards[click_index]

        now_str = now.isoformat(timespec="microseconds")

        cursor.execute(
            """
            UPDATE users
            SET points = points + ?
            WHERE user_id = ?
            """,
            (points, uid)
        )

        cursor.execute(
            """
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, 'Adloop', ?, ?, datetime('now'))
            """,
            (uid, points, event_key)
        )

        new_index = click_index + 1

        if log:
            cursor.execute(
                """
                UPDATE ad_logs
                SET click_index = ?, last_click_time = ?
                WHERE user_id = ? AND platform = 'Adloop'
                """,
                (new_index, now_str, uid)
            )
        else:
            cursor.execute(
                """
                INSERT INTO ad_logs
                (user_id, platform, click_index, last_click_time)
                VALUES (?, 'Adloop', ?, ?)
                """,
                (uid, new_index, now_str)
            )

        conn.commit()

        return jsonify({
            "success": True,
            "points_added": points,
            "completed_ads": new_index
        }), 200

    except sqlite3.IntegrityError:
        conn.rollback()
        return jsonify({
            "success": True,
            "duplicate": True
        }), 200

    except Exception as e:
        conn.rollback()
        print("Adloop callback error:", e)

        return jsonify({
            "error": "Adloop reward processing failed"
        }), 500

    finally:
        conn.close()


@app.route('/api/reward', methods=['POST'])
def add_reward():
    data = request.get_json(silent=True) or {}

    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = str(telegram_user["id"])
    platform = data.get("platform")

    if platform == "AdsGram":
        return jsonify({
            "error": "AdsGram rewards must be processed through the dedicated AdsGram system"
        }), 403

    if platform == "RichAds":
        return jsonify({
            "error": "RichAds rewards must be processed through the dedicated RichAds system"
        }), 403

    if platform == "CleanAds":
        return jsonify({
            "error": "CleanAds rewards must be processed through the verified callback"
        }), 403

    if platform == "TADS":
        return jsonify({
            "error": "TADS rewards must be processed through the verified callback"
        }), 403

    if platform == "Adloop":
        return jsonify({
            "error": "Adloop rewards must be processed through the verified callback"
        }), 403

    rewards_map = {
        "AdsGram": [100, 75, 50, 40, 30],
        "RichAds": [40, 30, 20, 10, 5],
        "GigaPub": [60, 45, 35, 25, 15],
        "TADS": [60, 45, 35, 25, 15],
        "Adloop": [50, 40, 30, 20, 10],
    }

    if platform == "SpinWheel":
        return jsonify({
            "error": "SpinWheel requires separate reward verification"
        }), 400

    if platform not in rewards_map:
        return jsonify({"error": "Invalid platform"}), 400

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute(
            "SELECT points FROM users WHERE user_id = ?",
            (uid,)
        )
        user = cursor.fetchone()

        if not user:
            return jsonify({"error": "User not found"}), 404

        now = datetime.datetime.utcnow()
        now_str = now.isoformat(timespec="microseconds")

        cursor.execute(
            """
            SELECT click_index, last_click_time
            FROM ad_logs
            WHERE user_id = ? AND platform = ?
            """,
            (uid, platform)
        )

        log_res = cursor.fetchone()

        click_index = log_res[0] if log_res else 0

        # GigaPub cooldown verification
        if platform == "GigaPub" and log_res:

            last_time = datetime.datetime.fromisoformat(
                log_res[1]
            )

            elapsed = (now - last_time).total_seconds()

            if click_index >= 5:

                remaining = max(
                    0,
                    43200 - int(elapsed)
                )

                if remaining > 0:
                    return jsonify({
                        "error": "GigaPub 12-hour cooldown is active",
                        "cooldown": True,
                        "remaining_seconds": remaining
                    }), 429

                click_index = 0

            elif click_index > 0:

                remaining = max(
                    0,
                    15 - int(elapsed)
                )

                if remaining > 0:
                    return jsonify({
                        "error": "Please wait before watching the next ad",
                        "cooldown": True,
                        "remaining_seconds": remaining
                    }), 429

        platform_rewards = rewards_map[platform]

        if click_index >= len(platform_rewards):
            return jsonify({"error": "Limit reached"}), 400

        points_to_add = platform_rewards[click_index]

        cursor.execute(
            "UPDATE users SET points = points + ? WHERE user_id = ?",
            (points_to_add, uid)
        )

        if platform == "GigaPub":
            event_key = (
                f"ad:{uid}:{platform}:{now_str}:{click_index + 1}"
            )
        else:
            event_key = (
                f"ad:{uid}:{platform}:{click_index + 1}"
            )

        cursor.execute(
            """
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            """,
            (uid, platform, points_to_add, event_key)
        )

        new_index = click_index + 1

        if log_res:
            cursor.execute(
                """
                UPDATE ad_logs
                SET click_index = ?, last_click_time = ?
                WHERE user_id = ? AND platform = ?
                """,
                (new_index, now_str, uid, platform)
            )
        else:
            cursor.execute(
                """
                INSERT INTO ad_logs
                (user_id, platform, click_index, last_click_time)
                VALUES (?, ?, ?, ?)
                """,
                (uid, platform, new_index, now_str)
            )

        conn.commit()

        return jsonify({
            "success": True,
            "points_added": points_to_add
        })

    except Exception as e:
        conn.rollback()
        print("Reward processing error:", e)

        return jsonify({
            "error": "Reward processing failed"
        }), 500

    finally:
        conn.close()


@app.route('/api/richads/start', methods=['POST'])
def richads_start():

    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = str(telegram_user["id"])

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (uid,)
        )

        if not cursor.fetchone():
            return jsonify({"error": "User not found"}), 404

        now = datetime.datetime.utcnow()
        now_str = now.isoformat(timespec="microseconds")

        cutoff = (
            now - datetime.timedelta(hours=12)
        ).isoformat(timespec="microseconds")

        pending_expiry = (
            now - datetime.timedelta(minutes=10)
        ).isoformat(timespec="microseconds")

        # Expire old pending sessions
        cursor.execute(
            """
            UPDATE richads_events
            SET status = 'EXPIRED'
            WHERE user_id = ?
              AND status = 'PENDING'
              AND created_at < ?
            """,
            (uid, pending_expiry)
        )

        # Check rewarded ads in the last 12 hours
        cursor.execute(
            """
            SELECT COUNT(*), MIN(rewarded_at), MAX(rewarded_at)
            FROM richads_events
            WHERE user_id = ?
              AND status = 'REWARDED'
              AND rewarded_at >= ?
            """,
            (uid, cutoff)
        )

        count, oldest_reward, latest_reward = cursor.fetchone()

        if count >= 5:

            oldest_time = datetime.datetime.fromisoformat(
                oldest_reward
            )

            remaining = max(
                1,
                43200 - int((now - oldest_time).total_seconds())
            )

            conn.commit()

            return jsonify({
                "error": "RichAds 12-hour limit reached",
                "cooldown": True,
                "remaining_seconds": remaining
            }), 429

        # Check the 15-second interval
        if latest_reward:

            latest_time = datetime.datetime.fromisoformat(
                latest_reward
            )

            elapsed = (now - latest_time).total_seconds()

            if elapsed < 15:

                remaining = max(
                    1,
                    15 - int(elapsed)
                )

                conn.commit()

                return jsonify({
                    "error": "Please wait before watching another ad",
                    "cooldown": True,
                    "remaining_seconds": remaining
                }), 429

        # Reuse an existing pending session
        cursor.execute(
            """
            SELECT event_key
            FROM richads_events
            WHERE user_id = ?
              AND status = 'PENDING'
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (uid,)
        )

        pending = cursor.fetchone()

        if pending:
            conn.commit()

            return jsonify({
                "success": True,
                "session_id": pending[0]
            })

        # Create a new independent RichAds session
        session_id = uuid.uuid4().hex

        cursor.execute(
            """
            INSERT INTO richads_events
            (user_id, ad_unit_id, event_key, status, points, created_at)
            VALUES (?, ?, ?, 'PENDING', 0, ?)
            """,
            (uid, "interstitial-video", session_id, now_str)
        )

        conn.commit()

        return jsonify({
            "success": True,
            "session_id": session_id
        })

    except Exception as e:
        conn.rollback()
        print("RichAds start error:", e)

        return jsonify({
            "error": "Could not start RichAds session"
        }), 500

    finally:
        conn.close()


@app.route('/api/richads/complete', methods=['POST'])
def richads_complete():

    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")

    if not session_id:
        return jsonify({"error": "Missing session ID"}), 400

    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = str(telegram_user["id"])

    rewards = [40, 30, 20, 10, 5]

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute(
            """
            SELECT event_key, status, points, created_at
            FROM richads_events
            WHERE event_key = ? AND user_id = ?
            """,
            (session_id, uid)
        )

        event = cursor.fetchone()

        if not event:
            return jsonify({"error": "RichAds session not found"}), 404

        event_key, status, previous_points, created_at = event

        # Idempotency: never reward the same session twice
        if status == "REWARDED":
            conn.commit()

            return jsonify({
                "success": True,
                "already_rewarded": True,
                "points_added": previous_points
            })

        if status != "PENDING":
            return jsonify({"error": "Invalid session status"}), 409

        now = datetime.datetime.utcnow()
        now_str = now.isoformat(timespec="microseconds")

        session_time = datetime.datetime.fromisoformat(created_at)

        if (now - session_time).total_seconds() > 600:

            cursor.execute(
                """
                UPDATE richads_events
                SET status = 'EXPIRED'
                WHERE event_key = ? AND user_id = ?
                """,
                (session_id, uid)
            )

            conn.commit()

            return jsonify({"error": "RichAds session expired"}), 410

        cutoff = (
            now - datetime.timedelta(hours=12)
        ).isoformat(timespec="microseconds")

        # Recheck the 12-hour limit inside the transaction
        cursor.execute(
            """
            SELECT COUNT(*), MIN(rewarded_at), MAX(rewarded_at)
            FROM richads_events
            WHERE user_id = ?
              AND status = 'REWARDED'
              AND rewarded_at >= ?
            """,
            (uid, cutoff)
        )

        count, oldest_reward, latest_reward = cursor.fetchone()

        if count >= 5:

            oldest_time = datetime.datetime.fromisoformat(
                oldest_reward
            )

            remaining = max(
                1,
                43200 - int((now - oldest_time).total_seconds())
            )

            return jsonify({
                "error": "RichAds 12-hour limit reached",
                "cooldown": True,
                "remaining_seconds": remaining
            }), 429

        # Recheck the 15-second interval
        if latest_reward:

            latest_time = datetime.datetime.fromisoformat(
                latest_reward
            )

            elapsed = (now - latest_time).total_seconds()

            if elapsed < 15:

                remaining = max(
                    1,
                    15 - int(elapsed)
                )

                return jsonify({
                    "error": "Please wait before the next ad",
                    "cooldown": True,
                    "remaining_seconds": remaining
                }), 429

        points_to_add = rewards[count]

        cursor.execute(
            """
            SELECT points
            FROM users
            WHERE user_id = ?
            """,
            (uid,)
        )

        if not cursor.fetchone():
            return jsonify({"error": "User not found"}), 404

        cursor.execute(
            """
            UPDATE users
            SET points = points + ?
            WHERE user_id = ?
            """,
            (points_to_add, uid)
        )

        cursor.execute(
            """
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            """,
            (
                uid,
                "RichAds",
                points_to_add,
                f"richads:{session_id}"
            )
        )

        cursor.execute(
            """
            UPDATE richads_events
            SET status = 'REWARDED',
                points = ?,
                rewarded_at = ?
            WHERE event_key = ?
              AND user_id = ?
              AND status = 'PENDING'
            """,
            (
                points_to_add,
                now_str,
                session_id,
                uid
            )
        )

        conn.commit()

        return jsonify({
            "success": True,
            "points_added": points_to_add,
            "ads_completed": count + 1
        })

    except Exception as e:
        conn.rollback()
        print("RichAds completion error:", e)

        return jsonify({
            "error": "RichAds reward processing failed"
        }), 500

    finally:
        conn.close()


@app.route('/api/richads/cancel', methods=['POST'])
def richads_cancel():

    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")

    if not session_id:
        return jsonify({"error": "Missing session ID"}), 400

    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = str(telegram_user["id"])

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            UPDATE richads_events
            SET status = 'CANCELLED'
            WHERE event_key = ?
              AND user_id = ?
              AND status = 'PENDING'
            """,
            (session_id, uid)
        )

        conn.commit()

        return jsonify({"success": True})

    except Exception as e:
        conn.rollback()
        print("RichAds cancellation error:", e)

        return jsonify({
            "error": "Could not cancel RichAds session"
        }), 500

    finally:
        conn.close()


@app.route('/api/cleanads/callback', methods=['GET'])
def cleanads_reward_callback():

    imp_id = request.args.get("imp_id", "")
    placement_id = request.args.get("placement_id", "")
    user_id = request.args.get("user_id", "")
    user_verified = request.args.get("user_verified", "")
    ts = request.args.get("ts", "")
    received_sig = request.args.get("sig", "")

    if not all([
        imp_id,
        placement_id,
        user_id,
        ts,
        received_sig
    ]):
        return "Missing parameters", 400

    if user_verified != "1":
        return "Unverified Telegram user", 403

    if placement_id != CLEANADS_PLACEMENT_ID:
        return "Invalid placement", 403

    if not user_id.isdigit():
        return "Invalid user ID", 400

    if CLEANADS_CALLBACK_SECRET == "YOUR_CLEANADS_SECRET":
        return "Callback secret is not configured", 503

    try:
        timestamp = int(ts)
    except ValueError:
        return "Invalid timestamp", 400

    if abs(time.time() - timestamp) > 3600:
        return "Expired callback", 403

    message = f"{imp_id}:{user_id}:{ts}"

    expected_sig = hmac.new(
        CLEANADS_CALLBACK_SECRET.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(
        expected_sig,
        received_sig.lower()
    ):
        return "Invalid signature", 403

    conn = sqlite3.connect("zettadrop.db")
    cursor = conn.cursor()

    try:

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cleanads_processed_impressions (
                imp_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT user_id
            FROM cleanads_processed_impressions
            WHERE imp_id = ?
        """, (imp_id,))

        existing_impression = cursor.fetchone()

        if existing_impression:

            conn.rollback()

            if existing_impression[0] == user_id:
                return "ok", 200

            return "Impression user mismatch", 403

        cursor.execute(
            "SELECT points FROM users WHERE user_id = ?",
            (user_id,)
        )

        if not cursor.fetchone():
            conn.rollback()
            return "User not found", 404

        now = datetime.datetime.utcnow()

        now_str = now.isoformat(
            timespec="microseconds"
        )

        cursor.execute("""
            SELECT click_index, last_click_time
            FROM ad_logs
            WHERE user_id = ? AND platform = 'CleanAds'
        """, (user_id,))

        log_res = cursor.fetchone()

        click_index = log_res[0] if log_res else 0

        if log_res:

            last_time = datetime.datetime.fromisoformat(
                log_res[1]
            )

            elapsed = (
                now - last_time
            ).total_seconds()

            if click_index >= 5:

                remaining = max(
                    0,
                    43200 - int(elapsed)
                )

                if remaining > 0:
                    conn.rollback()
                    return "12-hour cooldown active", 429

                click_index = 0

            elif click_index > 0:

                remaining = max(
                    0,
                    15 - int(elapsed)
                )

                if remaining > 0:
                    conn.rollback()
                    return "15-second cooldown active", 429

        rewards = [60, 45, 35, 25, 15]

        if click_index >= len(rewards):
            conn.rollback()
            return "Reward limit reached", 429

        points_to_add = rewards[click_index]

        cursor.execute("""
            INSERT INTO cleanads_processed_impressions
            (imp_id, user_id, created_at)
            VALUES (?, ?, ?)
        """, (imp_id, user_id, now_str))

        cursor.execute("""
            UPDATE users
            SET points = points + ?
            WHERE user_id = ?
        """, (points_to_add, user_id))

        event_key = f"cleanads:{user_id}:{imp_id}"

        cursor.execute("""
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
        """, (
            user_id,
            "CleanAds",
            points_to_add,
            event_key
        ))

        new_index = click_index + 1

        if log_res:

            cursor.execute("""
                UPDATE ad_logs
                SET click_index = ?, last_click_time = ?
                WHERE user_id = ? AND platform = 'CleanAds'
            """, (
                new_index,
                now_str,
                user_id
            ))

        else:

            cursor.execute("""
                INSERT INTO ad_logs
                (user_id, platform, click_index, last_click_time)
                VALUES (?, 'CleanAds', ?, ?)
            """, (
                user_id,
                new_index,
                now_str
            ))

        conn.commit()

        return "ok", 200

    except Exception as e:

        conn.rollback()

        print("CleanAds callback error:", e)

        return "Callback processing failed", 500

    finally:

        conn.close()        


@app.route('/api/tads/callback', methods=['POST'])
def tads_reward_callback():

    # TADS webhook secret must be configured

    if TADS_SECRET == "YOUR_TADS_SECRET":
        return "TADS secret is not configured", 503

    # Read the exact raw body before parsing JSON

    raw_body = request.get_data(cache=True)

    signature_header = request.headers.get(
        "X-TADS-Signature",
        ""
    )

    if not signature_header or not raw_body:
        return "Missing signature or body", 400

    # Parse signature header: t=...,v1=...

    signature_parts = {}

    for part in signature_header.split(","):

        key, separator, value = part.strip().partition("=")

        if separator:
            signature_parts[key] = value

    timestamp_str = signature_parts.get("t", "")
    received_signature = signature_parts.get("v1", "")

    if not timestamp_str or not received_signature:
        return "Invalid signature header", 401

    try:
        timestamp = int(timestamp_str)
    except ValueError:
        return "Invalid timestamp", 401

    # Reject requests older than five minutes

    if abs(time.time() - timestamp) >= 300:
        return "Expired callback", 401

    # Verify HMAC-SHA256 using the raw request body

    signed_message = (
        timestamp_str.encode("utf-8")
        + b"."
        + raw_body
    )

    expected_signature = hmac.new(
        TADS_SECRET.encode("utf-8"),
        signed_message,
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(
        expected_signature,
        received_signature.lower()
    ):
        return "Invalid signature", 401

    # Parse JSON only after signature verification

    try:
        data = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return "Invalid JSON", 400

    user_id = str(data.get("telegram_id", ""))
    widget_id = str(data.get("widget_id", ""))

    if not user_id.isdigit():
        return "Invalid Telegram user ID", 400

    if widget_id != str(TADS_WIDGET_ID):
        return "Invalid widget ID", 403

    conn = sqlite3.connect(
        "zettadrop.db",
        timeout=10
    )

    cursor = conn.cursor()

    try:

        cursor.execute("BEGIN IMMEDIATE")

        # Verify that the Telegram user exists

        cursor.execute("""
            SELECT points
            FROM users
            WHERE user_id = ?
        """, (user_id,))

        if not cursor.fetchone():
            conn.rollback()
            return "User not found", 404

        now = datetime.datetime.utcnow()

        now_str = now.isoformat(
            timespec="microseconds"
        )

        # Read current TADS reward progress

        cursor.execute("""
            SELECT click_index, last_click_time
            FROM ad_logs
            WHERE user_id = ?
            AND platform = 'TADS'
        """, (user_id,))

        log_res = cursor.fetchone()

        click_index = log_res[0] if log_res else 0

        if log_res:

            last_time = datetime.datetime.fromisoformat(
                log_res[1]
            )

            elapsed = (
                now - last_time
            ).total_seconds()

            # Five rewards completed: 12-hour cooldown

            if click_index >= 5:

                if elapsed < 43200:
                    conn.rollback()

                    # Return 200 so TADS does not retry
                    # a callback during the cooldown.

                    return "ok", 200

                click_index = 0

            # At least 15 seconds between rewards

            elif click_index > 0 and elapsed < 15:

                conn.rollback()

                # Treat this delivery as handled.
                # Do not return 429 because TADS retries it.

                return "ok", 200

        rewards = [60, 45, 35, 25, 15]

        if click_index >= len(rewards):
            conn.rollback()
            return "ok", 200

        points_to_add = rewards[click_index]

        # Add points only after successful verification

        cursor.execute("""
            UPDATE users
            SET points = points + ?
            WHERE user_id = ?
        """, (
            points_to_add,
            user_id
        ))

        # Record reward history

        event_key = f"tads:{user_id}:{now_str}"

        cursor.execute("""
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
        """, (
            user_id,
            "TADS",
            points_to_add,
            event_key
        ))

        # Update reward progress

        new_index = click_index + 1

        if log_res:

            cursor.execute("""
                UPDATE ad_logs
                SET click_index = ?,
                    last_click_time = ?
                WHERE user_id = ?
                AND platform = 'TADS'
            """, (
                new_index,
                now_str,
                user_id
            ))

        else:

            cursor.execute("""
                INSERT INTO ad_logs
                (user_id, platform, click_index, last_click_time)
                VALUES (?, 'TADS', ?, ?)
            """, (
                user_id,
                new_index,
                now_str
            ))

        conn.commit()

        return "ok", 200

    except Exception as e:

        conn.rollback()

        print("TADS callback error:", e)

        return "Callback processing failed", 500

    finally:

        conn.close()


@app.route('/api/spin', methods=['POST'])
def spin_wheel():
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({"error": "Invalid Telegram authentication"}), 401

    uid = str(telegram_user["id"])
    now = int(time.time())

    rewards = [5, 10, 15, 50, 100]

    pool = (
        [0] * 15 +
        [1] * 11 +
        [2] * 4 +
        [3] * 2 +
        [4]
    )

    conn = sqlite3.connect("zettadrop.db", timeout=10)
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (uid,)
        )

        if not cursor.fetchone():
            conn.rollback()
            return jsonify({"error": "User not found"}), 404

        cursor.execute(
            """
            SELECT spun_at FROM spin_logs
            WHERE user_id = ?
            ORDER BY spun_at DESC
            LIMIT 1
            """,
            (uid,)
        )

        last_spin = cursor.fetchone()

        if last_spin:
            remaining = 43200 - (now - last_spin[0])

            if remaining > 0:
                conn.rollback()
                return jsonify({
                    "success": False,
                    "error": "Spin cooldown active",
                    "remaining_seconds": remaining
                }), 429

        lucky_index = secrets.choice(pool)
        final_gift = rewards[lucky_index]
        cursor.execute(
            """
            INSERT INTO spin_logs
            (user_id, reward, spun_at, doubled)
            VALUES (?, ?, ?, 0)
            """,
            (uid, final_gift, now)
        )

        spin_id = cursor.lastrowid

        cursor.execute(
            "UPDATE users SET points = points + ? WHERE user_id = ?",
            (final_gift, uid)
        )

        cursor.execute(
            """
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, 'Spin', ?, ?, datetime('now'))
            """,
            (uid, final_gift, f"spin:{spin_id}")
        )

        conn.commit()

        return jsonify({
            "success": True,
            "reward": final_gift,
            "index": lucky_index,
            "next_spin_in": 43200
        })

    except Exception as e:
        conn.rollback()
        print(f"Spin error: {e}")
        return jsonify({"error": "Spin failed"}), 500

    finally:
        conn.close()

@app.route('/api/withdraw', methods=['POST'])
def request_withdraw():
    data = request.get_json(silent=True) or {}

    # Authenticate user through Telegram
    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({
            "success": False,
            "error": "Invalid Telegram authentication"
        }), 401

    uid = int(telegram_user["id"])
    username = telegram_user.get("username") or "No username"

    address = str(data.get("address", "")).strip()
    network = str(data.get("network", "")).strip().upper()
    raw_points = data.get("points")

    # Validate withdrawal details
    if not address or len(address) > 200:
        return jsonify({
            "success": False,
            "error": "Invalid wallet address"
        }), 400

    if network not in ("TON", "TRC20", "BEP20"):
        return jsonify({
            "success": False,
            "error": "Invalid network"
        }), 400

    if isinstance(raw_points, bool) or not str(raw_points).isdigit():
        return jsonify({
            "success": False,
            "error": "Invalid points amount"
        }), 400

    requested_points = int(raw_points)

    if requested_points < 10000:
        return jsonify({
            "success": False,
            "error": "Minimum withdrawal is 10000 points"
        }), 400

    # Admin must be configured privately on Render
    try:
        admin_id = int(os.environ.get("ADMIN_ID", ""))
    except (ValueError, TypeError):
        return jsonify({
            "success": False,
            "error": "Withdrawal service is not configured"
        }), 503

    conn = None

    try:
        conn = sqlite3.connect("zettadrop.db")
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute(
            "SELECT points FROM users WHERE user_id = ?",
            (uid,)
        )
        result = cursor.fetchone()

        if not result or result[0] < requested_points:
            conn.rollback()
            return jsonify({
                "success": False,
                "error": "Insufficient points"
            }), 400

        today_str = datetime.date.today().isoformat()

        # Deduct only the requested amount
        cursor.execute(
            "UPDATE users SET points = points - ? WHERE user_id = ? AND points >= ?",
            (requested_points, uid, requested_points)
        )

        if cursor.rowcount != 1:
            conn.rollback()
            return jsonify({
                "success": False,
                "error": "Insufficient points"
            }), 400

        cursor.execute("""
            INSERT INTO withdrawals
            (user_id, address, network, points, status, date_text)
            VALUES (?, ?, ?, ?, 'PENDING', ?)
        """, (
            uid,
            address,
            network,
            requested_points,
            today_str
        ))

        request_id = cursor.lastrowid

        # Notify admin before committing the request
        admin_message = (
            "NEW WITHDRAWAL REQUEST\n\n"
            f"Request ID: #{request_id}\n"
            f"User ID: {uid}\n"
            f"Username: @{username}\n"
            f"Points: {requested_points:,}\n"
            f"Network: {network}\n"
            f"Wallet Address: {address}\n"
            "Status: PENDING"
        )

        bot.send_message(
            chat_id=admin_id,
            text=admin_message
        )

        conn.commit()

        return jsonify({
            "success": True,
            "request_id": request_id,
            "status": "PENDING"
        })

    except Exception as e:
        if conn:
            conn.rollback()

        print(f"Withdrawal request error: {e}")

        return jsonify({
            "success": False,
            "error": "Could not submit withdrawal request"
        }), 503

    finally:
        if conn:
            conn.close()
  
@app.route('/api/verify_channel', methods=['POST'])
def verify_telegram_channel():
    data = request.get_json(silent=True) or {}

    init_data = request.headers.get("X-Telegram-Init-Data")
    telegram_user = validate_telegram_data(init_data)

    if not telegram_user:
        return jsonify({
            "success": False,
            "error": "Invalid Telegram authentication"
        }), 401

    uid = str(telegram_user["id"])
    chan_type = data.get("type")

    if chan_type not in ("news", "proofs"):
        return jsonify({
            "success": False,
            "error": "Invalid channel type"
        }), 400

    target_channel = (
        CHANNEL_NEWS_ID if chan_type == "news"
        else CHANNEL_PROOFS_ID
    )

    try:
        member = bot.get_chat_member(target_channel, int(uid))

        if member.status not in ("member", "administrator", "creator"):
            return jsonify({
                "success": False,
                "error": "Not a member"
            }), 403

        conn = sqlite3.connect("zettadrop.db", timeout=10)
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        field = "joined_news" if chan_type == "news" else "joined_proofs"

        cursor.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (uid,)
        )

        if not cursor.fetchone():
            conn.rollback()
            return jsonify({
                "success": False,
                "error": "User not found"
            }), 404

        cursor.execute(
            f"UPDATE users SET points = points + 100, {field} = 1 "
            f"WHERE user_id = ? AND {field} = 0",
            (uid,)
        )

        if cursor.rowcount == 1:
            cursor.execute(
                """
                INSERT INTO reward_history
                (user_id, source, points, event_key, created_at)
                VALUES (?, ?, 100, ?, datetime('now'))
                """,
                (uid, f"{chan_type.title()} Channel", f"channel:{uid}:{chan_type}")
            )

        conn.commit()

        return jsonify({"success": True})

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()

        print(f"Channel verification error: {e}")
        return jsonify({
            "success": False,
            "error": "Could not verify membership"
        }), 503

    finally:
        if 'conn' in locals():
            conn.close()

@bot.message_handler(commands=['approve'])
def approve_withdrawal(message):
    admin_id = os.environ.get("ADMIN_ID")

    if not admin_id or str(message.from_user.id) != admin_id:
        return

    parts = message.text.split()

    if len(parts) != 2 or not parts[1].isdigit():
        bot.reply_to(message, "Usage: /approve REQUEST_ID")
        return

    request_id = int(parts[1])
    conn = sqlite3.connect("zettadrop.db")

    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT user_id, points, status
            FROM withdrawals WHERE id = ?
        """, (request_id,))

        row = cursor.fetchone()

        if not row:
            conn.rollback()
            bot.reply_to(message, "Withdrawal request not found.")
            return

        uid, points, status = row

        if status.upper() != "PENDING":
            conn.rollback()
            bot.reply_to(message, f"Request #{request_id} was already processed.")
            return

        cursor.execute("""
            UPDATE withdrawals
            SET status = 'SUCCESS', processed_at = ?
            WHERE id = ? AND UPPER(status) = 'PENDING'
        """, (datetime.datetime.utcnow().isoformat(), request_id))

        if cursor.rowcount != 1:
            conn.rollback()
            bot.reply_to(message, "Request could not be processed.")
            return

        conn.commit()

        bot.reply_to(
            message,
            f"Request #{request_id} approved successfully."
        )

        try:
            bot.send_message(
                uid,
                f"Your withdrawal request #{request_id} has been approved successfully. Your payment has been sent. 🎉"
            )
        except Exception as e:
            print(f"User approval notification error: {e}")

    except Exception as e:
        conn.rollback()
        print(f"Withdrawal approval error: {e}")
        bot.reply_to(message, "Could not approve this request.")

    finally:
        conn.close()


@bot.message_handler(commands=['reject'])
def reject_withdrawal(message):
    admin_id = os.environ.get("ADMIN_ID")

    if not admin_id or str(message.from_user.id) != admin_id:
        return

    parts = message.text.split(maxsplit=2)

    if len(parts) < 3 or not parts[1].isdigit() or not parts[2].strip():
        bot.reply_to(
            message,
            "Usage: /reject REQUEST_ID REASON"
        )
        return

    request_id = int(parts[1])
    reason = parts[2].strip()[:500]

    conn = sqlite3.connect("zettadrop.db")

    try:
        cursor = conn.cursor()
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT user_id, points, status
            FROM withdrawals WHERE id = ?
        """, (request_id,))

        row = cursor.fetchone()

        if not row:
            conn.rollback()
            bot.reply_to(message, "Withdrawal request not found.")
            return

        uid, points, status = row

        if status.upper() != "PENDING":
            conn.rollback()
            bot.reply_to(message, f"Request #{request_id} was already processed.")
            return

        cursor.execute("""
            UPDATE withdrawals
            SET status = 'REJECTED',
                rejection_reason = ?,
                processed_at = ?
            WHERE id = ? AND UPPER(status) = 'PENDING'
        """, (
            reason,
            datetime.datetime.utcnow().isoformat(),
            request_id
        ))

        if cursor.rowcount != 1:
            conn.rollback()
            bot.reply_to(message, "Request could not be processed.")
            return

        cursor.execute("""
            UPDATE users
            SET points = points + ?
            WHERE user_id = ?
        """, (points, uid))

        conn.commit()

        bot.reply_to(
            message,
            f"Request #{request_id} rejected. {points:,} points returned."
        )

        try:
            bot.send_message(
                uid,
                f"Your withdrawal request #{request_id} has been rejected.\nReason: {reason}\n{points:,} points have been returned to your balance."
            )
        except Exception as e:
            print(f"User rejection notification error: {e}")

    except Exception as e:
        conn.rollback()
        print(f"Withdrawal rejection error: {e}")
        bot.reply_to(message, "Could not reject this request.")

    finally:
        conn.close()

def run_flask():
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT", 8000)))

if __name__ == '__main__':
    threading.Thread(target=run_flask).start()
    print("⚡ ZettaDrop Ultra-Secure Core Live...")
    bot.infinity_polling()

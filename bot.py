import secrets
import hashlib
import hmac
import json
import time
import telebot
import sqlite3
import datetime
import os
import threading
from urllib.parse import urlencode, parse_qsl
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from flask import Flask, request, jsonify, send_from_directory
# 🔑 التوكن السري الخاص بالبوت
TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)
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
@bot.message_handler(commands=['start'])
def welcome(message):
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
        "AdsGram": 11,
        "RichAdsGram": 11,
        "Monetag": 3,
        "TonAds": 11,
        "AdMaven": 24,
        "HivePost": 24,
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
    now = int(time.time())

    conn = sqlite3.connect("zettadrop.db", timeout=10)
    cursor = conn.cursor()

    try:
        cursor.execute("BEGIN IMMEDIATE")

        cursor.execute(
            "SELECT user_id FROM users WHERE user_id = ?",
            (uid,)
        )

        if not cursor.fetchone():
            return jsonify({"error": "User not found"}), 404

        cursor.execute("""
            SELECT COUNT(*)
            FROM adsgram_events
            WHERE user_id = ?
            AND status = 'REWARDED'
            AND rewarded_at >= datetime('now', '-12 hours')
        """, (uid,))

        if cursor.fetchone()[0] >= 5:
            return jsonify({"error": "AdsGram limit reached"}), 429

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
                SELECT (strftime('%s', 'now') - strftime('%s', ?))
            """, (last_event[0],))
            elapsed = cursor.fetchone()[0]

            if elapsed < 15:
                return jsonify({
                    "error": "Please wait before watching another ad",
                    "remaining_seconds": 15 - elapsed
                }), 429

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

    except Exception:
        conn.rollback()
        return jsonify({"error": "Could not start AdsGram session"}), 500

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

        cursor.execute("""
            SELECT id, status
            FROM adsgram_events
            WHERE event_key = ? AND user_id = ?
        """, (session_id, uid))

        event = cursor.fetchone()

        if not event:
            conn.rollback()
            return jsonify({"error": "Invalid AdsGram session"}), 404

        event_id, status = event

        if status == "REWARDED":
            conn.rollback()
            return jsonify({
                "success": True,
                "already_rewarded": True,
                "points_added": 0
            })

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
            return jsonify({"error": "AdsGram limit reached"}), 429

        points = rewards[completed_count]

        cursor.execute("""
            UPDATE users
            SET points = points + ?
            WHERE user_id = ?
        """, (points, uid))

        if cursor.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "User not found"}), 404

        cursor.execute("""
            UPDATE adsgram_events
            SET status = 'REWARDED',
                points = ?,
                rewarded_at = datetime('now')
            WHERE id = ? AND status = 'PENDING'
        """, (points, event_id))

        if cursor.rowcount != 1:
            conn.rollback()
            return jsonify({"error": "Session already processed"}), 409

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
        return jsonify({"error": "AdsGram reward processing failed"}), 500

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
    if platform == "RichAdsGram":
        return jsonify({
            "error": "RichAds rewards must be processed through the dedicated RichAds system"
        }), 403

    rewards_map = {
        "AdsGram": [100, 75, 50, 40, 30],
        "Monetag": [40, 20, 10, 5],
        "TonAds": [80, 50, 30, 20, 15],
        "AdMaven": [50],
        "HivePost": [50],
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
        cursor.execute(
            "SELECT points FROM users WHERE user_id = ?",
            (uid,)
        )
        user = cursor.fetchone()

        if not user:
            return jsonify({"error": "User not found"}), 404

        cursor.execute(
            "SELECT click_index, last_click_time FROM ad_logs WHERE user_id = ? AND platform = ?",
            (uid, platform)
        )
        log_res = cursor.fetchone()

        click_index = log_res[0] if log_res else 0
        platform_rewards = rewards_map[platform]

        if click_index >= len(platform_rewards):
            return jsonify({"error": "Limit reached"}), 400

        points_to_add = platform_rewards[click_index]
        now_str = datetime.datetime.utcnow().isoformat()

        cursor.execute(
            "UPDATE users SET points = points + ? WHERE user_id = ?",
            (points_to_add, uid)
        )

        cursor.execute(
            """
            INSERT INTO reward_history
            (user_id, source, points, event_key, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
            """,
            (uid, platform, points_to_add, f"ad:{uid}:{platform}:{click_index + 1}")
        )

        if log_res:
            cursor.execute(
                "UPDATE ad_logs SET click_index = ?, last_click_time = ? WHERE user_id = ? AND platform = ?",
                (click_index + 1, now_str, uid, platform)
            )
        else:
            cursor.execute(
                "INSERT INTO ad_logs (user_id, platform, click_index, last_click_time) VALUES (?, ?, ?, ?)",
                (uid, platform, 1, now_str)
            )

        conn.commit()

        return jsonify({
            "success": True,
            "points_added": points_to_add
        })

    except Exception:
        conn.rollback()
        return jsonify({"error": "Reward processing failed"}), 500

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

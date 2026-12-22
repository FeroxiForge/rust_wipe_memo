#!/usr/bin/env python3
#
# Rust Wipe Memo - Discord Webhook embed announcer
#
# Github: https://github.com/FeroxiForge/rust_wipe_memo
#
# Exaga [Author] for Feroxi Forge Project: https://rust.penthux.net
#
# 2026-12-05 - Exaga : Quick-n-dirty R&D script
# 2026-12-09 - Exaga : Production release version
# 2026-12-22 - Exaga : Updates single embed instead of posting multiple
#
RUST_WIPE_MEMO_VERSION = "v2.23"
#
# Script to publish a reminder and countdown to Rust server wipe date/time.
#
# Outputs a Discord embed to a channel that's been set up with a Webhook:
# WEBHOOK_URL=DISCORD_WEBHOOK_URL_HERE <- in the dot-env file
#
# Configuration is loaded from the .env file beside this script.
# The scheduler runs continuously. Start it once and leave it running.
#
# ~$ /usr/bin/python3 ~/bin/rust_wipe_memo.py
#
# Start rust_wipe_memo.py in a screen.
#
# ~$ /usr/bin/screen -dmUS rwmemo /usr/bin/python3 ~/bin/rust_wipe_memo.py
# ~$ /usr/bin/screen -x rwmemo
#
######
#
# MIT License
#
# Copyright (c) 2026 Penthux.NET (rust.penthux.net)
# 
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# 
# The above copyright notice and this permission notice shall be included in 
# all copies or substantial portions of the Software.
# 
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
######

# Library imports
import json
import os
import sys
import time as time_module
import urllib.error
import urllib.request
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from dotenv import load_dotenv

# Dot-env / json script directory PATH settings
ENV_FILE = Path(r"~/.config/rust_wipe_memo/.rust_wipe_memo.env").expanduser()
STATE_FILE = Path(r"~/.config/rust_wipe_memo/rust_wipe_memo_state.json").expanduser()

#####################################
# Rust Wipe Memo Immutable Settings #
#####################################
RUST_WIPE_MEMO_NAME = "Rust Wipe Memo"
RUST_WIPE_MEMO_AUTHOR = "Feroxi Forge"
RUST_WIPE_MEMO_COPYRIGHT = f"© 2026 {RUST_WIPE_MEMO_AUTHOR}"
LIVE_WINDOW_MINUTES = 5
POLL_INTERVAL_SECONDS = 1
RETRY_INTERVAL_SECONDS = 10
#####################################

# Load dot-env environment file
load_dotenv(ENV_FILE)

# Read dot-env environment settings
def config_value(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()

# Halt process on fail and raise ERROR msg
def fail(message: str) -> None:
    raise RuntimeError(message)

# Validate and convert 24HR time strings
def parse_hhmm(value: str, setting_name: str) -> time:
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError as exc:
        raise RuntimeError(f"{setting_name} must use 24-hour HH:MM format; received {value!r}.") from exc

# Load and validate configuration settings from dot-env
def get_config() -> dict:

    webhook_url = config_value("WEBHOOK_URL")
    if not webhook_url:
        fail("WEBHOOK_URL is missing from .env.")

    tz_name = config_value("DEFAULT_TIMEZONE", "Europe/London")
    try:
        local_tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise RuntimeError(f"Invalid IANA timezone {tz_name!r}.") from exc

    frequency = config_value("WIPE_FREQUENCY", "monthly").lower()
    if frequency not in {"weekly", "biweekly", "monthly"}:
        fail("WIPE_FREQUENCY must be weekly, biweekly or monthly.")

    try:
        wipe_day = int(config_value("SERVER_WIPE_DAY", "4"))
    except ValueError as exc:
        raise RuntimeError("SERVER_WIPE_DAY must be an integer from 0 (Sunday) to 6 (Saturday).") from exc
    if not 0 <= wipe_day <= 6:
        fail("SERVER_WIPE_DAY must be from 0 (Sunday) to 6 (Saturday).")

    announcement_day_text = config_value("ANNOUNCEMENT_DAY", "all").lower()
    if announcement_day_text == "all":
        announcement_days = [0, 1, 2, 3, 4, 5, 6]
    else:
        announcement_days = []
        for item in announcement_day_text.split():
            try:
                day_num = int(item)
            except ValueError as exc:
                raise RuntimeError("ANNOUNCEMENT_DAY must be 'all' or integers from 0 (Sunday) to 6 (Saturday).") from exc
            if not 0 <= day_num <= 6:
                fail("ANNOUNCEMENT_DAY values must be from 0 (Sunday) to 6 (Saturday).")
            if day_num not in announcement_days:
                announcement_days.append(day_num)
        if not announcement_days:
            fail("ANNOUNCEMENT_DAY must be 'all' or contain at least one day from 0 (Sunday) to 6 (Saturday).")

    wipe_time = parse_hhmm(config_value("SERVER_WIPE_TIME", "19:00"), "SERVER_WIPE_TIME")
    reminder_text = config_value("EMBED_REMINDER", "07:00 12:00 19:00")
    reminder_times = [parse_hhmm(item, "EMBED_REMINDER") for item in reminder_text.split()]
    if not reminder_times:
        fail("EMBED_REMINDER must contain at least one time (e.g. '07:00 12:00 19:00').")
    if len(set(reminder_times)) != len(reminder_times):
        fail("EMBED_REMINDER contains duplicate times.")

    anchor_text = config_value("BIWEEKLY_ANCHOR_DATE")
    anchor_date = None
    if frequency == "biweekly":
        try:
            anchor_date = date.fromisoformat(anchor_text)
        except ValueError as exc:
            raise RuntimeError("For biweekly wipes, set BIWEEKLY_ANCHOR_DATE to a known wipe date (YYYY-MM-DD).") from exc
        python_weekday = (wipe_day + 6) % 7
        if anchor_date.weekday() != python_weekday:
            fail("BIWEEKLY_ANCHOR_DATE must fall on the weekday selected by SERVER_WIPE_DAY.")

    return {
        "webhook_url": webhook_url,
        "embed_id": config_value("DISCORD_EMBED_ID", "Rust Server"),
        "timezone": local_tz,
        "frequency": frequency,
        "wipe_day": wipe_day,
        "announcement_days": announcement_days,
        "wipe_time": wipe_time,
        "reminder_times": reminder_times,
        "anchor_date": anchor_date,
        "thumbnail_url": config_value("THUMBNAIL_IMG_URL"),
        "image_url": config_value("EMBED_IMG_URL"),
        "footer_img_url": config_value("FOOTER_IMG_URL"),
    }

# Calculate date and time of next scheduled official Rust server wipe
def get_next_wipe(now_local: datetime, config: dict) -> datetime:
    # Configuration uses Sunday=0 ... Saturday=6; Python uses Monday=0 ... Sunday=6.
    target_weekday = (config["wipe_day"] + 6) % 7
    wipe_time = config["wipe_time"]
    frequency = config["frequency"]
    live_grace = timedelta(minutes=LIVE_WINDOW_MINUTES)

    if frequency == "weekly":
        days_ahead = (target_weekday - now_local.weekday()) % 7
        wipe_date = now_local.date() + timedelta(days=days_ahead)
        candidate = datetime.combine(wipe_date, wipe_time, tzinfo=now_local.tzinfo)
        if candidate + live_grace < now_local:
            candidate += timedelta(days=7)
        return candidate

    if frequency == "biweekly":
        anchor_date = config["anchor_date"]
        anchor = datetime.combine(anchor_date, wipe_time, tzinfo=now_local.tzinfo)
        if anchor + live_grace >= now_local:
            return anchor
        elapsed_days = (now_local.date() - anchor_date).days
        intervals = max(0, elapsed_days // 14)
        candidate = anchor + timedelta(days=14 * intervals)
        while candidate + live_grace < now_local:
            candidate += timedelta(days=14)
        return candidate

    # Monthly means the first occurrence of SERVER_WIPE_DAY in each month
    year, month = now_local.year, now_local.month
    while True:
        first_day = date(year, month, 1)
        offset = (target_weekday - first_day.weekday()) % 7
        wipe_date = first_day + timedelta(days=offset)
        candidate = datetime.combine(wipe_date, wipe_time, tzinfo=now_local.tzinfo)
        if candidate + live_grace >= now_local:
            return candidate
        if month == 12:
            year, month = year + 1, 1
        else:
            month += 1

# Load history of previously sent notices from state file
def load_sent_state() -> dict:
    try:
        with STATE_FILE.open("r", encoding="utf-8") as handle:
            state = json.load(handle)
            return state if isinstance(state, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Warning: unable to read send-state file ({exc}); starting with empty history.", file=sys.stderr)
        return {}

# Save updated announcement history to state file
def save_sent_state(state: dict) -> None:
    temporary = STATE_FILE.with_suffix(STATE_FILE.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2)
    os.replace(temporary, STATE_FILE)

# Format wipe timestamps/countdown and update Discord embed
def send_wipe_update(config: dict, target_wipe_local: datetime, is_wipe_live: bool, sent_state: dict) -> None:
    local_tz = config["timezone"]
    now_local = datetime.now(local_tz)
    target_wipe_utc = target_wipe_local.astimezone(timezone.utc)
    unix_timestamp = int(target_wipe_utc.timestamp())

    utc_formatted = target_wipe_utc.strftime("%a, %d %b %Y %H:%M:%S UTC")
    tz_abbr = target_wipe_local.tzname() or str(local_tz)
    local_formatted = target_wipe_local.strftime(f"%a, %d %b %Y %H:%M:%S {tz_abbr}")

    remaining = max(0, int((target_wipe_utc - datetime.now(timezone.utc)).total_seconds()))
    days, remainder = divmod(remaining, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes = remainder // 60
    countdown = "WIPE IS LIVE NOW!" if is_wipe_live else f"T- {days}d {hours}h {minutes}m"

    next_wipe_box = f"```\n{local_formatted}\n```"
    footer_timestamp = now_local.strftime(f"%Y-%m-%d %H:%M:%S {tz_abbr}")

    embed = {
        "title": f"🐦‍🔥 {config['embed_id']}",
        "description": f"{RUST_WIPE_MEMO_NAME} {RUST_WIPE_MEMO_VERSION} {RUST_WIPE_MEMO_COPYRIGHT}",
        "color": 13451563,
        "fields": [
            {"name": "📆 Next Official Wipe:", "value": next_wipe_box, "inline": False},
            {"name": "⏱️ Countdown To Wipe:", "value": f"```\n{countdown}\n```", "inline": False},
            {"name": "🕗 Local Wipe Timestamp:", "value": f"<t:{unix_timestamp}:F>\n(<t:{unix_timestamp}:R>)", "inline": False},
        ],
        "footer": {
            "text": f"{config['embed_id']} • Updated {footer_timestamp}",
        },
    }

    if config["thumbnail_url"]:
        embed["thumbnail"] = {"url": config["thumbnail_url"]}
    if config["image_url"]:
        embed["image"] = {"url": config["image_url"]}
    if config["footer_img_url"]:
        embed["footer"]["icon_url"] = config["footer_img_url"]

    payload = json.dumps({"embeds": [embed]}).encode("utf-8")
    headers = {"Content-Type": "application/json", "User-Agent": f"RustWipeMemo/{RUST_WIPE_MEMO_VERSION}"}
    webhook_url = config["webhook_url"]

    # Edit existing message if we already have its ID stored in JSON
    msg_id = sent_state.get("discord_msg_id")
    if msg_id:
        request = urllib.request.Request(f"{webhook_url}/messages/{msg_id}", data=payload, headers=headers, method="PATCH")
        try:
            with urllib.request.urlopen(request, timeout=15):
                return
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise

    # Otherwise post a brand-new message and store its ID into the JSON dict
    request = urllib.request.Request(f"{webhook_url}?wait=true", data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=15) as response:
        new_id = json.loads(response.read().decode("utf-8")).get("id")
        if new_id:
            sent_state["discord_msg_id"] = str(new_id)

# Check if a live wipe or scheduled reminder update is due and unsent
def due_update(now_local: datetime, config: dict, sent_state: dict):
    target = get_next_wipe(now_local, config)
    is_live = abs(now_local - target) <= timedelta(minutes=LIVE_WINDOW_MINUTES)
    current_minute = now_local.replace(second=0, microsecond=0)
    current_day = (now_local.weekday() + 1) % 7
    is_reminder = (
        current_day in config["announcement_days"]
        and current_minute.time() in config["reminder_times"]
    )
    if not is_live and not is_reminder:
        return None

    if is_live:
        key = f"live:{target.isoformat()}"
    else:
        key = f"reminder:{current_minute.strftime('%Y-%m-%d:%H:%M')}"
    if sent_state.get(key):
        return None
    return key, target, is_live

# Load settings, print startup summary, and run process loop
def main() -> None:
    config = get_config()
    sent_state = load_sent_state()
    reminder_label = ", ".join(value.strftime("%H:%M") for value in config["reminder_times"])
    days_label = "all" if len(config["announcement_days"]) == 7 else " ".join(str(d) for d in config["announcement_days"])

    print(f"{RUST_WIPE_MEMO_NAME} {RUST_WIPE_MEMO_VERSION} running.")
    print(f"Server: {config['embed_id']}")
    print(f"Timezone: {config['timezone']}")
    print(f"Wipe: {config['frequency']} / day {config['wipe_day']} / {config['wipe_time'].strftime('%H:%M')}")
    print(f"Discord announcement days: {days_label}")
    print(f"Discord update times: {reminder_label}")
    print("Scheduler active. Press Ctrl+C to abort.\n", flush=True)

    pending = None
    while True:
        now_local = datetime.now(config["timezone"])

        # Keep a failed post pending and retry it, even if the scheduled time passes
        if pending is None:
            pending = due_update(now_local, config, sent_state)

        if pending is not None:
            key, target, is_live = pending
            try:
                send_wipe_update(config, target, is_live, sent_state)
                sent_state[key] = True
                if len(sent_state) > 101:
                    msg_id = sent_state.pop("discord_msg_id")
                    sent_state = dict(list(sent_state.items())[-100:])
                    sent_state["discord_msg_id"] = msg_id
                save_sent_state(sent_state)
                label = "wipe-live announcement" if is_live else f"scheduled update ({key.split(':', 1)[1]})"
                print(f"Updated {label} on Discord.", flush=True)
                pending = None
            except Exception as exc:
                print(f"Discord update failed: {exc}. Retrying in {RETRY_INTERVAL_SECONDS}s.", file=sys.stderr, flush=True)
                time_module.sleep(RETRY_INTERVAL_SECONDS)
                continue

        time_module.sleep(POLL_INTERVAL_SECONDS)

# Script entry point with Ctrl+C exit and fatal error handling
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nRust Wipe Memo stopped.", flush=True)
    except Exception as error:
        print(f"Fatal error: {error}", file=sys.stderr)
        sys.exit(1)


#EOF<*>

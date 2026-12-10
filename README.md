# Rust Wipe Memo

Rust Wipe Memo is a simple, lightweight Python 3 script that publishes the official Facepunch RustDedicated server wipe schedule, by posting reminders, live wipe notices, and dynamic countdowns to a designated Discord channel via a Webhook.

It runs on a Linux server as a background process or in a detached `screen` session on a keep-alive loop. Then it triggers when the criteria is met for date/time and sends an embed to the designated Discord channel.

Created for [Feroxi Forge](https://discord.gg/y6zxN2SsjC) Discord server to post reminders and notices for the Rust wipe schedule.

## Contents

- [Features](#features)
- [Rust Wipe Memo Screenshot](#rust-wipe-memo-screenshot)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Example `.rust_wipe_memo.env`](#example-rust_wipe_memoenv)
- [Usage](#usage)
- [Running Manually](#running-manually)
- [Running in the Background](#running-in-the-background)
- [State & Log Files](#state--log-files)
- [License](#license)

## Features

- Uses `python-dotenv` alongside Python standard libraries (`zoneinfo`, `urllib`, `json`, `datetime`, `pathlib`) to load configuration settings from `~/.config/rust_wipe_memo/.rust_wipe_memo.env`.
- Supports `weekly`, `biweekly` (anchored to a known previous official Rust wipe date), and `monthly` (19:00 on first Thursday of every month) wipe schedules by default.
- Supports three fixed configurable wipe intervals (weekly, biweekly, and monthly).
- Can be configured to publish official Rust server wipe notices on a single chosen weekday (0–6) and at specific times of day. This can be multiple times per day up to once per minute.
- Allows users to configure as many 24-hour update times as needed (`EMBED_REMINDER`), plus an automatic live alert within 5 minutes of wipe time.
- Calculates wipe times using standard IANA timezones (`DEFAULT_TIMEZONE`) and renders Discord `<t:UNIX:F>` / `<t:UNIX:R>` tags so every player sees the wipe in their own local time.
- Tracks sent announcements in a local JSON state file (`rust_wipe_memo_state.json`) to prevent duplicate posts after a restart and automatically retries every 10 seconds if Discord or the network is temporarily unreachable.
- Supports embed thumbnail and footer icons, and main image, that can be set/unset individually in the dot-env file.

## Rust Wipe Memo Screenshot

![Rust Wipe Memo Screenshot](images/rust_wipe_memo.jpg)

This screenshot was taken directly from [Feroxi Forge Discord server](https://discord.gg/y6zxN2SsjC) as an example of what Rust Wipe Memo embed looks like in operation.

**NOTE:** *In the Rust Wipe Memo screenshot, the embed icons were created by Feroxi Forge using the official Rust emblem and a ball of fire. The embed main image is from [Facepunch website News - Harder Core Update](https://rust.facepunch.com/news/harder-core).*

## Requirements

- Linux OS (developed and tested on Slackware64 15.0, tested on Ubuntu 26.04.1 LTS)
- Minimum of Python 3.9 installed - required for built-in `zoneinfo` support
- A Discord Webhook URL `key-value pair` set on target announcement channel

## Installation

1. Install the `python-dotenv` dependency:
   ```bash
   python3 -m pip install --user python-dotenv
   ```

2. Install the script in your executable path (e.g. `~/bin`):
   ```bash
   mkdir -p ~/bin
   install -m 750 rust_wipe_memo.py ~/bin/rust_wipe_memo.py
   ```

3. Create the configuration directory and install the example `.env` file:
   ```bash
   mkdir -p -m 700 ~/.config/rust_wipe_memo
   install -m 600 env.example ~/.config/rust_wipe_memo/.rust_wipe_memo.env
   ```

4. Edit `.rust_wipe_memo.env` with your server settings:
   ```bash
   nano ~/.config/rust_wipe_memo/.rust_wipe_memo.env
   ```

**NOTE:**     
The `.config/rust_wipe_memo/rust_wipe_memo_state.json` file does not need creating or preparing with a schema. The `rust_wipe_memo.py` script will do both of these things, and maintain it. 

## Configuration

All settings are loaded from `~/.config/rust_wipe_memo/.rust_wipe_memo.env`.

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `WEBHOOK_URL` | Yes | — | Your private Discord channel Webhook URL. |
| `DISCORD_EMBED_ID` | No | `Rust Server` | Server name displayed in the Discord embed title. |
| `DEFAULT_TIMEZONE` | No | `Europe/London` | Valid IANA timezone (e.g. `Europe/London`, `America/Los_Angeles`, `Asia/Tokyo`, `UTC`). Check `/usr/share/zoneinfo/` on Linux. |
| `WIPE_FREQUENCY` | No | `monthly` | Wipe schedule frequency: `weekly`, `biweekly`, or `monthly`. |
| `SERVER_WIPE_DAY` | No | `4` | Day of the week: `0`=Sunday, `1`=Monday, `2`=Tuesday, `3`=Wednesday, `4`=Thursday, `5`=Friday, `6`=Saturday. For `monthly`, selects the *first* occurrence of that weekday in the month. |
| `ANNOUNCEMENT_DAY` | No | `all` | Day(s) of the week to post scheduled reminders: `all` or space-separated day numbers (`0`=Sunday through `6`=Saturday, e.g. `1 3 5`). Live wipe alerts still trigger automatically on the scheduled wipe day/time. |
| `SERVER_WIPE_TIME` | No | `19:00` | Local 24-hour wipe time (`HH:MM`). |
| `EMBED_REMINDER` | No | `07:00 12:00 19:00` | Space-separated list of 24-hour (`HH:MM`) times to post Discord updates on configured `ANNOUNCEMENT_DAY` days. |
| `BIWEEKLY_ANCHOR_DATE` | Conditional | — | **Required only when `WIPE_FREQUENCY=biweekly`.** A known scheduled wipe date (`YYYY-MM-DD`) matching `SERVER_WIPE_DAY` to establish the 14-day cycle. |
| `THUMBNAIL_IMG_URL` | No | *(blank)* | Optional image URL (`png`/`jpg`/`webp`) for the embed thumbnail. |
| `EMBED_IMG_URL` | No | *(blank)* | Optional image URL (`png`/`jpg`/`webp`) for the main embed banner image. |
| `FOOTER_IMG_URL` | No | *(blank)* | Optional icon URL (`png`/`jpg`/`webp`) for the embed footer. |

### Example `.rust_wipe_memo.env`

```dotenv
# Discord channel Webhook key-value pair (IMPORTANT - keep this PRIVATE)
WEBHOOK_URL=DISCORD_WEBHOOK_URL_HERE

# Server name shown in the Discord embed title
DISCORD_EMBED_ID=Feroxi Forge

# Local timezone, e.g. Asia/Tokyo, Europe/Paris, America/New_York, UTC
DEFAULT_TIMEZONE=Europe/London

# Wipe frequency: weekly, biweekly or monthly
WIPE_FREQUENCY=monthly

# Day of week: 0=Sunday, 1=Monday, 2=Tuesday, 3=Wednesday, 4=Thursday, 5=Friday, 6=Saturday
# For monthly wipes, this selects the FIRST occurrence of that weekday.
SERVER_WIPE_DAY=4

# Day of week to send notices to discord channel [can be multiple or all]
# 0=Sunday, 1=Monday, 2=Tuesday, 3=Wednesday, 4=Thursday, 5=Friday, 6=Saturday
# Separate multiple days with a space (i.e. 1 3 5) or specify all [days]
ANNOUNCEMENT_DAY=all

# Local 24HR wipe time
SERVER_WIPE_TIME=19:00

# Local 24HR Discord update time - separate multiple times with spaces
EMBED_REMINDER=00:00 07:00 12:00 19:00

# Required only when WIPE_FREQUENCY=biweekly
# Set this to a known past scheduled wipe date (YYYY-MM-DD) to establish a 14-day cycle
BIWEEKLY_ANCHOR_DATE=2026-12-03

# Optional embed image URL - leave blank to omit
THUMBNAIL_IMG_URL=https://your_domain.com/path/to/your/thumbnail_icon.png
EMBED_IMG_URL=https://your_domain.com/path/to/your/main_image.jpg
FOOTER_IMG_URL=https://your_domain.com/path/to/your/footer_icon.png
```

## Usage

### Running Manually

Start the scheduler directly from the terminal:

```bash
/usr/bin/python3 ~/bin/rust_wipe_memo.py
```

On startup, the script prints the active configuration summary and begins polling every second. Press `Ctrl+C` to stop cleanly.

### Running in the Background

To run Rust Wipe Memo continuously in the background (for example, using `nohup`, `tmux`, or `screen`) and start it on server boot:

1. Start it in the background with `nohup`:

   ```bash
   nohup /usr/bin/python3 ~/bin/rust_wipe_memo.py >/dev/null 2>&1 &
   ```

   Or in a detached `screen` session:

   ```bash
   /usr/bin/screen -dmUS rust_wipe /usr/bin/python3 ~/bin/rust_wipe_memo.py
   ```

2. Add `@reboot` entry to your user `crontab` (`crontab -e`) to start it automatically on boot:

   ```cron
   @reboot /usr/bin/nohup /usr/bin/python3 ~/bin/rust_wipe_memo.py >/dev/null 2>&1 &
   ```

   Or in a detached screen:

   ```cron
   @reboot /usr/bin/screen -dmUS rust_wipe /usr/bin/python3 ~/bin/rust_wipe_memo.py
   ```

## State & Log Files

The script stores the last 100 sent announcement keys (`reminder:YYYY-MM-DD:HH:MM` and `live:ISO_TIMESTAMP`) in `~/.config/rust_wipe_memo/rust_wipe_memo_state.json` so restarting it will not re-send notifications that have already fired.

## License

Rust Wipe Memo is released under the [MIT License](LICENSE).

Copyright © 2026 Penthux.NET (rust.penthux.net)

\# F3F0

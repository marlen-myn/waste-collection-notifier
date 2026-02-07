"""Waste Collection Notifier

A Telegram bot that sends reminder notifications about upcoming waste collection
days for the Panda Recycling Suttonfield 2026 schedule. The bot is designed to
run daily via cron at 8:00 PM, check a JSON schedule for next-day waste
collections, and send a formatted Telegram notification if any bins are due.

This module contains the data models, schedule loading, collection lookup,
message formatting, Telegram delivery, and configuration management functions.
"""

import json
import logging
import os
import sys
from typing import NamedTuple
from datetime import date, timedelta

import requests


class CollectionDay(NamedTuple):
    """A single waste collection event on a specific date.

    Attributes:
        date: The calendar date of the collection.
        waste_type: One of "general_waste", "recycling", or "compost".
    """
    date: date
    waste_type: str  # "general_waste", "recycling", or "compost"


WASTE_TYPES = {
    "general_waste": {"label": "General Waste", "emoji": "⚫", "bin_color": "Black"},
    "recycling":     {"label": "Recycling",     "emoji": "♻️",  "bin_color": "Green"},
    "compost":       {"label": "Compost",        "emoji": "🟤", "bin_color": "Brown"},
}

logger = logging.getLogger(__name__)


def load_schedule(schedule_path: str) -> list[CollectionDay]:
    """Parse schedule JSON file into CollectionDay objects.

    Reads a JSON file with the structure::

        {
            "year": 2026,
            "collections": {
                "<waste_type>": { "<month>": [<day>, ...], ... },
                ...
            }
        }

    and expands each waste_type → month → day combination into a
    ``CollectionDay(date, waste_type)`` named tuple.

    Args:
        schedule_path: Path to schedule.json

    Returns:
        List of CollectionDay(date, waste_type) named tuples

    Raises:
        ValueError: If JSON is invalid, the top-level structure is
            malformed, or the file cannot be read.  Individual entries
            with invalid dates or unknown waste types are logged and
            skipped.
    """
    try:
        with open(schedule_path, "r") as f:
            data = json.load(f)
    except FileNotFoundError:
        raise ValueError(f"Schedule file not found: {schedule_path}")
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in schedule file: {e}")

    if not isinstance(data, dict):
        raise ValueError("Schedule JSON must be a dict with 'year' and 'collections' keys")

    if "year" not in data or "collections" not in data:
        raise ValueError("Schedule JSON must contain 'year' and 'collections' keys")

    try:
        year = int(data["year"])
    except (TypeError, ValueError):
        raise ValueError(f"Schedule 'year' must be an integer, got: {data['year']!r}")

    collections = data["collections"]
    if not isinstance(collections, dict):
        raise ValueError("Schedule 'collections' must be a dict")

    entries: list[CollectionDay] = []

    for waste_type, months in collections.items():
        if waste_type not in WASTE_TYPES:
            logger.warning("Unknown waste type '%s' in schedule, skipping", waste_type)
            continue

        if not isinstance(months, dict):
            logger.warning(
                "Expected dict of months for waste type '%s', got %s, skipping",
                waste_type, type(months).__name__,
            )
            continue

        for month_str, days in months.items():
            try:
                month = int(month_str)
            except (TypeError, ValueError):
                logger.warning(
                    "Invalid month '%s' for waste type '%s', skipping",
                    month_str, waste_type,
                )
                continue

            if not isinstance(days, list):
                logger.warning(
                    "Expected list of days for %s month %s, got %s, skipping",
                    waste_type, month_str, type(days).__name__,
                )
                continue

            for day in days:
                try:
                    entry_date = date(year, month, int(day))
                    entries.append(CollectionDay(date=entry_date, waste_type=waste_type))
                except (TypeError, ValueError) as e:
                    logger.warning(
                        "Skipping invalid date: year=%s, month=%s, day=%s "
                        "for waste type '%s': %s",
                        year, month_str, day, waste_type, e,
                    )

    return entries


def save_schedule(schedule: list[CollectionDay], schedule_path: str) -> None:
    """Serialize CollectionDay list back to JSON file.

    Groups the entries by waste type and month, then writes a JSON file
    in the same format that ``load_schedule`` expects::

        {
            "year": <year>,
            "collections": {
                "<waste_type>": { "<month>": [<day>, ...], ... },
                ...
            }
        }

    Args:
        schedule: List of CollectionDay named tuples to serialize.
        schedule_path: Destination file path for the JSON output.
    """
    if not schedule:
        data = {"year": date.today().year, "collections": {}}
        with open(schedule_path, "w") as f:
            json.dump(data, f, indent=4)
        return

    # Determine the year from the first entry
    year = schedule[0].date.year

    # Build the nested dict: waste_type -> month_str -> set of days
    collections: dict[str, dict[str, set[int]]] = {}
    for entry in schedule:
        wt = entry.waste_type
        month_str = str(entry.date.month)
        day = entry.date.day

        if wt not in collections:
            collections[wt] = {}
        if month_str not in collections[wt]:
            collections[wt][month_str] = set()
        collections[wt][month_str].add(day)

    # Convert sets to sorted lists and sort months numerically
    sorted_collections: dict[str, dict[str, list[int]]] = {}
    for wt in collections:
        sorted_collections[wt] = {}
        for month_str in sorted(collections[wt], key=int):
            sorted_collections[wt][month_str] = sorted(collections[wt][month_str])

    data = {"year": year, "collections": sorted_collections}

    with open(schedule_path, "w") as f:
        json.dump(data, f, indent=4)


def load_config(config_path: str) -> dict:
    """Load and validate configuration from a JSON file.

    Reads a JSON configuration file and validates that all required fields
    (``bot_token``, ``chat_id``) are present.  Optional fields
    (``schedule_path``, ``log_path``) are filled with sensible defaults
    when absent.

    Args:
        config_path: Path to config.json

    Returns:
        dict with keys: bot_token, chat_id, schedule_path, log_path

    Raises:
        SystemExit: If file is missing, invalid JSON, or required fields absent
    """
    REQUIRED_FIELDS = ["bot_token", "chat_id"]

    try:
        with open(config_path, "r") as f:
            config = json.load(f)
    except FileNotFoundError:
        logger.error("Configuration file not found: %s", config_path)
        sys.exit(1)
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON in configuration file %s: %s", config_path, e)
        sys.exit(1)

    missing = [field for field in REQUIRED_FIELDS if field not in config]
    if missing:
        logger.error(
            "Missing required configuration fields: %s", ", ".join(missing)
        )
        sys.exit(1)

    # Provide defaults for optional fields
    config.setdefault("schedule_path", "schedule.json")
    config.setdefault("log_path", "notifier.log")

    return config


def get_tomorrow_collections(
    schedule: list[CollectionDay],
    today: date | None = None,
) -> list[CollectionDay]:
    """Find all collections scheduled for tomorrow.

    Filters the full schedule to return only entries whose date matches
    the next calendar day relative to *today*.

    Args:
        schedule: Full list of CollectionDay entries.
        today: Override for current date (for testing).
            Defaults to ``date.today()``.

    Returns:
        List of CollectionDay entries for tomorrow (may be empty).
    """
    if today is None:
        today = date.today()

    tomorrow = today + timedelta(days=1)
    return [entry for entry in schedule if entry.date == tomorrow]

def format_notification(collections: list[CollectionDay]) -> str:
    """Format collection entries into a Telegram Markdown message.

    Builds a human-readable Markdown-formatted message listing each
    waste type due for collection, including the emoji indicator, bin
    color, and the collection date.

    Args:
        collections: Non-empty list of tomorrow's CollectionDay entries.

    Returns:
        Markdown-formatted string with emoji, bin color, and date for
        each collection entry.
    """
    lines: list[str] = []
    lines.append("*🗑️ Bin Collection Reminder*")
    lines.append("")

    for entry in collections:
        meta = WASTE_TYPES.get(entry.waste_type, {
            "label": entry.waste_type,
            "emoji": "❓",
            "bin_color": "Unknown",
        })
        formatted_date = entry.date.strftime("%A, %-d %B %Y")
        lines.append(
            f"{meta['emoji']} *{meta['label']}* — {meta['bin_color']} bin"
        )
        lines.append(f"    📅 {formatted_date}")
        lines.append("")

    lines.append("Don't forget to put your bins out! 🏠")

    return "\n".join(lines)


TELEGRAM_TIMEOUT_SECONDS = 30


def send_telegram_message(bot_token: str, chat_id: str, message: str) -> bool:
    """Send a message via Telegram Bot API.

    Posts a Markdown-formatted message to the specified chat using the
    Telegram Bot ``sendMessage`` endpoint.

    Args:
        bot_token: Telegram bot token.
        chat_id: Target chat/channel ID.
        message: Markdown-formatted message text.

    Returns:
        True if sent successfully, False otherwise.
    """
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "Markdown",
    }

    try:
        response = requests.post(url, json=payload, timeout=TELEGRAM_TIMEOUT_SECONDS)
        response.raise_for_status()
        logger.info("Telegram message sent successfully")
        return True
    except requests.exceptions.Timeout:
        logger.error(
            "Telegram API request timed out after %d seconds",
            TELEGRAM_TIMEOUT_SECONDS,
        )
        return False
    except requests.exceptions.HTTPError:
        logger.error(
            "Telegram API HTTP error: status_code=%d, response_body=%s",
            response.status_code,
            response.text,
        )
        return False
    except requests.exceptions.ConnectionError:
        logger.error("Telegram API connection error: unable to reach the server")
        return False
    except requests.exceptions.RequestException as e:
        logger.error("Telegram API request failed: %s", e)
        return False


def setup_logging(log_path: str) -> None:
    """Configure logging with dual handlers (file and console).

    Sets up the root logger with INFO level and two handlers:
    - A FileHandler that writes to the specified log_path
    - A StreamHandler that writes to stdout (console)

    Both handlers use the format: '%(asctime)s - %(levelname)s - %(message)s'

    Args:
        log_path: Path to the log file.
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_path),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main() -> None:
    """Orchestrate the full notification pipeline.

    Loads configuration and schedule, checks for tomorrow's collections,
    formats a notification message, and sends it via Telegram. Logs
    progress and outcomes at each step.
    """
    # Resolve paths relative to the script's directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, "config.json")

    # Step 1: Load configuration
    config = load_config(config_path)

    # Step 1b: Set up logging (resolve log_path relative to script dir)
    log_path = os.path.join(script_dir, config["log_path"])
    setup_logging(log_path)

    logger.info("Configuration loaded from %s", config_path)

    # Step 2: Load schedule (resolve schedule_path relative to script dir)
    schedule_path = os.path.join(script_dir, config["schedule_path"])
    logger.info("Loading schedule from %s", schedule_path)
    schedule = load_schedule(schedule_path)

    # Step 3: Look up tomorrow's collections
    today = date.today()
    tomorrow = today + timedelta(days=1)
    collections = get_tomorrow_collections(schedule, today)

    # Step 4: Log current date, tomorrow's date, and number of collections (Req 5.2)
    logger.info(
        "Date: %s | Tomorrow: %s | Collections found: %d",
        today.isoformat(),
        tomorrow.isoformat(),
        len(collections),
    )

    # Step 5: If no collections, log and exit (Req 2.2)
    if not collections:
        logger.info("No collections scheduled for tomorrow")
        return

    # Step 6: Format notification and send via Telegram
    message = format_notification(collections)
    waste_types = ", ".join(entry.waste_type for entry in collections)
    logger.info("Sending notification for: %s", waste_types)

    success = send_telegram_message(config["bot_token"], config["chat_id"], message)

    # Step 7: Log success or failure (Req 5.3, 5.4)
    if success:
        logger.info(
            "Notification sent successfully for: %s", waste_types
        )
    else:
        logger.error(
            "Failed to send notification for: %s", waste_types
        )


if __name__ == "__main__":
    main()

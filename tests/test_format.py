"""Unit tests for format_notification function.

Tests cover:
- Single waste type message contains emoji, bin color, and date (Req 7.1, 7.2)
- Multiple waste types all appear in the message (Req 3.1)
- Message uses Markdown formatting with bold text (Req 7.3)
- Date is formatted readably (e.g., "Saturday, 3 January 2026") (Req 7.2)
"""

from datetime import date

import pytest

from trash_notifier.notifier import CollectionDay, WASTE_TYPES, format_notification


class TestFormatNotificationSingleType:
    """Single waste type produces a message with emoji, bin color, and date."""

    def test_general_waste_contains_emoji(self):
        """General waste entry includes the ⚫ emoji."""
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        assert "⚫" in result

    def test_general_waste_contains_bin_color(self):
        """General waste entry includes 'Black' bin color."""
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        assert "Black" in result

    def test_general_waste_contains_date(self):
        """General waste entry includes the formatted collection date."""
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        assert "Saturday" in result
        assert "3 January 2026" in result

    def test_recycling_contains_emoji_and_color(self):
        """Recycling entry includes ♻️ emoji and 'Green' bin color."""
        collections = [
            CollectionDay(date=date(2026, 1, 2), waste_type="recycling"),
        ]
        result = format_notification(collections)
        assert "♻️" in result
        assert "Green" in result

    def test_compost_contains_emoji_and_color(self):
        """Compost entry includes 🟤 emoji and 'Brown' bin color."""
        collections = [
            CollectionDay(date=date(2026, 1, 4), waste_type="compost"),
        ]
        result = format_notification(collections)
        assert "🟤" in result
        assert "Brown" in result


class TestFormatNotificationMultipleTypes:
    """Multiple waste types all appear in a single message."""

    def test_all_three_types_present(self):
        """When all three waste types are due, each appears in the message."""
        tomorrow = date(2026, 5, 6)
        collections = [
            CollectionDay(date=tomorrow, waste_type="general_waste"),
            CollectionDay(date=tomorrow, waste_type="recycling"),
            CollectionDay(date=tomorrow, waste_type="compost"),
        ]
        result = format_notification(collections)

        assert "⚫" in result
        assert "General Waste" in result
        assert "Black" in result

        assert "♻️" in result
        assert "Recycling" in result
        assert "Green" in result

        assert "🟤" in result
        assert "Compost" in result
        assert "Brown" in result

    def test_two_types_both_present(self):
        """When two waste types are due, both appear in the message."""
        tomorrow = date(2026, 3, 11)
        collections = [
            CollectionDay(date=tomorrow, waste_type="recycling"),
            CollectionDay(date=tomorrow, waste_type="compost"),
        ]
        result = format_notification(collections)

        assert "♻️" in result
        assert "Recycling" in result
        assert "🟤" in result
        assert "Compost" in result


class TestFormatNotificationMarkdown:
    """Message uses Markdown formatting for Telegram."""

    def test_header_is_bold(self):
        """The message header uses Markdown bold (*text*)."""
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        # Markdown bold uses *text*
        assert "*" in result

    def test_waste_type_labels_are_bold(self):
        """Each waste type label is wrapped in Markdown bold markers."""
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        assert "*General Waste*" in result

    def test_header_contains_reminder_text(self):
        """The message starts with a bold reminder header."""
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        assert "*🗑️ Bin Collection Reminder*" in result


class TestFormatNotificationDateFormatting:
    """Date is formatted readably with day name, day number, month, year."""

    def test_date_includes_day_name(self):
        """The formatted date includes the day of the week."""
        # 3 January 2026 is a Saturday
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        assert "Saturday" in result

    def test_date_includes_full_month_name(self):
        """The formatted date uses the full month name, not abbreviated."""
        collections = [
            CollectionDay(date=date(2026, 6, 15), waste_type="recycling"),
        ]
        result = format_notification(collections)
        assert "June" in result

    def test_date_includes_year(self):
        """The formatted date includes the four-digit year."""
        collections = [
            CollectionDay(date=date(2026, 6, 15), waste_type="recycling"),
        ]
        result = format_notification(collections)
        assert "2026" in result

    def test_date_format_example(self):
        """A specific date is formatted as expected: 'Saturday, 3 January 2026'."""
        collections = [
            CollectionDay(date=date(2026, 1, 3), waste_type="general_waste"),
        ]
        result = format_notification(collections)
        assert "Saturday, 3 January 2026" in result

    def test_different_date_format(self):
        """Another date is formatted correctly: 'Monday, 15 June 2026'."""
        collections = [
            CollectionDay(date=date(2026, 6, 15), waste_type="recycling"),
        ]
        result = format_notification(collections)
        assert "Monday, 15 June 2026" in result

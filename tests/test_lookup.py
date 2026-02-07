"""Unit tests for get_tomorrow_collections function.

Tests cover:
- Returns entries for tomorrow only (Req 2.1)
- Returns empty list when no collections tomorrow (Req 2.2)
- Returns multiple waste types when scheduled on same day (Req 2.3)
- Does not return entries for today or day-after-tomorrow
- Defaults to date.today() when today param is None
"""

from datetime import date, timedelta
from unittest.mock import patch

import pytest

from trash_notifier.notifier import CollectionDay, get_tomorrow_collections


class TestGetTomorrowCollectionsBasic:
    """Core lookup behaviour: returns only tomorrow's entries."""

    def test_returns_entries_for_tomorrow_only(self):
        """Entries matching tomorrow are returned; others are excluded."""
        today = date(2026, 3, 10)
        tomorrow = date(2026, 3, 11)
        schedule = [
            CollectionDay(date=date(2026, 3, 9), waste_type="recycling"),
            CollectionDay(date=today, waste_type="general_waste"),
            CollectionDay(date=tomorrow, waste_type="compost"),
            CollectionDay(date=date(2026, 3, 12), waste_type="recycling"),
        ]

        result = get_tomorrow_collections(schedule, today=today)

        assert len(result) == 1
        assert result[0] == CollectionDay(date=tomorrow, waste_type="compost")

    def test_does_not_return_today_entries(self):
        """Entries for today must not appear in the result."""
        today = date(2026, 6, 15)
        schedule = [
            CollectionDay(date=today, waste_type="recycling"),
            CollectionDay(date=today, waste_type="general_waste"),
        ]

        result = get_tomorrow_collections(schedule, today=today)

        assert result == []

    def test_does_not_return_day_after_tomorrow(self):
        """Entries for the day after tomorrow must not appear."""
        today = date(2026, 6, 15)
        day_after = date(2026, 6, 17)
        schedule = [
            CollectionDay(date=day_after, waste_type="compost"),
        ]

        result = get_tomorrow_collections(schedule, today=today)

        assert result == []


class TestGetTomorrowCollectionsEmpty:
    """No collections scheduled for tomorrow."""

    def test_returns_empty_list_when_no_collections_tomorrow(self):
        """An empty list is returned when nothing is scheduled for tomorrow."""
        today = date(2026, 4, 20)
        schedule = [
            CollectionDay(date=date(2026, 4, 18), waste_type="recycling"),
            CollectionDay(date=date(2026, 4, 22), waste_type="general_waste"),
        ]

        result = get_tomorrow_collections(schedule, today=today)

        assert result == []

    def test_returns_empty_list_for_empty_schedule(self):
        """An empty schedule always yields an empty result."""
        result = get_tomorrow_collections([], today=date(2026, 1, 1))

        assert result == []


class TestGetTomorrowCollectionsMultiple:
    """Multiple waste types scheduled on the same day."""

    def test_returns_multiple_waste_types_on_same_day(self):
        """All waste types scheduled for tomorrow are included."""
        today = date(2026, 5, 5)
        tomorrow = date(2026, 5, 6)
        schedule = [
            CollectionDay(date=tomorrow, waste_type="recycling"),
            CollectionDay(date=tomorrow, waste_type="general_waste"),
            CollectionDay(date=tomorrow, waste_type="compost"),
        ]

        result = get_tomorrow_collections(schedule, today=today)

        assert len(result) == 3
        types = {e.waste_type for e in result}
        assert types == {"recycling", "general_waste", "compost"}


class TestGetTomorrowCollectionsDefault:
    """Default today parameter uses date.today()."""

    def test_defaults_to_date_today_when_none(self):
        """When today is not supplied, the function uses date.today()."""
        fake_today = date(2026, 7, 14)
        tomorrow = date(2026, 7, 15)
        schedule = [
            CollectionDay(date=tomorrow, waste_type="recycling"),
        ]

        with patch(
            "trash_notifier.notifier.date",
            wraps=date,
        ) as mock_date:
            mock_date.today.return_value = fake_today
            result = get_tomorrow_collections(schedule)

        assert len(result) == 1
        assert result[0].date == tomorrow


class TestGetTomorrowCollectionsEdgeCases:
    """Edge cases around month/year boundaries."""

    def test_month_boundary(self):
        """Tomorrow crosses into the next month."""
        today = date(2026, 1, 31)
        tomorrow = date(2026, 2, 1)
        schedule = [
            CollectionDay(date=tomorrow, waste_type="general_waste"),
        ]

        result = get_tomorrow_collections(schedule, today=today)

        assert len(result) == 1
        assert result[0].date == tomorrow

    def test_year_boundary(self):
        """Tomorrow crosses into the next year."""
        today = date(2025, 12, 31)
        tomorrow = date(2026, 1, 1)
        schedule = [
            CollectionDay(date=tomorrow, waste_type="compost"),
        ]

        result = get_tomorrow_collections(schedule, today=today)

        assert len(result) == 1
        assert result[0].date == tomorrow

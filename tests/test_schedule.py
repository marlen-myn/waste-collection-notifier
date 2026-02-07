"""Unit tests for load_schedule and save_schedule functions.

Tests cover:
- Loading the actual 2026 Suttonfield schedule (Req 1.1)
- Round-trip serialization (Req 8.1, 8.3, 8.4)
- Error handling for invalid/missing files (Req 8.2)
- Malformed entry skipping with continued processing (Req 8.1)
"""

import json
import os
import tempfile
from datetime import date

import pytest

from trash_notifier.notifier import (
    CollectionDay,
    WASTE_TYPES,
    load_schedule,
    save_schedule,
)

# Path to the actual schedule file
SCHEDULE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "schedule.json"
)


class TestLoadScheduleActual:
    """Tests against the real 2026 Suttonfield schedule."""

    def test_loads_all_entries(self):
        schedule = load_schedule(SCHEDULE_PATH)
        assert len(schedule) == 155

    def test_all_entries_are_collection_days(self):
        schedule = load_schedule(SCHEDULE_PATH)
        for entry in schedule:
            assert isinstance(entry, CollectionDay)

    def test_all_dates_in_2026(self):
        schedule = load_schedule(SCHEDULE_PATH)
        for entry in schedule:
            assert entry.date.year == 2026

    def test_all_waste_types_valid(self):
        schedule = load_schedule(SCHEDULE_PATH)
        for entry in schedule:
            assert entry.waste_type in WASTE_TYPES

    def test_contains_all_three_waste_types(self):
        schedule = load_schedule(SCHEDULE_PATH)
        types = {e.waste_type for e in schedule}
        assert types == {"recycling", "general_waste", "compost"}

    def test_recycling_count(self):
        schedule = load_schedule(SCHEDULE_PATH)
        recycling = [e for e in schedule if e.waste_type == "recycling"]
        assert len(recycling) == 51

    def test_general_waste_count(self):
        schedule = load_schedule(SCHEDULE_PATH)
        general = [e for e in schedule if e.waste_type == "general_waste"]
        assert len(general) == 52

    def test_compost_count(self):
        schedule = load_schedule(SCHEDULE_PATH)
        compost = [e for e in schedule if e.waste_type == "compost"]
        assert len(compost) == 52


class TestLoadScheduleErrors:
    """Tests for error handling in load_schedule."""

    def test_missing_file_raises_value_error(self):
        with pytest.raises(ValueError, match="not found"):
            load_schedule("/nonexistent/schedule.json")

    def test_invalid_json_raises_value_error(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            f.write("not valid json {{{")
            tmp = f.name
        try:
            with pytest.raises(ValueError, match="Invalid JSON"):
                load_schedule(tmp)
        finally:
            os.unlink(tmp)

    def test_missing_year_key_raises_value_error(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump({"collections": {}}, f)
            tmp = f.name
        try:
            with pytest.raises(ValueError, match="'year' and 'collections'"):
                load_schedule(tmp)
        finally:
            os.unlink(tmp)

    def test_missing_collections_key_raises_value_error(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump({"year": 2026}, f)
            tmp = f.name
        try:
            with pytest.raises(ValueError, match="'year' and 'collections'"):
                load_schedule(tmp)
        finally:
            os.unlink(tmp)

    def test_non_integer_year_raises_value_error(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump({"year": "abc", "collections": {}}, f)
            tmp = f.name
        try:
            with pytest.raises(ValueError, match="must be an integer"):
                load_schedule(tmp)
        finally:
            os.unlink(tmp)

    def test_non_dict_top_level_raises_value_error(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump([1, 2, 3], f)
            tmp = f.name
        try:
            with pytest.raises(ValueError, match="must be a dict"):
                load_schedule(tmp)
        finally:
            os.unlink(tmp)


class TestLoadScheduleMalformedEntries:
    """Tests that malformed individual entries are skipped gracefully."""

    def test_unknown_waste_type_skipped(self):
        data = {
            "year": 2026,
            "collections": {
                "recycling": {"1": [5]},
                "unknown_type": {"1": [10]},
            },
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            schedule = load_schedule(tmp)
            assert len(schedule) == 1
            assert schedule[0].waste_type == "recycling"
        finally:
            os.unlink(tmp)

    def test_invalid_day_skipped(self):
        data = {
            "year": 2026,
            "collections": {
                "recycling": {"2": [1, 30]},  # Feb 30 is invalid
            },
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            schedule = load_schedule(tmp)
            assert len(schedule) == 1
            assert schedule[0].date == date(2026, 2, 1)
        finally:
            os.unlink(tmp)

    def test_invalid_month_skipped(self):
        data = {
            "year": 2026,
            "collections": {
                "recycling": {"abc": [1], "3": [15]},
            },
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            schedule = load_schedule(tmp)
            assert len(schedule) == 1
            assert schedule[0].date == date(2026, 3, 15)
        finally:
            os.unlink(tmp)

    def test_empty_collections_returns_empty_list(self):
        data = {"year": 2026, "collections": {}}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            schedule = load_schedule(tmp)
            assert schedule == []
        finally:
            os.unlink(tmp)


class TestSaveSchedule:
    """Tests for save_schedule serialization."""

    def test_round_trip_actual_schedule(self):
        original = load_schedule(SCHEDULE_PATH)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            tmp = f.name
        try:
            save_schedule(original, tmp)
            reloaded = load_schedule(tmp)
            original_set = {(e.date, e.waste_type) for e in original}
            reloaded_set = {(e.date, e.waste_type) for e in reloaded}
            assert original_set == reloaded_set
        finally:
            os.unlink(tmp)

    def test_empty_schedule_produces_valid_json(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            tmp = f.name
        try:
            save_schedule([], tmp)
            with open(tmp) as fh:
                data = json.load(fh)
            assert "year" in data
            assert "collections" in data
            assert data["collections"] == {}
        finally:
            os.unlink(tmp)

    def test_single_entry_round_trip(self):
        entries = [CollectionDay(date=date(2026, 3, 15), waste_type="recycling")]
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            tmp = f.name
        try:
            save_schedule(entries, tmp)
            reloaded = load_schedule(tmp)
            assert len(reloaded) == 1
            assert reloaded[0].date == date(2026, 3, 15)
            assert reloaded[0].waste_type == "recycling"
        finally:
            os.unlink(tmp)

    def test_output_json_structure(self):
        entries = [
            CollectionDay(date=date(2026, 1, 5), waste_type="recycling"),
            CollectionDay(date=date(2026, 1, 12), waste_type="recycling"),
            CollectionDay(date=date(2026, 2, 3), waste_type="compost"),
        ]
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            tmp = f.name
        try:
            save_schedule(entries, tmp)
            with open(tmp) as fh:
                data = json.load(fh)
            assert data["year"] == 2026
            assert data["collections"]["recycling"]["1"] == [5, 12]
            assert data["collections"]["compost"]["2"] == [3]
        finally:
            os.unlink(tmp)

    def test_deduplicates_entries(self):
        entries = [
            CollectionDay(date=date(2026, 1, 5), waste_type="recycling"),
            CollectionDay(date=date(2026, 1, 5), waste_type="recycling"),
        ]
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            tmp = f.name
        try:
            save_schedule(entries, tmp)
            with open(tmp) as fh:
                data = json.load(fh)
            assert data["collections"]["recycling"]["1"] == [5]
        finally:
            os.unlink(tmp)

    def test_months_sorted_numerically(self):
        entries = [
            CollectionDay(date=date(2026, 12, 1), waste_type="recycling"),
            CollectionDay(date=date(2026, 2, 1), waste_type="recycling"),
            CollectionDay(date=date(2026, 1, 1), waste_type="recycling"),
        ]
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            tmp = f.name
        try:
            save_schedule(entries, tmp)
            with open(tmp) as fh:
                data = json.load(fh)
            months = list(data["collections"]["recycling"].keys())
            assert months == ["1", "2", "12"]
        finally:
            os.unlink(tmp)

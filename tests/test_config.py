"""Unit tests for load_config function.

Tests cover:
- Missing config file raises SystemExit (Req 4.2)
- Invalid JSON raises SystemExit (Req 4.2)
- Missing required fields raise SystemExit with field names (Req 4.3)
- Valid config returns expected dict (Req 4.1)
"""

import json
import os
import tempfile

import pytest

from trash_notifier.notifier import load_config


class TestLoadConfigMissingFile:
    """Config file does not exist."""

    def test_missing_file_raises_system_exit(self):
        with pytest.raises(SystemExit):
            load_config("/nonexistent/config.json")


class TestLoadConfigInvalidJSON:
    """Config file contains invalid JSON."""

    def test_invalid_json_raises_system_exit(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            f.write("not valid json {{{")
            tmp = f.name
        try:
            with pytest.raises(SystemExit):
                load_config(tmp)
        finally:
            os.unlink(tmp)


class TestLoadConfigMissingFields:
    """Required fields are absent from the config."""

    def test_missing_bot_token_raises_system_exit(self):
        data = {"chat_id": "-100123"}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            with pytest.raises(SystemExit) as exc_info:
                load_config(tmp)
            assert exc_info.value.code == 1
        finally:
            os.unlink(tmp)

    def test_missing_bot_token_error_mentions_field(self, caplog):
        data = {"chat_id": "-100123"}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            with pytest.raises(SystemExit):
                load_config(tmp)
            assert "bot_token" in caplog.text
        finally:
            os.unlink(tmp)

    def test_missing_chat_id_raises_system_exit(self):
        data = {"bot_token": "fake-token"}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            with pytest.raises(SystemExit) as exc_info:
                load_config(tmp)
            assert exc_info.value.code == 1
        finally:
            os.unlink(tmp)

    def test_missing_chat_id_error_mentions_field(self, caplog):
        data = {"bot_token": "fake-token"}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            with pytest.raises(SystemExit):
                load_config(tmp)
            assert "chat_id" in caplog.text
        finally:
            os.unlink(tmp)

    def test_missing_both_fields_mentions_both(self, caplog):
        data = {"schedule_path": "schedule.json"}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            with pytest.raises(SystemExit):
                load_config(tmp)
            assert "bot_token" in caplog.text
            assert "chat_id" in caplog.text
        finally:
            os.unlink(tmp)


class TestLoadConfigValid:
    """Valid config file returns expected dict."""

    def test_valid_config_returns_all_fields(self):
        data = {
            "bot_token": "123:ABC",
            "chat_id": "-100999",
            "schedule_path": "my_schedule.json",
            "log_path": "my.log",
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            config = load_config(tmp)
            assert config["bot_token"] == "123:ABC"
            assert config["chat_id"] == "-100999"
            assert config["schedule_path"] == "my_schedule.json"
            assert config["log_path"] == "my.log"
        finally:
            os.unlink(tmp)

    def test_valid_config_defaults_optional_fields(self):
        data = {"bot_token": "123:ABC", "chat_id": "-100999"}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp = f.name
        try:
            config = load_config(tmp)
            assert config["schedule_path"] == "schedule.json"
            assert config["log_path"] == "notifier.log"
        finally:
            os.unlink(tmp)

    def test_valid_config_with_actual_file(self):
        """Test loading the actual config.json from the project."""
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "config.json"
        )
        config = load_config(config_path)
        assert "bot_token" in config
        assert "chat_id" in config
        assert "schedule_path" in config
        assert "log_path" in config

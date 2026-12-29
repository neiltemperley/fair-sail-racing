"""Users see a short message for an error; developers see the traceback."""
import logging

import pytest

from fair_sail_racing import cli
from fair_sail_racing.logging_setup import UserFormatter
from fair_sail_racing.utils import SheetError, WorkBookError


@pytest.fixture
def user_mode(monkeypatch):
    """Ignore any developer logging config."""
    monkeypatch.setattr(cli, "setup_logging", lambda level: None)


def run(*args):
    cli.app.meta(list(args))


def test_missing_workbook_has_no_traceback(user_mode, tmp_path, capsys):
    path = tmp_path / "missing.xlsx"
    with pytest.raises(SystemExit) as exc:
        run("calc-series", str(path))
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "not found" in err
    assert str(path) in err
    assert "Traceback" not in err


def test_invalid_workbook_has_no_traceback(user_mode, tmp_path, capsys):
    path = tmp_path / "junk.xlsx"
    path.write_text("not a workbook")
    with pytest.raises(SystemExit) as exc:
        run("calc-series", str(path))
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "not a valid Excel file" in err
    assert "Traceback" not in err


def test_verbose_keeps_the_exception(user_mode, tmp_path):
    with pytest.raises(WorkBookError):
        run("--verbose", "calc-series", str(tmp_path / "missing.xlsx"))


def test_developer_config_keeps_the_exception(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "setup_logging", lambda level: "dev.toml")
    with pytest.raises(WorkBookError):
        run("calc-series", str(tmp_path / "missing.xlsx"))


def test_sheet_error_message_is_unchanged():
    exc = SheetError("Bad row", workbook_name="a.xlsx", sheet_name="Race 1")
    assert cli.user_error_message(exc) == str(exc)


def test_locked_output_file_is_named():
    message = cli.user_error_message(
        PermissionError(13, "Permission denied", "Results/a.xlsx"))
    assert "Results/a.xlsx" in message
    assert "--verbose" not in message


def test_unexpected_error_says_how_to_get_details():
    message = cli.user_error_message(KeyError("oops"))
    assert "KeyError: 'oops'" in message
    assert "--verbose" in message


@pytest.mark.parametrize("level, text, expected", [
    (logging.INFO, "✅ Written", "✅ Written"),
    (logging.WARNING, "Check this", "⚠️ Check this"),
    (logging.WARNING, "⚠️ Check this", "⚠️ Check this"),
    (logging.ERROR, "Broken", "❌ Broken"),
])
def test_user_log_format(level, text, expected):
    record = logging.LogRecord("x", level, "f.py", 1, text, None, None)
    assert UserFormatter().format(record) == expected

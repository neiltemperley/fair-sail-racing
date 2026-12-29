import logging
import warnings
from pathlib import Path

import pytest

from fair_sail_racing.cli import app, calc_series, make_template


def test_all_input_samples():
    """
    Loop over all files in tests/input_samples and generate output files.
    """
    test_dir = Path(__file__).parent
    input_dir = test_dir / "input_samples"
    output_dir = Path(test_dir.parent) / "test_outputs"
    output_dir.mkdir(exist_ok=True)

    for input_file in input_dir.glob("*.xlsx"):
        # Output file in temporary directory
        output_file = output_dir / input_file.name.replace(".xlsx", "_out.txt")

        # Run CLI logic
        result = calc_series(str(input_file),
                             members_only=True)  #, str(output_file))

        # Optional assertion (basic check)
        assert result  # non-empty output

        # Print for manual inspection if needed
        print(f"{input_file.name} -> {output_file}")
        print(output_file.read_text())


def test_make_template_writes_new_file(tmp_path):
    path = tmp_path / "series.xlsx"
    make_template(output=str(path))
    assert path.stat().st_size > 0


def test_make_template_never_replaces_a_file(tmp_path, capsys):
    path = tmp_path / "series.xlsx"
    path.write_text("my results")
    with pytest.raises(SystemExit) as exc:
        make_template(output=str(path))
    assert exc.value.code == 1
    assert path.read_text() == "my results"
    assert "already exists" in capsys.readouterr().err


def test_help_names_the_template_command(capsys):
    app(["calc-series", "--help"], result_action="return_value")
    text = capsys.readouterr().out
    assert "make-template" in text
    assert "create-template" not in text


def test_template_has_no_warnings(tmp_path, caplog):
    """So a beginner's first run doesn't look as if something went wrong."""
    path = tmp_path / "series.xlsx"
    make_template(output=str(path))
    with (warnings.catch_warnings(record=True) as caught,
          caplog.at_level(logging.WARNING, logger="fair_sail_racing")):
        warnings.simplefilter("always")
        calc_series(str(path))
    assert [str(w.message) for w in caught
            if issubclass(w.category, UserWarning)] == []
    # Developer reminders are never shown to users:
    assert [r.getMessage() for r in caplog.records
            if r.name != "fair_sail_racing.fixme"] == []

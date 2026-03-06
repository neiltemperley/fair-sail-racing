import pytest
from pathlib import Path
from fair_sail_racing.cli import calc_series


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

import argparse
from pathlib import Path
from typing import List, Optional, Tuple

if __package__:
    from .extract_heart_rate_data import (
        DEFAULT_INPUT,
        extract_heart_rate_records,
        write_csv,
    )
else:
    from extract_heart_rate_data import (
        DEFAULT_INPUT,
        extract_heart_rate_records,
        write_csv,
    )


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "data/processed/heart_rate_end_dates_by_creation_date.csv"
)


def export_end_date_csv(input_path: Path, output_path: Path) -> Tuple[int, int]:
    records = extract_heart_rate_records(input_path, reading_field="endDate")
    return write_csv(records, output_path, reading_field="endDate")


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Export heart-rate endDate values grouped by the calendar date "
            "of creationDate."
        )
    )
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT, help="Apple Health XML export"
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="Output CSV path"
    )
    args = parser.parse_args(argv)

    number_of_days, number_of_records = export_end_date_csv(args.input, args.output)
    print(
        f"Wrote {number_of_records} heart-rate end dates across "
        f"{number_of_days} creation dates to {args.output}"
    )


if __name__ == "__main__":
    main()

import argparse
import csv
import re
import tempfile
from datetime import date
from decimal import Decimal, InvalidOperation
from itertools import zip_longest
from pathlib import Path
from typing import Dict, List, Optional, Tuple

if __package__:
    from .extract_heart_rate_data import parse_timestamp
else:
    from extract_heart_rate_data import parse_timestamp


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VALUES_INPUT = (
    PROJECT_ROOT / "data/processed/heart_rate_records_by_creation_date.csv"
)
DEFAULT_TIMES_INPUT = (
    PROJECT_ROOT / "data/processed/heart_rate_end_dates_by_creation_date.csv"
)
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data/processed"
VALUE_COLUMN_PATTERN = re.compile(r"value_(\d+)$")
END_DATE_COLUMN_PATTERN = re.compile(r"endDate_(\d+)$")


def _reading_columns(
    header: List[str], pattern: re.Pattern, column_type: str
) -> Dict[int, int]:
    columns = {
        int(match.group(1)): index
        for index, name in enumerate(header)
        if (match := pattern.fullmatch(name))
    }
    if not columns:
        raise ValueError(f"CSV has no {column_type}_N columns.")
    if sorted(columns) != list(range(1, len(columns) + 1)):
        raise ValueError(f"{column_type}_N columns must be numbered consecutively.")
    return columns


def _datetimeoffset_for_sql(value: str, csv_line: int, column_name: str) -> str:
    try:
        return parse_timestamp(value).isoformat()
    except ValueError as error:
        raise ValueError(
            f"CSV line {csv_line} has an invalid timestamp in {column_name}."
        ) from error


def prepare_heart_rate_sql_import(
    values_input: Path,
    times_input: Path,
    output_dir: Path,
) -> Tuple[int, int]:
    output_dir.mkdir(parents=True, exist_ok=True)
    values_output = output_dir / "heart_rate_values_long.csv"
    times_output = output_dir / "heart_rate_time_long.csv"

    with tempfile.TemporaryDirectory(
        prefix="heart-rate-sql-import-",
        dir=output_dir,
    ) as temporary_directory:
        staged_values = Path(temporary_directory) / values_output.name
        staged_times = Path(temporary_directory) / times_output.name
        number_of_days = 0
        number_of_readings = 0

        with values_input.open(
            encoding="utf-8-sig", newline=""
        ) as values_file, times_input.open(
            encoding="utf-8-sig", newline=""
        ) as times_file, staged_values.open(
            "w", encoding="utf-8", newline=""
        ) as values_out, staged_times.open(
            "w", encoding="utf-8", newline=""
        ) as times_out:
            values_reader = csv.reader(values_file)
            times_reader = csv.reader(times_file)
            values_header = next(values_reader, None)
            times_header = next(times_reader, None)
            if values_header is None or times_header is None:
                raise ValueError("Both input CSVs must have a header row.")
            if values_header[:3] != ["SampleID", "creationDate", "startDate"]:
                raise ValueError(
                    "Values CSV must start with SampleID, creationDate, startDate."
                )
            if times_header[:3] != ["SampleID", "creationDate", "startDate"]:
                raise ValueError(
                    "End-date CSV must start with SampleID, creationDate, startDate."
                )

            value_columns = _reading_columns(
                values_header,
                VALUE_COLUMN_PATTERN,
                "value",
            )
            end_date_columns = _reading_columns(
                times_header,
                END_DATE_COLUMN_PATTERN,
                "endDate",
            )
            if value_columns.keys() != end_date_columns.keys():
                raise ValueError(
                    "Values and end-date CSVs have different numbered columns."
                )

            values_writer = csv.writer(values_out)
            times_writer = csv.writer(times_out)
            values_writer.writerow(
                ["SampleID", "creationDate", "startDate", "ReadingNumber", "HeartRateValue"]
            )
            times_writer.writerow(
                ["SampleID", "creationDate", "startDate", "ReadingNumber", "EndDate"]
            )

            sentinel = object()
            for csv_line, pair in enumerate(
                zip_longest(values_reader, times_reader, fillvalue=sentinel),
                start=2,
            ):
                values_row, times_row = pair
                if values_row is sentinel or times_row is sentinel:
                    raise ValueError("Values and end-date CSVs have different row counts.")
                if len(values_row) != len(values_header):
                    raise ValueError(f"Values CSV line {csv_line} has an invalid width.")
                if len(times_row) != len(times_header):
                    raise ValueError(f"End-date CSV line {csv_line} has an invalid width.")
                if values_row[:3] != times_row[:3]:
                    raise ValueError(
                        f"Values and end-date CSV metadata differ on line {csv_line}."
                    )

                sample_id, creation_date, start_date = values_row[:3]
                try:
                    int(sample_id)
                    date.fromisoformat(creation_date)
                except ValueError as error:
                    raise ValueError(
                        f"CSV line {csv_line} has an invalid SampleID or creationDate."
                    ) from error
                start_date_for_sql = _datetimeoffset_for_sql(
                    start_date,
                    csv_line,
                    "startDate",
                )
                number_of_days += 1

                for reading_number in value_columns:
                    value = values_row[value_columns[reading_number]].strip()
                    end_date = times_row[end_date_columns[reading_number]].strip()
                    if bool(value) != bool(end_date):
                        raise ValueError(
                            f"Values and end-date CSVs differ for reading "
                            f"{reading_number} on line {csv_line}."
                        )
                    if not value:
                        continue
                    try:
                        heart_rate = Decimal(value)
                        if not heart_rate.is_finite():
                            raise InvalidOperation
                    except InvalidOperation as error:
                        raise ValueError(
                            f"CSV line {csv_line} has an invalid heart-rate value "
                            f"in value_{reading_number}."
                        ) from error

                    end_date_for_sql = _datetimeoffset_for_sql(
                        end_date,
                        csv_line,
                        f"endDate_{reading_number}",
                    )
                    reading_sample_id = number_of_readings + 1
                    reading = reading_number
                    values_writer.writerow(
                        [
                            reading_sample_id,
                            creation_date,
                            start_date_for_sql,
                            reading,
                            value,
                        ]
                    )
                    times_writer.writerow(
                        [
                            reading_sample_id,
                            creation_date,
                            start_date_for_sql,
                            reading,
                            end_date_for_sql,
                        ]
                    )
                    number_of_readings += 1

        staged_values.replace(values_output)
        staged_times.replace(times_output)

    return number_of_days, number_of_readings


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Convert wide heart-rate CSVs to normalized SQL Server import files."
        )
    )
    parser.add_argument(
        "--values-input",
        type=Path,
        default=DEFAULT_VALUES_INPUT,
        help="Wide heart-rate values CSV",
    )
    parser.add_argument(
        "--times-input",
        type=Path,
        default=DEFAULT_TIMES_INPUT,
        help="Wide heart-rate end-dates CSV",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for normalized CSV files",
    )
    args = parser.parse_args(argv)

    number_of_days, number_of_readings = prepare_heart_rate_sql_import(
        args.values_input,
        args.times_input,
        args.output_dir,
    )
    print(
        f"Wrote {number_of_readings} normalized heart-rate readings "
        f"for {number_of_days} dates to {args.output_dir}"
    )


if __name__ == "__main__":
    main()

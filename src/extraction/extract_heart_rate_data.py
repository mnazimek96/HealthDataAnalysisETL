import argparse
import csv
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = PROJECT_ROOT / "data/raw/apple_health_export/eksport.xml"
DEFAULT_OUTPUT = PROJECT_ROOT / "data/processed/heart_rate_records_by_creation_date.csv"
HEART_RATE_RECORD_TYPE = "HKQuantityTypeIdentifierHeartRate"
HeartRateRecord = Tuple[str, str, str]


def parse_timestamp(value: str) -> datetime:
    timestamp = value.strip()
    if (
        len(timestamp) >= 5
        and timestamp[-5] in "+-"
        and timestamp[-4:].isdigit()
    ):
        timestamp = timestamp[:-2] + ":" + timestamp[-2:]
    return datetime.fromisoformat(timestamp)


def extract_heart_rate_records(
    input_path: Path, reading_field: str = "value"
) -> Iterator[HeartRateRecord]:
    if reading_field not in ("value", "endDate"):
        raise ValueError("reading_field must be 'value' or 'endDate'.")

    stack: List[ET.Element] = []
    record_number = 0

    for event, element in ET.iterparse(input_path, events=("start", "end")):
        if event == "start":
            stack.append(element)
            continue

        parent = stack[-2] if len(stack) > 1 else None
        is_top_level_record = (
            element.tag == "Record"
            and parent is not None
            and parent.tag == "HealthData"
        )
        if (
            is_top_level_record
            and element.attrib.get("type") == HEART_RATE_RECORD_TYPE
        ):
            record_number += 1
            required_attributes = ("creationDate", "startDate", reading_field)
            missing_attributes = [
                name for name in required_attributes if name not in element.attrib
            ]
            if missing_attributes:
                raise ValueError(
                    f"Heart-rate record {record_number} is missing required "
                    "attribute(s): " + ", ".join(missing_attributes)
                )

            creation_date = element.attrib["creationDate"]
            creation_day = creation_date[:10]
            try:
                datetime.strptime(creation_day, "%Y-%m-%d")
                parse_timestamp(element.attrib["startDate"])
            except ValueError as error:
                raise ValueError(
                    f"Heart-rate record {record_number} has an invalid date."
                ) from error

            yield (
                creation_day,
                element.attrib["startDate"],
                element.attrib[reading_field],
            )

        if parent is not None:
            parent.remove(element)
            element.clear()
        stack.pop()


def write_csv(
    records: Iterable[HeartRateRecord],
    output_path: Path,
    reading_field: str = "value",
) -> Tuple[int, int]:
    if reading_field not in ("value", "endDate"):
        raise ValueError("reading_field must be 'value' or 'endDate'.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="heart-rate-export-") as temporary_directory:
        database_path = Path(temporary_directory) / "records.sqlite3"
        connection = sqlite3.connect(database_path)
        try:
            connection.execute(
                """
                CREATE TABLE records (
                    creation_date TEXT NOT NULL,
                    start_epoch REAL NOT NULL,
                    sequence INTEGER PRIMARY KEY,
                    start_date TEXT NOT NULL,
                    reading TEXT NOT NULL
                )
                """
            )
            sequence = 0
            batch = []
            with connection:
                for creation_day, start_date, value in records:
                    sequence += 1
                    batch.append(
                        (
                            creation_day,
                            parse_timestamp(start_date).timestamp(),
                            sequence,
                            start_date,
                            value,
                        )
                    )
                    if len(batch) == 1000:
                        connection.executemany(
                            """
                            INSERT INTO records
                                (creation_date, start_epoch, sequence, start_date, reading)
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            batch,
                        )
                        batch.clear()

                if batch:
                    connection.executemany(
                        """
                        INSERT INTO records
                            (creation_date, start_epoch, sequence, start_date, reading)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        batch,
                    )

            connection.execute(
                "CREATE INDEX records_by_day_and_start "
                "ON records (creation_date, start_epoch, sequence)"
            )
            number_of_records, number_of_days = connection.execute(
                "SELECT COUNT(*), COUNT(DISTINCT creation_date) FROM records"
            ).fetchone()
            maximum_readings = connection.execute(
                """
                SELECT MAX(reading_count)
                FROM (
                    SELECT COUNT(*) AS reading_count
                    FROM records
                    GROUP BY creation_date
                )
                """
            ).fetchone()[0] or 0

            fieldnames = ["SampleID", "creationDate", "startDate"] + [
                f"{reading_field}_{number}"
                for number in range(1, maximum_readings + 1)
            ]
            with output_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(fieldnames)
                current_day = None
                earliest_start_date = ""
                values: List[str] = []
                sample_id = 0

                def write_day() -> None:
                    if current_day is None:
                        return
                    row = [sample_id, current_day, earliest_start_date, *values]
                    row.extend([""] * (maximum_readings - len(values)))
                    writer.writerow(row)

                cursor = connection.execute(
                    """
                    SELECT creation_date, start_date, reading
                    FROM records
                    ORDER BY creation_date, start_epoch, sequence
                    """
                )
                for creation_day, start_date, reading in cursor:
                    if creation_day != current_day:
                        write_day()
                        sample_id += 1
                        current_day = creation_day
                        earliest_start_date = start_date
                        values = []
                    values.append(reading)
                write_day()
        finally:
            connection.close()

    return number_of_days, number_of_records


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Export heart-rate readings grouped by the calendar date of creationDate."
        )
    )
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT, help="Apple Health XML export"
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="Output CSV path"
    )
    args = parser.parse_args(argv)

    number_of_days, number_of_records = write_csv(
        extract_heart_rate_records(args.input),
        args.output,
    )
    print(
        f"Wrote {number_of_records} heart-rate records across "
        f"{number_of_days} creation dates to {args.output}"
    )


if __name__ == "__main__":
    main()

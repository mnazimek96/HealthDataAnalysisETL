import csv
import tempfile
import unittest
from pathlib import Path

from src.extraction.prepare_heart_rate_sql_import import (
    prepare_heart_rate_sql_import,
)


class PrepareHeartRateSqlImportTests(unittest.TestCase):
    def test_normalizes_matching_wide_csvs_into_rows_per_reading(self) -> None:
        values_header = [
            "SampleID",
            "creationDate",
            "startDate",
            "value_1",
            "value_2",
        ]
        times_header = [
            "SampleID",
            "creationDate",
            "startDate",
            "endDate_1",
            "endDate_2",
        ]
        values_rows = [
            [
                "1",
                "2020-01-02",
                "2020-01-02 06:00:00 +0000",
                "60.5",
                "65",
            ],
            [
                "2",
                "2020-01-03",
                "2020-01-03 07:00:00 +0100",
                "70",
                "",
            ],
        ]
        times_rows = [
            [
                "1",
                "2020-01-02",
                "2020-01-02 06:00:00 +0000",
                "2020-01-02 06:00:01 +0000",
                "2020-01-02 06:01:00 +0000",
            ],
            [
                "2",
                "2020-01-03",
                "2020-01-03 07:00:00 +0100",
                "2020-01-03 07:00:02 +0100",
                "",
            ],
        ]

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            values_input = root / "values.csv"
            times_input = root / "times.csv"
            output_dir = root / "normalized"
            for path, header, rows in (
                (values_input, values_header, values_rows),
                (times_input, times_header, times_rows),
            ):
                with path.open("w", encoding="utf-8", newline="") as csv_file:
                    writer = csv.writer(csv_file)
                    writer.writerow(header)
                    writer.writerows(rows)

            number_of_days, number_of_readings = prepare_heart_rate_sql_import(
                values_input,
                times_input,
                output_dir,
            )
            with (output_dir / "heart_rate_values_long.csv").open(
                encoding="utf-8", newline=""
            ) as csv_file:
                value_rows = list(csv.DictReader(csv_file))
            with (output_dir / "heart_rate_time_long.csv").open(
                encoding="utf-8", newline=""
            ) as csv_file:
                time_rows = list(csv.DictReader(csv_file))

        self.assertEqual((number_of_days, number_of_readings), (2, 3))
        self.assertEqual(
            value_rows,
            [
                {
                    "SampleID": "1",
                    "creationDate": "2020-01-02",
                    "startDate": "2020-01-02T06:00:00+00:00",
                    "ReadingNumber": "1",
                    "HeartRateValue": "60.5",
                },
                {
                    "SampleID": "2",
                    "creationDate": "2020-01-02",
                    "startDate": "2020-01-02T06:00:00+00:00",
                    "ReadingNumber": "2",
                    "HeartRateValue": "65",
                },
                {
                    "SampleID": "3",
                    "creationDate": "2020-01-03",
                    "startDate": "2020-01-03T07:00:00+01:00",
                    "ReadingNumber": "1",
                    "HeartRateValue": "70",
                },
            ],
        )
        self.assertEqual(
            [row["SampleID"] for row in value_rows],
            ["1", "2", "3"],
        )
        self.assertEqual(
            [row["EndDate"] for row in time_rows],
            [
                "2020-01-02T06:00:01+00:00",
                "2020-01-02T06:01:00+00:00",
                "2020-01-03T07:00:02+01:00",
            ],
        )
        self.assertEqual(
            [row["ReadingNumber"] for row in time_rows],
            [row["ReadingNumber"] for row in value_rows],
        )
        self.assertEqual(
            [row["SampleID"] for row in time_rows],
            ["1", "2", "3"],
        )

    def test_rejects_mismatched_metadata_without_creating_final_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            values_input = root / "values.csv"
            times_input = root / "times.csv"
            output_dir = root / "normalized"
            values_input.write_text(
                "SampleID,creationDate,startDate,value_1\n"
                "1,2020-01-02,2020-01-02 06:00:00 +0000,60\n",
                encoding="utf-8",
            )
            times_input.write_text(
                "SampleID,creationDate,startDate,endDate_1\n"
                "1,2020-01-03,2020-01-02 06:00:00 +0000,"
                "2020-01-02 06:00:01 +0000\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "metadata differ"):
                prepare_heart_rate_sql_import(
                    values_input,
                    times_input,
                    output_dir,
                )

            self.assertFalse((output_dir / "heart_rate_values_long.csv").exists())
            self.assertFalse((output_dir / "heart_rate_time_long.csv").exists())


if __name__ == "__main__":
    unittest.main()

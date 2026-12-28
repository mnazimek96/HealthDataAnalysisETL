import csv
import tempfile
import unittest
from pathlib import Path

from src.extraction.extract_heart_rate_data import (
    extract_heart_rate_records,
    write_csv,
)
from src.extraction.extract_heart_rate_end_dates import export_end_date_csv


class ExtractHeartRateTests(unittest.TestCase):
    def test_groups_by_creation_calendar_date_and_exports_values(self) -> None:
        xml = """<?xml version="1.0"?>
<HealthData>
  <Record type="HKQuantityTypeIdentifierHeartRate"
          creationDate="2020-01-02 23:59:00 +0000"
          startDate="2020-01-02 23:58:00 +0000"
          endDate="2020-01-02 23:58:00 +0000"
          value="65" />
  <Record type="HKQuantityTypeIdentifierHeartRate"
          creationDate="2020-01-03 07:00:00 +0000"
          startDate="2020-01-03 06:59:00 +0000"
          endDate="2020-01-03 06:59:00 +0000"
          value="70" />
  <Record type="HKQuantityTypeIdentifierHeartRate"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-02 06:00:00 +0000"
          endDate="2020-01-02 06:00:00 +0000"
          value="60" />
  <Record type="HKQuantityTypeIdentifierStepCount"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-02 06:00:00 +0000"
          endDate="2020-01-02 06:00:00 +0000"
          value="100" />
</HealthData>
"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            input_path = Path(temporary_directory) / "health.xml"
            output_path = Path(temporary_directory) / "heart_rate.csv"
            input_path.write_text(xml, encoding="utf-8")

            records = list(extract_heart_rate_records(input_path))
            number_of_days, number_of_records = write_csv(
                iter(records),
                output_path,
            )
            with output_path.open(encoding="utf-8", newline="") as csv_file:
                rows = list(csv.DictReader(csv_file))

        self.assertEqual(records, [
            ("2020-01-02", "2020-01-02 23:58:00 +0000", "65"),
            ("2020-01-03", "2020-01-03 06:59:00 +0000", "70"),
            ("2020-01-02", "2020-01-02 06:00:00 +0000", "60"),
        ])
        self.assertEqual((number_of_days, number_of_records), (2, 3))
        self.assertEqual(
            list(rows[0]),
            ["SampleID", "creationDate", "startDate", "value_1", "value_2"],
        )
        self.assertEqual(
            rows,
            [
                {
                    "SampleID": "1",
                    "creationDate": "2020-01-02",
                    "startDate": "2020-01-02 06:00:00 +0000",
                    "value_1": "60",
                    "value_2": "65",
                },
                {
                    "SampleID": "2",
                    "creationDate": "2020-01-03",
                    "startDate": "2020-01-03 06:59:00 +0000",
                    "value_1": "70",
                    "value_2": "",
                },
            ],
        )

    def test_rejects_heart_rate_record_missing_required_attributes(self) -> None:
        xml = """<?xml version="1.0"?>
<HealthData>
  <Record type="HKQuantityTypeIdentifierHeartRate"
          creationDate="2020-01-02 07:00:00 +0000"
          value="60" />
</HealthData>
"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            input_path = Path(temporary_directory) / "health.xml"
            input_path.write_text(xml, encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "startDate"):
                list(extract_heart_rate_records(input_path))

    def test_exports_end_dates_instead_of_values(self) -> None:
        xml = """<?xml version="1.0"?>
<HealthData>
  <Record type="HKQuantityTypeIdentifierHeartRate"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-02 01:00:00 +0000"
          endDate="2020-01-02 01:00:03 +0000"
          value="65" />
  <Record type="HKQuantityTypeIdentifierHeartRate"
          creationDate="2020-01-02 07:01:00 +0000"
          startDate="2020-01-02 00:00:00 +0000"
          endDate="2020-01-02 00:00:04 +0000"
          value="60" />
</HealthData>
"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            input_path = Path(temporary_directory) / "health.xml"
            output_path = Path(temporary_directory) / "heart_rate_end_dates.csv"
            input_path.write_text(xml, encoding="utf-8")

            number_of_days, number_of_records = export_end_date_csv(
                input_path,
                output_path,
            )
            with output_path.open(encoding="utf-8", newline="") as csv_file:
                rows = list(csv.DictReader(csv_file))

        self.assertEqual((number_of_days, number_of_records), (1, 2))
        self.assertEqual(
            list(rows[0]),
            [
                "SampleID",
                "creationDate",
                "startDate",
                "endDate_1",
                "endDate_2",
            ],
        )
        self.assertEqual(rows[0]["creationDate"], "2020-01-02")
        self.assertEqual(rows[0]["startDate"], "2020-01-02 00:00:00 +0000")
        self.assertEqual(rows[0]["endDate_1"], "2020-01-02 00:00:04 +0000")
        self.assertEqual(rows[0]["endDate_2"], "2020-01-02 01:00:03 +0000")


if __name__ == "__main__":
    unittest.main()

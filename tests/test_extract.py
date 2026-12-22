import csv
import tempfile
import unittest
from pathlib import Path

from src.extraction.extract_sleep_data import extract_sleep_records, write_csv


class ExtractSleepRecordsTests(unittest.TestCase):
    def test_groups_sleep_records_by_creation_date_and_writes_csv(self) -> None:
        xml = """<?xml version="1.0"?>
<HealthData>
  <Record type="HKCategoryTypeIdentifierSleepAnalysis"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-01 22:00:00 +0000"
          endDate="2020-01-01 23:00:00 +0000"
          value="AsleepCore" />
  <Record type="HKCategoryTypeIdentifierSleepAnalysis"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-01 21:00:00 +0000"
          endDate="2020-01-01 22:00:00 +0000"
          value="HKCategoryValueSleepAnalysisInBed" />
  <Record type="HKCategoryTypeIdentifierSleepAnalysis"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-01 23:00:00 +0000"
          endDate="2020-01-02 00:00:00 +0000"
          value="AsleepDeep" />
  <Record type="HKCategoryTypeIdentifierSleepAnalysis"
          creationDate="2020-01-03 07:00:00 +0000"
          startDate="2020-01-02 22:00:00 +0000"
          endDate="2020-01-02 23:00:00 +0000"
          value="AsleepREM" />
  <Record type="HKQuantityTypeIdentifierHeartRate"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-02 06:00:00 +0000"
          endDate="2020-01-02 06:01:00 +0000"
          value="60" />
  <Record type="HKCategoryTypeIdentifierSleepAnalysis"
          creationDate="2020-01-02 07:00:00 +0000"
          startDate="2020-01-02 23:00:00 +0000"
          endDate="2020-01-03 00:00:00 +0000"
          value="Awake" />
  <Record type="HKCategoryTypeIdentifierSleepAnalysis"
          creationDate="2020-01-04 07:00:00 +0000"
          startDate="2020-01-03 22:00:00 +0000"
          endDate="2020-01-04 06:00:00 +0000"
          value="HKCategoryValueSleepAnalysisInBed" />
</HealthData>
"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            input_path = Path(temporary_directory) / "health.xml"
            output_path = Path(temporary_directory) / "sleep.csv"
            input_path.write_text(xml, encoding="utf-8")

            grouped_records = extract_sleep_records(input_path)
            write_csv(grouped_records, output_path)

            with output_path.open(encoding="utf-8", newline="") as csv_file:
                rows = list(csv.DictReader(csv_file))

        self.assertEqual(len(rows), 3)
        self.assertEqual([row["SampleID"] for row in rows], ["1", "2", "3"])
        self.assertEqual(
            [row["Date"] for row in rows],
            [
                "2020-01-02 07:00:00 +0000",
                "2020-01-03 07:00:00 +0000",
                "2020-01-02 07:00:00 +0000",
            ],
        )
        self.assertEqual(
            list(rows[0]),
            [
                "SampleID",
                "Date",
                "startDate1",
                "endDate1",
                "value1",
                "startDate2",
                "endDate2",
                "value2",
            ],
        )
        self.assertEqual(
            rows[0]["startDate1"], "2020-01-01 22:00:00 +0000"
        )
        self.assertEqual(rows[0]["endDate1"], "2020-01-01 23:00:00 +0000")
        self.assertEqual(rows[0]["value1"], "AsleepCore")
        self.assertEqual(rows[0]["startDate2"], "2020-01-01 23:00:00 +0000")
        self.assertEqual(rows[0]["endDate2"], "2020-01-02 00:00:00 +0000")
        self.assertEqual(rows[0]["value2"], "AsleepDeep")
        self.assertEqual(rows[1]["startDate2"], "")
        self.assertEqual(rows[2]["startDate1"], "2020-01-02 23:00:00 +0000")
        self.assertEqual(rows[2]["value1"], "Awake")
        self.assertEqual(rows[2]["startDate2"], "")
        self.assertNotIn(
            "2020-01-04 07:00:00 +0000",
            [row["Date"] for row in rows],
        )
        self.assertFalse(
            any(
                "HKCategoryValueSleepAnalysisInBed" in value
                for row in rows
                for value in row.values()
            )
        )


if __name__ == "__main__":
    unittest.main()

import csv
import tempfile
import unittest
from pathlib import Path

from src.visualization.generate_heart_rate_report import (
    load_heart_rate_data,
    parse_timestamp,
    write_report,
)


class HeartRateReportTests(unittest.TestCase):
    def test_joins_by_sample_id_groups_by_date_and_writes_calendar_report(self) -> None:
        values_rows = [
            ["SampleID", "creationDate", "HeartRateValue"],
            ["1", "2020-01-02", "70"],
            ["2", "2020-01-02", "75.5"],
            ["3", "2020-01-03", "65"],
        ]
        times_rows = [
            ["SampleID", "creationDate", "EndDate"],
            ["1", "2020-01-02", "2020-01-02 00:01:00 +0000"],
            ["2", "2020-01-02", "2020-01-02 00:00:00 +0000"],
            ["3", "2020-01-03", "2020-01-03 00:00:00 +0000"],
        ]

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            values_input = root / "values.csv"
            times_input = root / "times.csv"
            output_path = root / "heart_rate.html"
            for path, rows in (
                (values_input, values_rows),
                (times_input, times_rows),
            ):
                with path.open("w", encoding="utf-8", newline="") as csv_file:
                    csv.writer(csv_file).writerows(rows)

            report_data = load_heart_rate_data(values_input, times_input)
            write_report(report_data, output_path)
            html = output_path.read_text(encoding="utf-8")

        self.assertEqual(len(report_data), 2)
        self.assertEqual(
            report_data["2020-01-02"],
            [
                (
                    round(
                        parse_timestamp("2020-01-02 00:00:00 +0000").timestamp()
                        * 1000
                    ),
                    75.5,
                ),
                (
                    round(
                        parse_timestamp("2020-01-02 00:01:00 +0000").timestamp()
                        * 1000
                    ),
                    70.0,
                ),
            ],
        )
        self.assertIn('id="calendar-days"', html)
        self.assertIn('id="previous-month"', html)
        self.assertIn('id="next-month"', html)
        self.assertIn("function renderCalendar()", html)
        self.assertIn("<canvas id=\"heart-rate-chart\"></canvas>", html)
        self.assertIn("<title>Heart rate by creation date</title>", html)

    def test_rejects_nonmatching_sample_ids(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            values_input = root / "values.csv"
            times_input = root / "times.csv"
            values_input.write_text(
                "SampleID,creationDate,HeartRateValue\n"
                "1,2020-01-02,70\n",
                encoding="utf-8",
            )
            times_input.write_text(
                "SampleID,creationDate,EndDate\n"
                "2,2020-01-02,2020-01-02 00:00:00 +0000\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "Invalid or mismatched"):
                load_heart_rate_data(values_input, times_input)


if __name__ == "__main__":
    unittest.main()

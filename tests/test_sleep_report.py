import csv
import tempfile
import unittest
from pathlib import Path

from src.visualization.generate_sleep_report import load_report_data, write_report


class SleepReportTests(unittest.TestCase):
    def test_loads_sleepdata_csv_into_date_groups_and_writes_standalone_html(self) -> None:
        headers = [
            "SampleID",
            "Date",
            "startDate1",
            "endDate1",
            "value1",
            "startDate2",
            "endDate2",
            "value2",
        ]
        rows = [
            [
                "1",
                "2022-10-08 05:52:55 +0100",
                "2022-10-07 21:05:07 +0100",
                "2022-10-07 21:30:07 +0100",
                "HKCategoryValueSleepAnalysisAsleepDeep",
                "2022-10-07 21:30:07 +0100",
                "2022-10-07 21:45:07 +0100",
                "HKCategoryValueSleepAnalysisAwake",
            ],
            [
                "2",
                "2022-10-08 05:52:55 +0100",
                "2022-10-07 21:45:07 +0100",
                "2022-10-07 22:15:07 +0100",
                "HKCategoryValueSleepAnalysisAsleepCore",
                "",
                "",
                "",
            ],
        ]
        with tempfile.TemporaryDirectory() as temporary_directory:
            input_path = Path(temporary_directory) / "sleep.csv"
            output_path = Path(temporary_directory) / "report.html"
            with input_path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(headers)
                writer.writerows(rows)

            report_data = load_report_data(input_path)
            write_report(report_data, output_path)
            html = output_path.read_text(encoding="utf-8")

        creation_date = "2022-10-08 05:52:55 +0100"
        self.assertEqual(len(report_data[creation_date]), 3)
        self.assertEqual(
            [segment["zone"] for segment in report_data[creation_date]],
            ["Deep", "Awake", "Core"],
        )
        self.assertIn("Total sleep duration", html)
        self.assertIn("Creation date", html)
        self.assertIn("#264653", html)
        self.assertIn('"zone": "Deep"', html)

    def test_reads_zone_labels_from_sleepzonedata_export(self) -> None:
        headers = [
            "SampleID",
            "Date",
            "startDate1",
            "endDate1",
            "SleepZone_1",
        ]
        with tempfile.TemporaryDirectory() as temporary_directory:
            input_path = Path(temporary_directory) / "sleep_zone_data.csv"
            with input_path.open("w", encoding="utf-8", newline="") as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(headers)
                writer.writerow(
                    [
                        "9",
                        "2022-10-08 05:52:55 +0100",
                        "2022-10-07 21:05:07 +0100",
                        "2022-10-07 21:30:07 +0100",
                        "Deep",
                    ]
                )

            report_data = load_report_data(input_path)

        self.assertEqual(
            list(report_data.values())[0][0]["zone"],
            "Deep",
        )


if __name__ == "__main__":
    unittest.main()

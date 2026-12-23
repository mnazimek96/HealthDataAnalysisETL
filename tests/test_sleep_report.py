import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from src.visualization.generate_sleep_report import (
    calculate_sleep_scores,
    load_report_data,
    parse_timestamp,
    write_report,
)


def make_segment(slot: int, start_text: str, end_text: str, zone: str) -> dict:
    start = parse_timestamp(start_text)
    end = parse_timestamp(end_text)
    return {
        "sampleID": 1,
        "slot": slot,
        "startText": start_text,
        "endText": end_text,
        "startMs": round(start.timestamp() * 1000),
        "endMs": round(end.timestamp() * 1000),
        "durationMinutes": (end - start).total_seconds() / 60,
        "zone": zone,
    }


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
        self.assertIn("Bedtime regularity · /30", html)
        self.assertIn("No previous night available for comparison.", html)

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

    def test_scores_bedtime_across_midnight_and_uses_previous_night(self) -> None:
        report_data = {
            "2022-10-07 08:10:00 +0100": [
                make_segment(
                    1,
                    "2022-10-06 23:50:00 +0100",
                    "2022-10-07 07:50:00 +0100",
                    "Core",
                )
            ],
            "2022-10-08 08:10:00 +0100": [
                make_segment(
                    1,
                    "2022-10-08 00:10:00 +0100",
                    "2022-10-08 08:10:00 +0100",
                    "Core",
                )
            ],
        }

        scores = calculate_sleep_scores(report_data)
        first_score = scores["2022-10-07 08:10:00 +0100"]
        second_score = scores["2022-10-08 08:10:00 +0100"]

        self.assertIsNone(first_score["regularityScore"])
        self.assertIsNone(first_score["totalScore"])
        self.assertEqual(second_score["bedtimeDifferenceMinutes"], 20.0)
        self.assertEqual(second_score["regularityScore"], 28.6)
        self.assertEqual(second_score["historyNights"], 1)
        self.assertEqual(second_score["totalScore"], 98.6)

    def test_awake_segments_count_as_one_episode_when_consecutive(self) -> None:
        report_data = {
            "2022-10-07 08:10:00 +0100": [
                make_segment(
                    1,
                    "2022-10-06 23:50:00 +0100",
                    "2022-10-07 01:50:00 +0100",
                    "Deep",
                ),
                make_segment(
                    2,
                    "2022-10-07 01:50:00 +0100",
                    "2022-10-07 02:00:00 +0100",
                    "Awake",
                ),
                make_segment(
                    3,
                    "2022-10-07 02:00:00 +0100",
                    "2022-10-07 02:05:00 +0100",
                    "Awake",
                ),
                make_segment(
                    4,
                    "2022-10-07 02:05:00 +0100",
                    "2022-10-07 08:05:00 +0100",
                    "Core",
                ),
            ]
        }

        score = calculate_sleep_scores(report_data)["2022-10-07 08:10:00 +0100"]

        self.assertEqual(score["sleepDurationMinutes"], 480.0)
        self.assertEqual(score["awakeMinutes"], 15.0)
        self.assertEqual(score["awakeningCount"], 1)
        self.assertEqual(score["awakeningCountScore"], 8.0)
        self.assertEqual(score["awakeDurationScore"], 7.5)

    def test_bedtime_regularity_uses_only_the_previous_13_nights(self) -> None:
        report_data = {}
        first_creation_date = date(2022, 10, 2)
        for night_index in range(15):
            creation_date = first_creation_date + timedelta(days=night_index)
            bedtime = "12:00:00" if night_index == 0 else "23:00:00"
            sleep_date = creation_date - timedelta(days=1)
            start_text = f"{sleep_date.isoformat()} {bedtime} +0100"
            start = parse_timestamp(start_text)
            end_text = f"{(start + timedelta(hours=8)).strftime('%Y-%m-%d %H:%M:%S')} +0100"
            report_data[
                f"{creation_date.isoformat()} 08:00:00 +0100"
            ] = [
                make_segment(
                    1,
                    start_text,
                    end_text,
                    "Core",
                )
            ]

        latest_date = "2022-10-16 08:00:00 +0100"
        score = calculate_sleep_scores(report_data)[latest_date]

        self.assertEqual(score["historyNights"], 13)
        self.assertEqual(score["regularityScore"], 30.0)


if __name__ == "__main__":
    unittest.main()

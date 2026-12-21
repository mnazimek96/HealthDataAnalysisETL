import argparse
import csv
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_ROOT / "data/raw/apple_health_export/eksport.xml"
DEFAULT_OUTPUT = PROJECT_ROOT / "data/processed/sleep_daily.csv"


def parse_date(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S %z")
    except ValueError:
        try:
            return datetime.fromisoformat(value)
        except ValueError as error:
            raise ValueError(f"Invalid date in sleep record: {value!r}") from error


def extract_sleep_days(input_path: Path) -> Dict[str, dict]:
    days: Dict[str, dict] = {}
    stack: List[ET.Element] = []

    for event, element in ET.iterparse(input_path, events=("start", "end")):
        if event == "start":
            stack.append(element)
            continue

        parent = stack[-2] if len(stack) > 1 else None
        is_record = element.tag == "Record"
        is_top_level_record = is_record and parent is not None and parent.tag == "HealthData"

        if is_top_level_record and element.attrib.get("type") == "HKCategoryTypeIdentifierSleepAnalysis":
            attributes = dict(element.attrib)
            start = parse_date(attributes["startDate"])
            end = parse_date(attributes["endDate"])
            if end < start:
                raise ValueError("Sleep record endDate is earlier than startDate")

            duration_minutes = (end - start).total_seconds() / 60
            category = attributes.get("value", "(missing)")
            day = days.setdefault(
                start.date().isoformat(),
                {
                    "record_count": 0,
                    "recorded_interval_minutes": 0.0,
                    "categories": defaultdict(float),
                    "source_names": set(),
                    "devices": set(),
                    "records": [],
                },
            )
            day["record_count"] += 1
            day["recorded_interval_minutes"] += duration_minutes
            day["categories"][category] += duration_minutes
            if attributes.get("sourceName"):
                day["source_names"].add(attributes["sourceName"])
            if attributes.get("device"):
                day["devices"].add(attributes["device"])

            metadata = [
                dict(child.attrib)
                for child in element
                if child.tag == "MetadataEntry"
            ]
            attributes["metadata"] = metadata
            attributes["duration_minutes"] = round(duration_minutes, 3)
            day["records"].append(attributes)

        if element.tag != "Record" and parent is not None and parent.tag == "Record":
            pass
        elif parent is not None:
            parent.remove(element)
            element.clear()

        stack.pop()

    return days


def write_daily_csv(days: Dict[str, dict], output_path: Path) -> None:
    categories = sorted(
        {
            category
            for day in days.values()
            for category in day["categories"]
        }
    )
    fieldnames = [
        "sleep_date",
        "record_count",
        "recorded_interval_minutes",
        "source_names",
        "devices",
        *(f"duration_minutes_{category}" for category in categories),
        "sleep_records",
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for sleep_date in sorted(days):
            day = days[sleep_date]
            row = {
                "sleep_date": sleep_date,
                "record_count": day["record_count"],
                "recorded_interval_minutes": round(day["recorded_interval_minutes"], 3),
                "source_names": " | ".join(sorted(day["source_names"])),
                "devices": " | ".join(sorted(day["devices"])),
                "sleep_records": json.dumps(day["records"], ensure_ascii=False),
            }
            row.update(
                {
                    f"duration_minutes_{category}": round(duration, 3)
                    for category, duration in day["categories"].items()
                }
            )
            writer.writerow(row)


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract Apple Health sleep records into one CSV row per day."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Apple Health XML export")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output CSV path")
    args = parser.parse_args(argv)

    days = extract_sleep_days(args.input)
    write_daily_csv(days, args.output)
    print(f"Wrote {len(days)} daily rows to {args.output}")


if __name__ == "__main__":
    main()

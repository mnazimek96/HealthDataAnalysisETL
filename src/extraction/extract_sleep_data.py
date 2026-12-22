import argparse
import csv
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = PROJECT_ROOT / "data/raw/apple_health_export/eksport.xml"
DEFAULT_OUTPUT = PROJECT_ROOT / "data/processed/sleep_records_by_creation_date.csv"
SLEEP_RECORD_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
IN_BED_VALUE = "HKCategoryValueSleepAnalysisInBed"
SleepRecord = Tuple[str, str, str]
SleepGroup = Tuple[str, List[SleepRecord]]


def extract_sleep_records(input_path: Path) -> List[SleepGroup]:
    sleep_groups: List[SleepGroup] = []
    stack: List[ET.Element] = []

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
            and element.attrib.get("type") == SLEEP_RECORD_TYPE
            and element.attrib.get("value") != IN_BED_VALUE
        ):
            required_attributes = ("creationDate", "startDate", "endDate", "value")
            missing_attributes = [
                name for name in required_attributes if name not in element.attrib
            ]
            if missing_attributes:
                raise ValueError(
                    "Sleep record is missing required attribute(s): "
                    + ", ".join(missing_attributes)
                )

            creation_date = element.attrib["creationDate"]
            record = (
                element.attrib["startDate"],
                element.attrib["endDate"],
                element.attrib["value"],
            )
            if sleep_groups and sleep_groups[-1][0] == creation_date:
                sleep_groups[-1][1].append(record)
            else:
                sleep_groups.append((creation_date, [record]))

        if parent is not None:
            parent.remove(element)
            element.clear()
        stack.pop()

    return sleep_groups


def write_csv(
    sleep_groups: List[SleepGroup], output_path: Path
) -> None:
    max_records = max((len(records) for _, records in sleep_groups), default=0)
    fieldnames = ["SampleID", "Date"]
    for record_number in range(1, max_records + 1):
        fieldnames.extend(
            (
                f"startDate{record_number}",
                f"endDate{record_number}",
                f"value{record_number}",
            )
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(fieldnames)

        for sample_id, (creation_date, records) in enumerate(sleep_groups, start=1):
            row = [sample_id, creation_date]
            for record in records:
                row.extend(record)
            row.extend([""] * (3 * (max_records - len(records))))
            writer.writerow(row)


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Extract sleep records, grouped by creationDate, into a CSV."
    )
    parser.add_argument(
        "--input", type=Path, default=DEFAULT_INPUT, help="Apple Health XML export"
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="Output CSV path"
    )
    args = parser.parse_args(argv)

    sleep_groups = extract_sleep_records(args.input)
    write_csv(sleep_groups, args.output)
    print(f"Wrote {len(sleep_groups)} grouped sleep rows to {args.output}")


if __name__ == "__main__":
    main()

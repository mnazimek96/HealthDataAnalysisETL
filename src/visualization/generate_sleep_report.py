import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = PROJECT_ROOT / "data/processed/sleep_records_by_creation_date.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports/sleep_zone_timeline.html"

ZONE_LABELS = {
    "HKCategoryValueSleepAnalysisAsleepCore": "Core",
    "HKCategoryValueSleepAnalysisAsleepDeep": "Deep",
    "HKCategoryValueSleepAnalysisAsleepREM": "REM",
    "HKCategoryValueSleepAnalysisAsleepUnspecified": "Unspecified",
    "HKCategoryValueSleepAnalysisAwake": "Awake",
    "Core": "Core",
    "Deep": "Deep",
    "REM": "REM",
    "Unspecified": "Unspecified",
    "Awake": "Awake",
}
IN_BED_VALUE = "HKCategoryValueSleepAnalysisInBed"

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sleep zone timeline</title>
  <style>
    :root {
      color-scheme: light;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: #172033;
      background: #f3f6fa;
    }
    * { box-sizing: border-box; }
    body { margin: 0; padding: 32px 18px; }
    main { max-width: 1180px; margin: auto; }
    header { margin-bottom: 22px; }
    h1 { margin: 0 0 8px; font-size: clamp(1.7rem, 3vw, 2.4rem); }
    header p, .note { color: #5b6678; line-height: 1.5; }
    .panel {
      background: white;
      border: 1px solid #e0e6ee;
      border-radius: 14px;
      padding: 22px;
      box-shadow: 0 5px 20px #1c2a3a0c;
    }
    .controls { display: flex; align-items: end; gap: 18px; flex-wrap: wrap; }
    label { display: grid; gap: 7px; font-weight: 650; }
    select {
      min-width: min(440px, 85vw);
      padding: 10px 12px;
      border: 1px solid #b9c4d2;
      border-radius: 8px;
      background: white;
      color: inherit;
      font: inherit;
    }
    .summary { color: #5b6678; padding-bottom: 10px; }
    .metrics {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
      margin: 20px 0;
    }
    .metric {
      padding: 15px 17px;
      background: #f7f9fc;
      border: 1px solid #e7ebf1;
      border-radius: 10px;
    }
    .metric-label { display: block; color: #5b6678; font-size: .9rem; }
    .metric-value { display: block; margin-top: 5px; font-size: 1.35rem; font-weight: 700; }
    .chart-scroll { overflow-x: auto; }
    svg { display: block; max-width: none; }
    .legend { display: flex; flex-wrap: wrap; gap: 12px 20px; margin-top: 12px; }
    .legend-item { display: inline-flex; gap: 8px; align-items: center; color: #475366; }
    .swatch { width: 14px; height: 14px; border-radius: 4px; }
    .note { margin: 16px 0 0; font-size: .9rem; }
    .empty { color: #5b6678; padding: 42px 10px; text-align: center; }
    @media (max-width: 600px) {
      body { padding: 18px 10px; }
      .panel { padding: 16px; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Sleep zone timeline</h1>
      <p>Choose a creation date to view its sleep stages over clock time.
         Total sleep excludes Awake intervals.</p>
    </header>
    <section class="panel">
      <div class="controls">
        <label for="creation-date">
          Creation date
          <select id="creation-date"></select>
        </label>
        <div class="summary" id="record-summary"></div>
      </div>
      <div class="metrics">
        <div class="metric">
          <span class="metric-label">Total sleep duration</span>
          <span class="metric-value" id="sleep-duration">—</span>
        </div>
        <div class="metric">
          <span class="metric-label">Awake time</span>
          <span class="metric-value" id="awake-duration">—</span>
        </div>
      </div>
      <div class="chart-scroll" id="chart"></div>
      <div class="legend" id="legend"></div>
      <p class="note">
        Hover over an interval for its start, end, zone, and duration.
        Clock labels use your browser's local time; hover details retain the
        original timestamp and offset.
      </p>
    </section>
  </main>
  <script id="sleep-data" type="application/json">__SLEEP_DATA__</script>
  <script>
    const data = JSON.parse(document.getElementById("sleep-data").textContent);
    const colors = {
      Core: "#2A9D8F",
      Deep: "#264653",
      REM: "#7B2CBF",
      Unspecified: "#8D99AE",
      Awake: "#E76F51"
    };
    const zoneOrder = ["Awake", "REM", "Core", "Deep", "Unspecified"];
    const dateSelect = document.getElementById("creation-date");
    const chart = document.getElementById("chart");

    function formatDuration(minutes) {
      const rounded = Math.round(minutes);
      const hours = Math.floor(rounded / 60);
      const remainder = rounded % 60;
      return `${hours} hr ${String(remainder).padStart(2, "0")} min`;
    }

    function localClock(milliseconds) {
      return new Intl.DateTimeFormat(undefined, {
        month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"
      }).format(new Date(milliseconds));
    }

    function svgElement(name, attributes, text) {
      const node = document.createElementNS("http://www.w3.org/2000/svg", name);
      for (const [key, value] of Object.entries(attributes)) {
        node.setAttribute(key, value);
      }
      if (text !== undefined) node.textContent = text;
      return node;
    }

    function renderLegend() {
      const legend = document.getElementById("legend");
      legend.replaceChildren();
      for (const zone of zoneOrder) {
        const item = document.createElement("span");
        item.className = "legend-item";
        const swatch = document.createElement("span");
        swatch.className = "swatch";
        swatch.style.backgroundColor = colors[zone];
        const label = document.createElement("span");
        label.textContent = zone;
        item.append(swatch, label);
        legend.append(item);
      }
    }

    function render() {
      const creationDate = dateSelect.value;
      const segments = data[creationDate] || [];
      const sleepMinutes = segments
        .filter(segment => segment.zone !== "Awake")
        .reduce((sum, segment) => sum + segment.durationMinutes, 0);
      const awakeMinutes = segments
        .filter(segment => segment.zone === "Awake")
        .reduce((sum, segment) => sum + segment.durationMinutes, 0);
      document.getElementById("sleep-duration").textContent = formatDuration(sleepMinutes);
      document.getElementById("awake-duration").textContent = formatDuration(awakeMinutes);
      const sampleIds = [...new Set(segments.map(segment => segment.sampleID))];
      document.getElementById("record-summary").textContent =
        `${segments.length} intervals · ${sampleIds.length} source row${sampleIds.length === 1 ? "" : "s"}`;
      chart.replaceChildren();

      if (!segments.length) {
        const empty = document.createElement("div");
        empty.className = "empty";
        empty.textContent = "No sleep intervals for this creation date.";
        chart.append(empty);
        return;
      }

      const width = Math.max(chart.clientWidth, 760);
      const height = 350;
      const margin = { top: 20, right: 24, bottom: 58, left: 112 };
      const plotWidth = width - margin.left - margin.right;
      const plotHeight = height - margin.top - margin.bottom;
      const minTime = Math.min(...segments.map(segment => segment.startMs));
      const maxTime = Math.max(...segments.map(segment => segment.endMs));
      const timeRange = Math.max(maxTime - minTime, 60000);
      const x = time => margin.left + ((time - minTime) / timeRange) * plotWidth;
      const yForZone = zone =>
        margin.top + (zoneOrder.indexOf(zone) + 0.5) * (plotHeight / zoneOrder.length);
      const svg = svgElement("svg", {
        viewBox: `0 0 ${width} ${height}`,
        width,
        height,
        role: "img",
        "aria-label": `Sleep zone intervals for ${creationDate}`
      });

      for (const zone of zoneOrder) {
        const y = yForZone(zone);
        svg.append(svgElement("line", {
          x1: margin.left, x2: width - margin.right, y1: y, y2: y,
          stroke: "#e7ebf1", "stroke-width": 1
        }));
        svg.append(svgElement("text", {
          x: margin.left - 12, y: y + 4, "text-anchor": "end",
          fill: "#475366", "font-size": 13
        }, zone));
      }

      for (let tick = 0; tick <= 5; tick += 1) {
        const time = minTime + (timeRange * tick) / 5;
        const tickX = x(time);
        svg.append(svgElement("line", {
          x1: tickX, x2: tickX, y1: margin.top, y2: height - margin.bottom,
          stroke: "#edf0f4", "stroke-width": 1
        }));
        svg.append(svgElement("text", {
          x: tickX, y: height - margin.bottom + 22, "text-anchor": "middle",
          fill: "#5b6678", "font-size": 12
        }, localClock(time)));
      }

      for (const segment of segments) {
        const x1 = x(segment.startMs);
        const x2 = x(segment.endMs);
        const rect = svgElement("rect", {
          x: x1,
          y: yForZone(segment.zone) - 13,
          width: Math.max(x2 - x1, 1),
          height: 26,
          rx: 4,
          fill: colors[segment.zone]
        });
        const tooltip =
          `${segment.zone}: ${segment.startText} – ${segment.endText}\n` +
          `${segment.durationMinutes.toFixed(2)} minutes · SampleID ${segment.sampleID}`;
        rect.append(svgElement("title", {}, tooltip));
        svg.append(rect);
      }

      chart.append(svg);
    }

    for (const creationDate of Object.keys(data).sort()) {
      dateSelect.add(new Option(creationDate, creationDate));
    }
    dateSelect.addEventListener("change", render);
    window.addEventListener("resize", render);
    renderLegend();
    render();
  </script>
</body>
</html>
"""


def parse_timestamp(value: str) -> datetime:
    timestamp = value.strip()
    if (
        len(timestamp) >= 5
        and timestamp[-5] in "+-"
        and timestamp[-4:].isdigit()
    ):
        timestamp = timestamp[:-2] + ":" + timestamp[-2:]
    return datetime.fromisoformat(timestamp)


def load_report_data(input_path: Path) -> Dict[str, List[dict]]:
    with input_path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None:
            raise ValueError(f"CSV has no header row: {input_path}")

        headers = set(reader.fieldnames)
        date_column = "Date" if "Date" in headers else "creationDate"
        if date_column not in headers or "SampleID" not in headers:
            raise ValueError("CSV must contain SampleID and Date/creationDate columns.")

        slot_numbers = sorted(
            int(header[len("startDate"):])
            for header in headers
            if header.startswith("startDate")
            and header[len("startDate"):].isdigit()
        )
        if not slot_numbers:
            raise ValueError("CSV has no startDateN columns.")

        required_columns = {
            column
            for slot_number in slot_numbers
            for column in (f"startDate{slot_number}", f"endDate{slot_number}")
        }
        missing_columns = required_columns - headers
        if missing_columns:
            raise ValueError(
                "CSV is missing required interval columns: "
                + ", ".join(sorted(missing_columns))
            )
        for slot_number in slot_numbers:
            if (
                f"value{slot_number}" not in headers
                and f"SleepZone_{slot_number}" not in headers
            ):
                raise ValueError(
                    f"CSV is missing a zone column for slot {slot_number}."
                )

        report_data: Dict[str, List[dict]] = {}
        for line_number, row in enumerate(reader, start=2):
            creation_date = (row.get(date_column) or "").strip()
            sample_id_text = (row.get("SampleID") or "").strip()
            if not creation_date or not sample_id_text:
                raise ValueError(
                    f"CSV row {line_number} is missing SampleID or creation date."
                )

            sample_id = int(sample_id_text)
            for slot_number in slot_numbers:
                raw_zone = (
                    row.get(f"value{slot_number}")
                    or row.get(f"SleepZone_{slot_number}")
                    or ""
                ).strip()
                if not raw_zone or raw_zone == IN_BED_VALUE:
                    continue
                if raw_zone not in ZONE_LABELS:
                    raise ValueError(
                        f"Unknown sleep zone {raw_zone!r} in CSV row {line_number}."
                    )

                start_text = (row.get(f"startDate{slot_number}") or "").strip()
                end_text = (row.get(f"endDate{slot_number}") or "").strip()
                if not start_text or not end_text:
                    raise ValueError(
                        f"CSV row {line_number}, slot {slot_number} is missing a timestamp."
                    )

                start = parse_timestamp(start_text)
                end = parse_timestamp(end_text)
                if end <= start:
                    raise ValueError(
                        f"CSV row {line_number}, slot {slot_number} ends before its start."
                    )

                duration_minutes = (end - start).total_seconds() / 60
                report_data.setdefault(creation_date, []).append(
                    {
                        "sampleID": sample_id,
                        "slot": slot_number,
                        "startText": start_text,
                        "endText": end_text,
                        "startMs": round(start.timestamp() * 1000),
                        "endMs": round(end.timestamp() * 1000),
                        "durationMinutes": round(duration_minutes, 3),
                        "zone": ZONE_LABELS[raw_zone],
                    }
                )

    for segments in report_data.values():
        segments.sort(key=lambda segment: (segment["startMs"], segment["sampleID"], segment["slot"]))
    return report_data


def write_report(report_data: Dict[str, List[dict]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    json_data = json.dumps(report_data, ensure_ascii=False)
    json_data = (
        json_data.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    output_path.write_text(
        HTML_TEMPLATE.replace("__SLEEP_DATA__", json_data),
        encoding="utf-8",
    )


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Generate a standalone HTML sleep-zone timeline report."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Sleep CSV")
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="Output HTML report"
    )
    args = parser.parse_args(argv)

    report_data = load_report_data(args.input)
    write_report(report_data, args.output)
    print(
        f"Wrote sleep timeline for {len(report_data)} creation dates "
        f"to {args.output}"
    )


if __name__ == "__main__":
    main()

import argparse
import csv
import json
from datetime import datetime
from math import atan2, cos, pi, sin
from pathlib import Path
from typing import Dict, List, Optional, TypedDict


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


class NightScore(TypedDict):
    sleepDurationMinutes: float
    durationScore: float
    bedtime: Optional[str]
    bedtimeDifferenceMinutes: Optional[float]
    regularityScore: Optional[float]
    historyNights: int
    awakeningCount: int
    awakeMinutes: float
    awakeningCountScore: float
    awakeDurationScore: float
    totalScore: Optional[float]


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
    .metric-detail { display: block; margin-top: 7px; color: #5b6678; font-size: .85rem; line-height: 1.4; }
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
          <span class="metric-label">Sleep score</span>
          <span class="metric-value" id="sleep-score">—</span>
        </div>
        <div class="metric">
          <span class="metric-label">Sleep duration · /50</span>
          <span class="metric-value" id="duration-score">—</span>
          <span class="metric-detail" id="duration-score-detail"></span>
        </div>
        <div class="metric">
          <span class="metric-label">Bedtime regularity · /30</span>
          <span class="metric-value" id="regularity-score">—</span>
          <span class="metric-detail" id="regularity-score-detail"></span>
        </div>
        <div class="metric">
          <span class="metric-label">Awakenings · /20</span>
          <span class="metric-value" id="awakening-score">—</span>
          <span class="metric-detail" id="awakening-score-detail"></span>
        </div>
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
        original timestamp and offset. Sleep scores are an estimate using the
        documented thresholds, not Apple's proprietary score.
      </p>
    </section>
  </main>
  <script id="sleep-data" type="application/json">__SLEEP_DATA__</script>
  <script id="sleep-scores" type="application/json">__SLEEP_SCORES__</script>
  <script>
    const data = JSON.parse(document.getElementById("sleep-data").textContent);
    const sleepScores = JSON.parse(document.getElementById("sleep-scores").textContent);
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

    function formatPoints(points, maximum) {
      return points === null ? "Not available" : `${points.toFixed(1)} / ${maximum}`;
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
      const score = sleepScores[creationDate];
      document.getElementById("sleep-score").textContent =
        formatPoints(score.totalScore, 100);
      document.getElementById("duration-score").textContent =
        formatPoints(score.durationScore, 50);
      document.getElementById("duration-score-detail").textContent =
        `${formatDuration(score.sleepDurationMinutes)} actual sleep; 8 hr target`;
      document.getElementById("regularity-score").textContent =
        formatPoints(score.regularityScore, 30);
      if (score.regularityScore === null) {
        document.getElementById("regularity-score-detail").textContent =
          "No previous night available for comparison.";
      } else {
        const difference = score.bedtimeDifferenceMinutes;
        const bedtimeComparison = Math.abs(difference) < 0.5
          ? "at the average bedtime"
          : `${Math.abs(difference).toFixed(0)} min ` +
            `${difference < 0 ? "earlier" : "later"} than average`;
        document.getElementById("regularity-score-detail").textContent =
          `${bedtimeComparison} across ${score.historyNights} previous nights.`;
      }
      document.getElementById("awakening-score").textContent =
        formatPoints(
          score.awakeningCountScore + score.awakeDurationScore,
          20
        );
      document.getElementById("awakening-score-detail").textContent =
        `${score.awakeningCount} wake episode(s) · ` +
        `${formatDuration(score.awakeMinutes)} awake ` +
        `(${score.awakeningCountScore.toFixed(1)} / 10 count, ` +
        `${score.awakeDurationScore.toFixed(1)} / 10 duration)`;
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


def calculate_sleep_scores(
    report_data: Dict[str, List[dict]],
) -> Dict[str, NightScore]:
    scores: Dict[str, NightScore] = {}
    ordered_dates = sorted(
        report_data,
        key=lambda creation_date: (parse_timestamp(creation_date), creation_date),
    )
    bedtime_history: List[float] = []

    for creation_date in ordered_dates:
        segments = report_data[creation_date]
        sleep_minutes = sum(
            segment["durationMinutes"]
            for segment in segments
            if segment["zone"] != "Awake"
        )
        awake_segments = [
            segment for segment in segments if segment["zone"] == "Awake"
        ]
        awake_minutes = sum(
            segment["durationMinutes"] for segment in awake_segments
        )
        ordered_segments = sorted(
            segments,
            key=lambda segment: (segment["startMs"], segment["sampleID"], segment["slot"]),
        )
        awakening_count = sum(
            segment["zone"] == "Awake"
            and (index == 0 or ordered_segments[index - 1]["zone"] != "Awake")
            for index, segment in enumerate(ordered_segments)
        )
        bedtime_segment = next(
            (segment for segment in ordered_segments if segment["zone"] != "Awake"),
            None,
        )
        bedtime_minutes = None
        bedtime_text = None
        if bedtime_segment is not None:
            bedtime_text = bedtime_segment["startText"]
            bedtime = parse_timestamp(bedtime_text)
            bedtime_minutes = (
                bedtime.hour * 60
                + bedtime.minute
                + bedtime.second / 60
                + bedtime.microsecond / 60_000_000
            )

        duration_score = max(
            0.0,
            50.0 * (1.0 - abs(sleep_minutes - 480.0) / 240.0),
        )
        previous_bedtimes = bedtime_history[-13:]
        regularity_score = None
        bedtime_difference = None
        if bedtime_minutes is not None and previous_bedtimes:
            radians = [value * 2.0 * pi / 1440.0 for value in previous_bedtimes]
            mean_sin = sum(sin(value) for value in radians)
            mean_cos = sum(cos(value) for value in radians)
            if abs(mean_sin) + abs(mean_cos) > 1e-9:
                average_angle = atan2(mean_sin, mean_cos)
                average_bedtime = (average_angle % (2.0 * pi)) * 1440.0 / (2.0 * pi)
                bedtime_difference = (
                    (bedtime_minutes - average_bedtime + 720.0) % 1440.0
                ) - 720.0
                deviation = abs(bedtime_difference)
                regularity_score = max(
                    0.0,
                    30.0 * (1.0 - max(0.0, deviation - 15.0) / 105.0),
                )

        awakening_count_score = max(
            0.0,
            10.0 * (1.0 - awakening_count / 5.0),
        )
        awake_duration_score = max(
            0.0,
            10.0 * (1.0 - awake_minutes / 60.0),
        )
        total_score = None
        if regularity_score is not None:
            total_score = round(
                duration_score
                + regularity_score
                + awakening_count_score
                + awake_duration_score,
                1,
            )

        scores[creation_date] = {
            "sleepDurationMinutes": round(sleep_minutes, 1),
            "durationScore": round(duration_score, 1),
            "bedtime": bedtime_text,
            "bedtimeDifferenceMinutes": (
                round(bedtime_difference, 1)
                if bedtime_difference is not None
                else None
            ),
            "regularityScore": (
                round(regularity_score, 1)
                if regularity_score is not None
                else None
            ),
            "historyNights": len(previous_bedtimes),
            "awakeningCount": awakening_count,
            "awakeMinutes": round(awake_minutes, 1),
            "awakeningCountScore": round(awakening_count_score, 1),
            "awakeDurationScore": round(awake_duration_score, 1),
            "totalScore": total_score,
        }
        if bedtime_minutes is not None:
            bedtime_history.append(bedtime_minutes)

    return scores


def write_report(report_data: Dict[str, List[dict]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    json_data = _json_for_script(report_data)
    json_scores = _json_for_script(calculate_sleep_scores(report_data))
    output_path.write_text(
        HTML_TEMPLATE.replace("__SLEEP_DATA__", json_data).replace(
            "__SLEEP_SCORES__", json_scores
        ),
        encoding="utf-8",
    )


def _json_for_script(data: object) -> str:
    return (
        json.dumps(data, ensure_ascii=False)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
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

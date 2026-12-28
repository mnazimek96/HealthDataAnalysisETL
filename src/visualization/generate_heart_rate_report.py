import argparse
import csv
import json
import math
from datetime import datetime
from itertools import zip_longest
from pathlib import Path
from typing import Dict, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VALUES_INPUT = (
    PROJECT_ROOT / "data/processed/heart_rate_values_long.csv"
)
DEFAULT_TIMES_INPUT = PROJECT_ROOT / "data/processed/heart_rate_time_long.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports/heart_rate_timeline.html"
HeartRatePoint = Tuple[int, float]

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Heart rate by creation date</title>
  <style>
    :root {
      color-scheme: light;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: #172033;
      background: #f3f6fa;
    }
    * { box-sizing: border-box; }
    body { margin: 0; padding: 28px 18px; }
    main { max-width: 1440px; margin: auto; }
    h1 { margin: 0 0 8px; font-size: clamp(1.7rem, 3vw, 2.4rem); }
    .intro { color: #5b6678; line-height: 1.5; margin: 0 0 20px; }
    .layout { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 18px; }
    .panel {
      background: white;
      border: 1px solid #e0e6ee;
      border-radius: 14px;
      padding: 20px;
      box-shadow: 0 5px 20px #1c2a3a0c;
    }
    .calendar-heading { margin: 0 0 16px; font-size: 1.1rem; }
    .calendar-toolbar {
      display: grid;
      grid-template-columns: 1fr auto 1fr;
      align-items: center;
      gap: 8px;
      margin-bottom: 14px;
    }
    .calendar-toolbar h3 { margin: 0; font-size: 1rem; text-align: center; }
    .calendar-nav {
      padding: 8px 10px;
      border: 1px solid #cbd4df;
      border-radius: 8px;
      background: white;
      color: inherit;
      font: inherit;
      cursor: pointer;
    }
    .calendar-nav:last-child { justify-self: end; }
    .calendar-nav:disabled { color: #aeb8c5; cursor: default; }
    .calendar-grid { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
    .weekday { padding: 6px 0; color: #5b6678; font-size: .78rem; font-weight: 650; text-align: center; }
    .calendar-day {
      aspect-ratio: 1;
      border: 1px solid transparent;
      border-radius: 8px;
      background: transparent;
      color: #aeb8c5;
      font: inherit;
    }
    .calendar-day.available { border-color: #d7e5f4; background: #edf5fd; color: #1d5e9f; cursor: pointer; }
    .calendar-day.available:hover { border-color: #2676c9; }
    .calendar-day.selected { border-color: #2676c9; background: #2676c9; color: white; font-weight: 700; }
    .calendar-day:focus-visible, .calendar-nav:focus-visible { outline: 3px solid #8bb9e8; outline-offset: 2px; }
    .calendar-count, .hint { color: #5b6678; font-size: .88rem; line-height: 1.4; }
    .calendar-count { margin: 14px 0 0; }
    .metrics {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
      gap: 10px;
      margin: 16px 0;
    }
    .metric {
      background: #f7f9fc;
      border: 1px solid #e7ebf1;
      border-radius: 10px;
      padding: 13px 15px;
    }
    .metric-label { display: block; color: #5b6678; font-size: .88rem; }
    .metric-value { display: block; margin-top: 5px; font-size: 1.28rem; font-weight: 700; }
    .chart-scroll { overflow-x: auto; }
    canvas { display: block; }
    .tooltip { min-height: 1.4em; margin: 10px 0 0; color: #475366; font-variant-numeric: tabular-nums; }
    .hint { margin: 14px 0 0; }
    .empty { color: #5b6678; padding: 70px 10px; text-align: center; }
    @media (max-width: 760px) {
      body { padding: 18px 10px; }
      .layout { grid-template-columns: 1fr; }
      .panel { padding: 15px; }
    }
  </style>
</head>
<body>
  <main>
    <h1>Heart rate by creation date</h1>
    <p class="intro">
      Choose an available day on the calendar to view heart-rate readings over time.
      The horizontal axis uses EndDate; the vertical axis shows beats per minute.
    </p>
    <div class="layout">
      <aside class="panel">
        <h2 class="calendar-heading">Choose a creation date</h2>
        <div class="calendar-toolbar">
          <button class="calendar-nav" id="previous-month" type="button" aria-label="Previous month">Previous</button>
          <h3 id="calendar-month" aria-live="polite"></h3>
          <button class="calendar-nav" id="next-month" type="button" aria-label="Next month">Next</button>
        </div>
        <div class="calendar-grid" aria-hidden="true">
          <span class="weekday">Mon</span><span class="weekday">Tue</span>
          <span class="weekday">Wed</span><span class="weekday">Thu</span>
          <span class="weekday">Fri</span><span class="weekday">Sat</span>
          <span class="weekday">Sun</span>
        </div>
        <div class="calendar-grid" id="calendar-days" role="group" aria-label="Calendar days"></div>
        <p class="calendar-count" id="date-count"></p>
      </aside>
      <section class="panel">
        <div class="metrics">
          <div class="metric">
            <span class="metric-label">Creation date</span>
            <span class="metric-value" id="selected-date">—</span>
          </div>
          <div class="metric">
            <span class="metric-label">Readings</span>
            <span class="metric-value" id="reading-count">—</span>
          </div>
          <div class="metric">
            <span class="metric-label">Average heart rate</span>
            <span class="metric-value" id="average-rate">—</span>
          </div>
          <div class="metric">
            <span class="metric-label">Minimum / maximum</span>
            <span class="metric-value" id="range-rate">—</span>
          </div>
        </div>
        <div class="chart-scroll" id="chart-scroll">
          <canvas id="heart-rate-chart"></canvas>
        </div>
        <p class="tooltip" id="reading-tooltip" role="status">
          Hover over the graph to inspect a reading.
        </p>
        <p class="hint">
          Chart labels use your browser's local time. Hover over the line to
          inspect the EndDate time and heart-rate value.
        </p>
      </section>
    </div>
  </main>
  <script id="heart-rate-data" type="application/json">__HEART_RATE_DATA__</script>
  <script>
    const data = JSON.parse(document.getElementById("heart-rate-data").textContent);
    const calendarDays = document.getElementById("calendar-days");
    const calendarMonth = document.getElementById("calendar-month");
    const previousMonth = document.getElementById("previous-month");
    const nextMonth = document.getElementById("next-month");
    const canvas = document.getElementById("heart-rate-chart");
    const chartScroll = document.getElementById("chart-scroll");
    const tooltip = document.getElementById("reading-tooltip");
    const allDates = Object.keys(data).sort();
    let selectedDate = allDates[0] || "";
    let displayYear = selectedDate ? Number(selectedDate.slice(0, 4)) : new Date().getFullYear();
    let displayMonth = selectedDate ? Number(selectedDate.slice(5, 7)) - 1 : new Date().getMonth();
    let chartState = null;
    const firstMonth = allDates.length
      ? Number(allDates[0].slice(0, 4)) * 12 + Number(allDates[0].slice(5, 7)) - 1
      : displayYear * 12 + displayMonth;
    const lastDate = allDates[allDates.length - 1] || "";
    const lastMonth = lastDate
      ? Number(lastDate.slice(0, 4)) * 12 + Number(lastDate.slice(5, 7)) - 1
      : firstMonth;

    function formatClock(milliseconds) {
      return new Intl.DateTimeFormat(undefined, {
        month: "short", day: "numeric", hour: "2-digit",
        minute: "2-digit", second: "2-digit"
      }).format(new Date(milliseconds));
    }

    function renderCalendar() {
      const monthDate = new Date(displayYear, displayMonth, 1);
      calendarMonth.textContent = new Intl.DateTimeFormat(undefined, {
        month: "long", year: "numeric"
      }).format(monthDate);
      calendarDays.setAttribute("aria-label", `Days in ${calendarMonth.textContent}`);
      calendarDays.replaceChildren();
      const firstDayOffset = (monthDate.getDay() + 6) % 7;
      const daysInMonth = new Date(displayYear, displayMonth + 1, 0).getDate();
      for (let blank = 0; blank < firstDayOffset; blank += 1) {
        const spacer = document.createElement("span");
        spacer.setAttribute("aria-hidden", "true");
        calendarDays.append(spacer);
      }
      for (let day = 1; day <= daysInMonth; day += 1) {
        const date = `${displayYear}-${String(displayMonth + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
        const readingCount = data[date]?.length || 0;
        const button = document.createElement("button");
        button.type = "button";
        button.className = "calendar-day";
        button.textContent = String(day);
        button.disabled = readingCount === 0;
        button.setAttribute(
          "aria-label",
          readingCount
            ? `${date}, ${readingCount.toLocaleString()} readings`
            : `${date}, no readings`
        );
        if (readingCount) {
          button.classList.add("available");
          button.title = `${date} (${readingCount.toLocaleString()} readings)`;
          if (date === selectedDate) {
            button.classList.add("selected");
            button.setAttribute("aria-pressed", "true");
          } else {
            button.setAttribute("aria-pressed", "false");
          }
          button.addEventListener("click", () => {
            selectedDate = date;
            renderCalendar();
            render();
          });
        }
        calendarDays.append(button);
      }
      const monthIndex = displayYear * 12 + displayMonth;
      previousMonth.disabled = monthIndex <= firstMonth;
      nextMonth.disabled = monthIndex >= lastMonth;
      document.getElementById("date-count").textContent =
        `${allDates.length.toLocaleString()} available dates with readings`;
    }

    function render() {
      const points = data[selectedDate] || [];
      document.getElementById("selected-date").textContent = selectedDate || "—";
      document.getElementById("reading-count").textContent =
        points.length ? points.length.toLocaleString() : "—";
      const ctx = canvas.getContext("2d");
      const dpr = window.devicePixelRatio || 1;
      const width = Math.max(chartScroll.clientWidth, 640);
      const height = 440;
      const margin = { top: 24, right: 24, bottom: 56, left: 64 };
      const plotWidth = width - margin.left - margin.right;
      const plotHeight = height - margin.top - margin.bottom;

      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);
      chartState = null;

      if (!points.length) {
        document.getElementById("average-rate").textContent = "—";
        document.getElementById("range-rate").textContent = "—";
        tooltip.textContent = "No readings match this creation date.";
        return;
      }

      let minTime = points[0][0];
      let maxTime = points[0][0];
      let minRate = points[0][1];
      let maxRate = points[0][1];
      let rateSum = 0;
      for (const [time, rate] of points) {
        minTime = Math.min(minTime, time);
        maxTime = Math.max(maxTime, time);
        minRate = Math.min(minRate, rate);
        maxRate = Math.max(maxRate, rate);
        rateSum += rate;
      }
      document.getElementById("average-rate").textContent =
        `${(rateSum / points.length).toFixed(1)} bpm`;
      document.getElementById("range-rate").textContent =
        `${minRate.toFixed(1)} / ${maxRate.toFixed(1)} bpm`;

      const timeRange = Math.max(maxTime - minTime, 1000);
      const rateRange = Math.max(maxRate - minRate, 10);
      const paddedMinRate = minRate - rateRange * 0.1;
      const paddedMaxRate = maxRate + rateRange * 0.1;
      const xForTime = time =>
        margin.left + ((time - minTime) / timeRange) * plotWidth;
      const yForRate = rate =>
        margin.top + ((paddedMaxRate - rate) / (paddedMaxRate - paddedMinRate)) * plotHeight;

      ctx.font = "12px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
      ctx.textBaseline = "middle";
      for (let tick = 0; tick <= 5; tick += 1) {
        const y = margin.top + (plotHeight * tick) / 5;
        const rate = paddedMaxRate - ((paddedMaxRate - paddedMinRate) * tick) / 5;
        ctx.beginPath();
        ctx.strokeStyle = "#e7ebf1";
        ctx.moveTo(margin.left, y);
        ctx.lineTo(width - margin.right, y);
        ctx.stroke();
        ctx.fillStyle = "#5b6678";
        ctx.textAlign = "right";
        ctx.fillText(rate.toFixed(0), margin.left - 10, y);
      }

      for (let tick = 0; tick <= 5; tick += 1) {
        const time = minTime + (timeRange * tick) / 5;
        const x = xForTime(time);
        ctx.beginPath();
        ctx.strokeStyle = "#f0f2f5";
        ctx.moveTo(x, margin.top);
        ctx.lineTo(x, height - margin.bottom);
        ctx.stroke();
        ctx.fillStyle = "#5b6678";
        ctx.textAlign = "center";
        ctx.fillText(formatClock(time), x, height - margin.bottom + 22);
      }

      ctx.beginPath();
      ctx.strokeStyle = "#d32f2f";
      ctx.lineWidth = 1.5;
      for (let index = 0; index < points.length; index += 1) {
        const [time, rate] = points[index];
        const x = xForTime(time);
        const y = yForRate(rate);
        if (index === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      chartState = { points, minTime, timeRange, margin, plotWidth };
      tooltip.textContent = "Hover over the graph to inspect a reading.";
    }

    canvas.addEventListener("pointermove", event => {
      if (!chartState) return;
      const bounds = canvas.getBoundingClientRect();
      const pointerX = event.clientX - bounds.left;
      const position = Math.max(
        0,
        Math.min(1, (pointerX - chartState.margin.left) / chartState.plotWidth)
      );
      const targetTime = chartState.minTime + position * chartState.timeRange;
      const points = chartState.points;
      let low = 0;
      let high = points.length - 1;
      while (low < high) {
        const middle = Math.floor((low + high) / 2);
        if (points[middle][0] < targetTime) low = middle + 1;
        else high = middle;
      }
      const previous = Math.max(0, low - 1);
      const point = Math.abs(points[previous][0] - targetTime) <=
          Math.abs(points[low][0] - targetTime)
        ? points[previous]
        : points[low];
      tooltip.textContent =
        `${formatClock(point[0])} · ${point[1].toFixed(2)} bpm`;
    });

    previousMonth.addEventListener("click", () => {
      if (previousMonth.disabled) return;
      displayMonth -= 1;
      if (displayMonth < 0) {
        displayMonth = 11;
        displayYear -= 1;
      }
      renderCalendar();
    });
    nextMonth.addEventListener("click", () => {
      if (nextMonth.disabled) return;
      displayMonth += 1;
      if (displayMonth > 11) {
        displayMonth = 0;
        displayYear += 1;
      }
      renderCalendar();
    });
    window.addEventListener("resize", render);
    renderCalendar();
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


def load_heart_rate_data(
    values_input: Path,
    times_input: Path,
) -> Dict[str, List[HeartRatePoint]]:
    with values_input.open(encoding="utf-8-sig", newline="") as values_file, \
            times_input.open(encoding="utf-8-sig", newline="") as times_file:
        values_reader = csv.DictReader(values_file)
        times_reader = csv.DictReader(times_file)
        if values_reader.fieldnames is None or times_reader.fieldnames is None:
            raise ValueError("Both input CSVs must have a header row.")
        if not {"SampleID", "creationDate", "HeartRateValue"}.issubset(
            values_reader.fieldnames
        ):
            raise ValueError(
                "Values CSV must contain SampleID, creationDate, HeartRateValue."
            )
        if not {"SampleID", "creationDate", "EndDate"}.issubset(
            times_reader.fieldnames
        ):
            raise ValueError(
                "Time CSV must contain SampleID, creationDate, EndDate."
            )

        report_data: Dict[str, List[HeartRatePoint]] = {}
        sentinel = object()
        expected_sample_id = 1
        for line_number, pair in enumerate(
            zip_longest(values_reader, times_reader, fillvalue=sentinel),
            start=2,
        ):
            values_row, times_row = pair
            if values_row is sentinel or times_row is sentinel:
                raise ValueError("Values and time CSVs have different row counts.")
            if values_row is None or times_row is None:
                raise ValueError(f"CSV line {line_number} is incomplete.")

            sample_id = (values_row.get("SampleID") or "").strip()
            creation_date = (values_row.get("creationDate") or "").strip()
            try:
                if int(sample_id) != expected_sample_id:
                    raise ValueError
                if (times_row.get("SampleID") or "").strip() != sample_id:
                    raise ValueError
                if (times_row.get("creationDate") or "").strip() != creation_date:
                    raise ValueError
                datetime.strptime(creation_date, "%Y-%m-%d")
                heart_rate = float((values_row.get("HeartRateValue") or "").strip())
                if not math.isfinite(heart_rate):
                    raise ValueError
                end_date = (times_row.get("EndDate") or "").strip()
                timestamp = parse_timestamp(end_date)
            except ValueError as error:
                raise ValueError(
                    f"Invalid or mismatched heart-rate data on CSV line {line_number}."
                ) from error

            report_data.setdefault(creation_date, []).append(
                (round(timestamp.timestamp() * 1000), heart_rate)
            )
            expected_sample_id += 1

    for points in report_data.values():
        points.sort(key=lambda point: point[0])
    return report_data


def write_report(
    report_data: Dict[str, List[HeartRatePoint]],
    output_path: Path,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    json_data = json.dumps(report_data, separators=(",", ":"))
    json_data = (
        json_data.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    output_path.write_text(
        HTML_TEMPLATE.replace("__HEART_RATE_DATA__", json_data),
        encoding="utf-8",
    )


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Generate an interactive HTML heart-rate report."
    )
    parser.add_argument(
        "--values-input",
        type=Path,
        default=DEFAULT_VALUES_INPUT,
        help="Normalized heart-rate values CSV",
    )
    parser.add_argument(
        "--times-input",
        type=Path,
        default=DEFAULT_TIMES_INPUT,
        help="Normalized heart-rate end-date CSV",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output HTML report",
    )
    args = parser.parse_args(argv)

    report_data = load_heart_rate_data(args.values_input, args.times_input)
    write_report(report_data, args.output)
    number_of_readings = sum(len(points) for points in report_data.values())
    print(
        f"Wrote {number_of_readings} heart-rate readings across "
        f"{len(report_data)} creation dates to {args.output}"
    )


if __name__ == "__main__":
    main()

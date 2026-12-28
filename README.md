# HealthDataAnalysisETL
Project created to learn ETL workflow

## Sleep zone HTML report

Generate a standalone report from the processed sleep CSV:

```sh
python3 src/visualization/generate_sleep_report.py
```

By default, the script reads
`data/processed/sleep_records_by_creation_date.csv` and creates
`reports/sleep_zone_timeline.html`. Open that HTML file in a browser to choose
a creation date, view color-coded sleep zones by clock time, and see total sleep
duration. Awake time is excluded from total sleep duration.

The report also shows an estimated sleep score out of 100:

- Duration: 50 points, with an 8-hour target and a linear drop to 0 at 4 or
  12 hours.
- Bedtime regularity: 30 points, compared with the circular average bedtime
  from up to the previous 13 nights. The score is full within 15 minutes and
  falls linearly to 0 at a 2-hour difference. The first night has no total
  score because there is no prior bedtime to compare.
- Awakenings: 20 points, split evenly between wake episodes (0 points at 5 or
  more) and total awake time (0 points at 60 minutes or more). Consecutive
  Awake intervals count as one episode.

These are transparent estimates based on the provided weighting, not a
reproduction of Apple's proprietary sleep score formula.

The report embeds a static snapshot of the input CSV; regenerate it after the
CSV changes. To use a CSV export of `dbo.SleepZoneData`, pass its path:

```sh
python3 src/visualization/generate_sleep_report.py \
  --input /path/to/SleepZoneData.csv \
  --output reports/sleep_zone_timeline.html
```

## Heart-rate CSV export

Export Apple Health heart-rate records grouped by the calendar date of
`creationDate`:

```sh
python3 src/extraction/extract_heart_rate_data.py
```

By default, the script reads `data/raw/apple_health_export/eksport.xml` and
writes `data/processed/heart_rate_records_by_creation_date.csv`. Each row is a
day; `startDate` is the earliest reading's start time, and `value_1`, `value_2`,
and subsequent columns contain that day's readings ordered by `startDate`.
The XML is streamed, with temporary SQLite staging so records from the same
calendar day can be grouped without holding the full export in memory.
Because this is a wide format, a day with many readings can produce more
columns than spreadsheet applications support.

To export the same readings' `endDate` timestamps instead of their values:

```sh
python3 src/extraction/extract_heart_rate_end_dates.py
```

This writes `data/processed/heart_rate_end_dates_by_creation_date.csv` with
`endDate_1`, `endDate_2`, and subsequent columns. It keeps the same date
grouping and earliest `startDate` column.

## Importing heart-rate data into SQL Server

The wide CSVs exceed SQL Server's table-column limit, so convert them to
one-row-per-reading files first:

```sh
python3 src/extraction/prepare_heart_rate_sql_import.py
```

This writes `heart_rate_values_long.csv` and `heart_rate_time_long.csv` in
`data/processed`. Copy both files into `/var/opt/mssql/data/` in the SQL Server
container, then run `sql/schema/create_heart_rate_tables.sql` in
`HealtDataDatabase`. It creates and loads `dbo.HeartRateValuesData` and
`dbo.HeartRateTimeData`, linked by unique incremental `SampleID`. The SQL
file stops with an error if either table already exists rather than
overwriting it.

## Heart-rate HTML visualization

After preparing the normalized heart-rate CSVs, generate the interactive
report:

```sh
python3 src/visualization/generate_heart_rate_report.py
```

The report joins the values and time files by `SampleID`, groups readings by
`creationDate`, and plots `HeartRateValue` against `EndDate`. Use the calendar
to click a day with readings; days without readings are disabled. The output is
`reports/heart_rate_timeline.html` and works without a live database connection.

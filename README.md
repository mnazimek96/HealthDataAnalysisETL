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

The report embeds a static snapshot of the input CSV; regenerate it after the
CSV changes. To use a CSV export of `dbo.SleepZoneData`, pass its path:

```sh
python3 src/visualization/generate_sleep_report.py \
  --input /path/to/SleepZoneData.csv \
  --output reports/sleep_zone_timeline.html
```

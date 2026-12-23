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

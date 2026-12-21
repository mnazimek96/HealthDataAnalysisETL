USE [HealtDataDatabase];
GO

IF OBJECT_ID('dbo.SleepData', 'U') IS NOT NULL
    DROP TABLE dbo.SleepData;
    GO

CREATE TABLE dbo.SleepData (
    sampleID INT IDENTITY(1,1) PRIMARY KEY,
    sleep_date DATE NOT NULL,
    record_count INT NOT NULL,
    recorded_interval_minutes DECIMAL(12, 3) NOT NULL,
    source_names NVARCHAR(MAX) NOT NULL,
    devices NVARCHAR(MAX) NULL,
    duration_minutes_HKCategoryValueSleepAnalysisAsleepCore DECIMAL(12, 3) NULL,
    duration_minutes_HKCategoryValueSleepAnalysisAsleepDeep DECIMAL(12, 3) NULL,
    duration_minutes_HKCategoryValueSleepAnalysisAsleepREM DECIMAL(12, 3) NULL,
    duration_minutes_HKCategoryValueSleepAnalysisAsleepUnspecified DECIMAL(12, 3) NULL,
    duration_minutes_HKCategoryValueSleepAnalysisAwake DECIMAL(12, 3) NULL,
    duration_minutes_HKCategoryValueSleepAnalysisInBed DECIMAL(12, 3) NULL,
    sleep_records NVARCHAR(MAX) NOT NULL
);
GO

BULK INSERT dbo.SleepData
FROM '/var/opt/mssql/data/sleep_daily_clean.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    ROWTERMINATOR = '0x0d0a',
    KEEPIDENTITY,
    TABLOCK
);

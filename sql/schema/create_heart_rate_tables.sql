USE [HealtDataDatabase];
GO

IF OBJECT_ID('dbo.HeartRateTimeData', 'U') IS NOT NULL
    DROP TABLE dbo.HeartRateTimeData;
IF OBJECT_ID('dbo.HeartRateValuesData', 'U') IS NOT NULL
    DROP TABLE dbo.HeartRateValuesData;

IF OBJECT_ID('dbo.HeartRateTimeData', 'U') IS NOT NULL
    OR OBJECT_ID('dbo.HeartRateValuesData', 'U') IS NOT NULL
BEGIN
    ;THROW 51000,
        'Heart-rate tables already exist; this script will not overwrite them.',
        1;
END;
GO

CREATE TABLE dbo.HeartRateValuesData (
    SampleID INT NOT NULL PRIMARY KEY,
    creationDate DATE NOT NULL,
    startDate DATETIMEOFFSET(6) NOT NULL,
    ReadingNumber INT NOT NULL,
    HeartRateValue DECIMAL(18, 8) NOT NULL
);
GO

CREATE TABLE dbo.HeartRateTimeData (
    SampleID INT NOT NULL PRIMARY KEY,
    creationDate DATE NOT NULL,
    startDate DATETIMEOFFSET(6) NOT NULL,
    ReadingNumber INT NOT NULL,
    EndDate DATETIMEOFFSET(6) NOT NULL,
    CONSTRAINT FK_HeartRateTimeData_HeartRateValuesData
        FOREIGN KEY (SampleID)
        REFERENCES dbo.HeartRateValuesData (SampleID)
);
GO

BULK INSERT dbo.HeartRateValuesData
FROM '/var/opt/mssql/data/heart_rate_values_long.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    ROWTERMINATOR = '0x0d0a',
    KEEPNULLS,
    TABLOCK
);
GO

BULK INSERT dbo.HeartRateTimeData
FROM '/var/opt/mssql/data/heart_rate_time_long.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    ROWTERMINATOR = '0x0d0a',
    KEEPNULLS,
    TABLOCK
);
GO

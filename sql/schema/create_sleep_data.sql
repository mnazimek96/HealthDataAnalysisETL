USE [HealtDataDatabase];
GO

IF OBJECT_ID('dbo.SleepData', 'U') IS NOT NULL
    DROP TABLE dbo.SleepData;
GO

DECLARE @createTable NVARCHAR(MAX) = N'
CREATE TABLE dbo.SleepData (
    SampleID INT NOT NULL PRIMARY KEY,
    [Date] NVARCHAR(35) NOT NULL';

DECLARE @recordNumber INT = 1;
WHILE @recordNumber <= 50
BEGIN
    SET @createTable +=
        N',
    startDate' + CONVERT(NVARCHAR(10), @recordNumber) + N' NVARCHAR(35) NULL,
    endDate' + CONVERT(NVARCHAR(10), @recordNumber) + N' NVARCHAR(35) NULL,
    value' + CONVERT(NVARCHAR(10), @recordNumber) + N' NVARCHAR(100) NULL';
    SET @recordNumber += 1;
END;

SET @createTable += N'
);';

EXEC sys.sp_executesql @createTable;
GO

BULK INSERT dbo.SleepData
FROM '/var/opt/mssql/data/sleep_records_by_creation_date.csv'
WITH (
    FORMAT = 'CSV',
    FIRSTROW = 2,
    ROWTERMINATOR = '0x0d0a',
    KEEPNULLS,
    TABLOCK
);
GO

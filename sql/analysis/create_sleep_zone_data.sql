USE [HealtDataDatabase];
GO

IF OBJECT_ID('dbo.SleepZoneData', 'U') IS NOT NULL
    DROP TABLE dbo.SleepZoneData;
GO

DECLARE @zones TABLE (
    ZoneNumber INT PRIMARY KEY,
    ZoneSuffix NVARCHAR(20) NOT NULL,
    ValueCode NVARCHAR(100) NOT NULL
);

INSERT INTO @zones (ZoneNumber, ZoneSuffix, ValueCode)
VALUES
    (1, N'Core', N'HKCategoryValueSleepAnalysisAsleepCore'),
    (2, N'Deep', N'HKCategoryValueSleepAnalysisAsleepDeep'),
    (3, N'REM', N'HKCategoryValueSleepAnalysisAsleepREM'),
    (4, N'Unspecified', N'HKCategoryValueSleepAnalysisAsleepUnspecified'),
    (5, N'Awake', N'HKCategoryValueSleepAnalysisAwake');

DECLARE @createSql NVARCHAR(MAX) = N'
CREATE TABLE dbo.SleepZoneData (
    SampleID INT NOT NULL PRIMARY KEY,
    [Date] NVARCHAR(35) NOT NULL';
DECLARE @insertColumns NVARCHAR(MAX) = N'SampleID, [Date]';
DECLARE @selectColumns NVARCHAR(MAX) = N's.SampleID, s.[Date]';
DECLARE @sourceSql NVARCHAR(MAX) = N'
FROM dbo.SleepData AS s';
DECLARE @slotNumber INT = 1;
DECLARE @zoneNumber INT;
DECLARE @slotText NVARCHAR(10);
DECLARE @zoneSuffix NVARCHAR(20);
DECLARE @valueCode NVARCHAR(100);

WHILE @slotNumber <= 50
BEGIN
    SET @slotText = CONVERT(NVARCHAR(10), @slotNumber);
    SET @zoneNumber = 1;

    SET @createSql +=
        N',
    startDate' + @slotText + N' NVARCHAR(35) NULL,
    endDate' + @slotText + N' NVARCHAR(35) NULL';
    SET @insertColumns +=
        N', startDate' + @slotText + N', endDate' + @slotText;
    SET @selectColumns +=
        N',
    s.startDate' + @slotText + N',
    s.endDate' + @slotText;

    WHILE @zoneNumber <= 5
    BEGIN
        SELECT
            @zoneSuffix = ZoneSuffix,
            @valueCode = ValueCode
        FROM @zones
        WHERE ZoneNumber = @zoneNumber;

        SET @createSql +=
            N',
    SleepZone' + @zoneSuffix + N'Time_' + @slotText + N' DECIMAL(12, 3) NULL';
        SET @insertColumns +=
            N', SleepZone' + @zoneSuffix + N'Time_' + @slotText;
        SET @selectColumns +=
            N',
    CASE WHEN s.value' + @slotText + N' = N''' + @valueCode
            + N''' THEN CAST(
        DATEDIFF_BIG(SECOND, dt' + @slotText + N'.StartTime, dt'
            + @slotText + N'.EndTime) / 60.0
        AS DECIMAL(12, 3)
    ) END';

        SET @zoneNumber += 1;
    END;

    SET @createSql +=
        N',
    SleepZone_' + @slotText + N' NVARCHAR(20) NULL';
    SET @insertColumns += N', SleepZone_' + @slotText;
    SET @selectColumns += N',
    CASE s.value' + @slotText;

    SET @zoneNumber = 1;
    WHILE @zoneNumber <= 5
    BEGIN
        SELECT
            @zoneSuffix = ZoneSuffix,
            @valueCode = ValueCode
        FROM @zones
        WHERE ZoneNumber = @zoneNumber;

        SET @selectColumns +=
            N'
        WHEN N''' + @valueCode + N''' THEN N''' + @zoneSuffix + N'''';
        SET @zoneNumber += 1;
    END;

    SET @selectColumns += N'
    END';

    SET @sourceSql +=
        N'
CROSS APPLY (VALUES (
    TRY_CONVERT(datetimeoffset(0),
        STUFF(LEFT(s.startDate' + @slotText
            + N', 19), 11, 1, ''T'')
            + SUBSTRING(s.startDate' + @slotText
            + N', 21, 3) + '':'' + RIGHT(s.startDate' + @slotText
            + N', 2), 127),
    TRY_CONVERT(datetimeoffset(0),
        STUFF(LEFT(s.endDate' + @slotText
            + N', 19), 11, 1, ''T'')
            + SUBSTRING(s.endDate' + @slotText
            + N', 21, 3) + '':'' + RIGHT(s.endDate' + @slotText
            + N', 2), 127)
)) AS dt' + @slotText + N'(StartTime, EndTime)';

    SET @slotNumber += 1;
END;

SET @createSql += N',
    CONSTRAINT FK_SleepZoneData_SleepData
        FOREIGN KEY (SampleID) REFERENCES dbo.SleepData(SampleID)
);';

EXEC sys.sp_executesql @createSql;

DECLARE @insertSql NVARCHAR(MAX) =
    N'INSERT INTO dbo.SleepZoneData (' + @insertColumns + N')
SELECT ' + @selectColumns + @sourceSql + N';';

EXEC sys.sp_executesql @insertSql;
GO

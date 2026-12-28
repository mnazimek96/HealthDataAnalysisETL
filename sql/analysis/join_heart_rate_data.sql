USE [HealtDataDatabase];
GO

SELECT
    values_data.SampleID,
    values_data.creationDate,
    values_data.startDate,
    values_data.ReadingNumber,
    values_data.HeartRateValue,
    time_data.EndDate
FROM dbo.HeartRateValuesData AS values_data
INNER JOIN dbo.HeartRateTimeData AS time_data
    ON time_data.SampleID = values_data.SampleID
ORDER BY
    values_data.SampleID;
GO

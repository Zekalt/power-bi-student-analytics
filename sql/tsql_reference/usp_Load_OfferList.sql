-- Cleans one staged offer export and replaces the offer table with it.
-- The offer export is the full list for its date range, so each new export replaces
-- the table instead of being added to it.
-- The loader has already checked the columns, skipped repeat files, written the
-- rows to stg.OfferList and opened the etl.LoadLog row.
-- Reference only: not run in this repository (src/warehouse.py does the same in SQLite).

CREATE OR ALTER PROCEDURE etl.usp_Load_OfferList
    @LoadId INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @TestPrefix NVARCHAR(10) = N'TEST', @read INT, @loaded INT, @rejected INT;

    SELECT  s.RowNo,
            UPPER(LTRIM(RTRIM(ISNULL(s.StudentID, N''))))  AS StudentId,
            TRY_CAST(LTRIM(RTRIM(s.OfferRowID)) AS INT)    AS OfferRowId,
            UPPER(LTRIM(RTRIM(s.OfferID)))                 AS OfferId,
            UPPER(LTRIM(RTRIM(s.CourseCode)))              AS CourseCode,
            TRY_CONVERT(DATE, LTRIM(RTRIM(s.StartDate)), 103) AS StartDate,   -- style 103 = dd/mm/yyyy
            TRY_CONVERT(DATE, LTRIM(RTRIM(s.EndDate)), 103)   AS EndDate,
            LTRIM(RTRIM(s.OfferStatus))                    AS OfferStatus,
            s.OfferRowID AS RawOfferRowID, s.StudentID AS RawStudentID,
            s.StartDate AS RawStartDate, s.EndDate AS RawEndDate,
            CAST(NULL AS NVARCHAR(200))                    AS Reason,
            CAST(NULL AS INT)                              AS Rn
    INTO    #rows
    FROM    stg.OfferList s
    WHERE   s.LoadId = @LoadId;

    UPDATE #rows SET Reason =
        CASE WHEN StudentId = N''      THEN N'missing ID'
             WHEN OfferRowId IS NULL   THEN N'offer row ID is not a number'
             WHEN StartDate IS NULL    THEN N'start date is not a valid dd/mm/yyyy date'
             WHEN EndDate IS NULL      THEN N'end date is not a valid dd/mm/yyyy date'
        END;

    -- first occurrence wins when the export repeats a row
    WITH k AS (SELECT Rn, ROW_NUMBER() OVER (PARTITION BY OfferRowId ORDER BY RowNo) AS n FROM #rows)
    UPDATE k SET Rn = n;

    BEGIN TRANSACTION;

        INSERT INTO etl.RejectedRows (LoadId, RowNo, Reason, RowData)
        SELECT @LoadId, RowNo, Reason,
               (SELECT RawOfferRowID AS OfferRowID, RawStudentID AS StudentID,
                       RawStartDate AS StartDate, RawEndDate AS EndDate FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
        FROM   #rows
        WHERE  Reason IS NOT NULL;

        DELETE FROM model.FactOffer;

        INSERT INTO model.FactOffer (OfferRowId, OfferId, StudentId, CourseCode, StartDate, EndDate,
                                     OfferStatus, LoadId)
        SELECT OfferRowId, OfferId, StudentId, CourseCode, StartDate, EndDate, OfferStatus, @LoadId
        FROM   #rows
        WHERE  Reason IS NULL AND Rn = 1 AND StudentId NOT LIKE @TestPrefix + N'%';

        SET @loaded = @@ROWCOUNT;
        SELECT @read = COUNT(*), @rejected = COUNT(Reason) FROM #rows;

        UPDATE etl.LoadLog
        SET    RowsRead = @read, RowsLoaded = @loaded, RowsRejected = @rejected,
               RowsIgnored = @read - @loaded - @rejected
        WHERE  LoadId = @LoadId;

    COMMIT;
END;

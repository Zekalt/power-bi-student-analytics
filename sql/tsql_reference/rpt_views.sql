-- The views Power BI reads. Reference only: not run in this repository;
-- the SQLite versions in sql/schema_sqlite.sql are tested against src/metrics.py.

CREATE OR ALTER VIEW rpt.vw_Offer AS
SELECT o.*,
       CASE WHEN o.StartDate <= s.AsOfDate AND s.AsOfDate <= o.EndDate THEN 'current'
            WHEN o.EndDate < s.AsOfDate THEN 'past' ELSE 'future' END AS Segment
FROM model.FactOffer o
CROSS JOIN etl.ReportSettings s;
GO

-- one row per offer: current beats past beats future, then the latest start date
CREATE OR ALTER VIEW rpt.vw_OfferDeduped AS
SELECT OfferRowId, OfferId, StudentId, CourseCode, StartDate, EndDate, OfferStatus, Segment
FROM (SELECT *, ROW_NUMBER() OVER (
                    PARTITION BY OfferId
                    ORDER BY CASE Segment WHEN 'current' THEN 0 WHEN 'past' THEN 1 ELSE 2 END,
                             StartDate DESC, OfferRowId) AS Rn
      FROM rpt.vw_Offer) x
WHERE Rn = 1;
GO

-- agent pass rate with the reliability rule: at least 10 graded results AND 3 students
CREATE OR ALTER VIEW rpt.vw_AgentScore AS
WITH a AS (SELECT st.AgentId,
                  COUNT(*) AS Graded,
                  SUM(CASE WHEN r.Grade IN ('HD', 'D', 'C', 'P') THEN 1 ELSE 0 END) AS PassedResults,
                  COUNT(DISTINCT r.StudentId) AS Students
           FROM model.FactSubjectResult r
           JOIN model.DimStudent st ON st.StudentId = r.StudentId
           GROUP BY st.AgentId)
SELECT AgentId, Graded, PassedResults, Students,
       1.0 * PassedResults / Graded AS PassRate,
       CAST(CASE WHEN Graded >= 10 AND Students >= 3 THEN 1 ELSE 0 END AS BIT) AS Reliable,
       CASE WHEN NOT (Graded >= 10 AND Students >= 3) THEN 'Insufficient data'
            WHEN 1.0 * PassedResults / Graded < 0.70 THEN 'Red'
            WHEN 1.0 * PassedResults / Graded < 0.85 THEN 'Amber'
            ELSE 'Green' END AS RAG
FROM a;
GO

-- Power BI's SQL login: read the views, nothing else
-- GRANT SELECT ON SCHEMA::rpt TO powerbi_reader;

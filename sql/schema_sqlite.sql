-- Demo warehouse (SQLite). Same layers as the SQL Server design in tsql_reference/:
--   stg_   student-system exports exactly as they arrived, all text
--   dim_ / fact_   cleaned model
--   vw_    the only objects Power BI reads; the business rules live here
--   load_log, rejected_rows   what happened to every file and every bad row
-- Dates arrive as dd/mm/yyyy text and are stored as ISO yyyy-mm-dd.

-- ---------------------------------------------------------------- load control
CREATE TABLE IF NOT EXISTS load_log (
    LoadId        INTEGER PRIMARY KEY AUTOINCREMENT,
    FileName      TEXT NOT NULL,
    FileHash      TEXT NOT NULL,
    ExportType    TEXT,
    Status        TEXT NOT NULL,     -- LOADED / SKIPPED / FAILED
    RowsRead      INTEGER,
    RowsLoaded    INTEGER,
    RowsIgnored   INTEGER,           -- test accounts and repeated rows
    RowsRejected  INTEGER,
    Message       TEXT,
    LoadedAt      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rejected_rows (
    LoadId   INTEGER NOT NULL,
    RowNo    INTEGER NOT NULL,
    Reason   TEXT NOT NULL,
    RowData  TEXT NOT NULL
);

-- the date the report is "as at"; in production this is the refresh date
CREATE TABLE IF NOT EXISTS report_settings (
    AsOfDate  TEXT NOT NULL
);

-- ---------------------------------------------------------------- staging (raw text)
CREATE TABLE IF NOT EXISTS stg_agent_list (
    LoadId INTEGER NOT NULL, RowNo INTEGER NOT NULL,
    AgentID TEXT, AgentName TEXT
);
CREATE TABLE IF NOT EXISTS stg_student_list (
    LoadId INTEGER NOT NULL, RowNo INTEGER NOT NULL,
    StudentID TEXT, AgentID TEXT, Nationality TEXT, Gender TEXT, DateOfBirth TEXT
);
CREATE TABLE IF NOT EXISTS stg_offer_list (
    LoadId INTEGER NOT NULL, RowNo INTEGER NOT NULL,
    OfferRowID TEXT, OfferID TEXT, StudentID TEXT, CourseCode TEXT, StartDate TEXT, EndDate TEXT, OfferStatus TEXT, Stage TEXT
);
CREATE TABLE IF NOT EXISTS stg_coe_list (
    LoadId INTEGER NOT NULL, RowNo INTEGER NOT NULL,
    CoeID TEXT, StudentID TEXT, CourseCode TEXT, CoeStatus TEXT, Commenced TEXT, EndDate TEXT, Location TEXT, RiskLevel TEXT
);
CREATE TABLE IF NOT EXISTS stg_subject_results (
    LoadId INTEGER NOT NULL, RowNo INTEGER NOT NULL,
    StudentID TEXT, UnitCode TEXT, StudyPeriod TEXT, Grade TEXT
);

-- ---------------------------------------------------------------- model
CREATE TABLE IF NOT EXISTS dim_agent (
    AgentId    TEXT PRIMARY KEY,
    AgentName  TEXT,
    LoadId     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_student (
    StudentId    TEXT PRIMARY KEY,
    AgentId      TEXT,
    Nationality  TEXT,
    Gender       TEXT,
    BirthDate    TEXT,
    LoadId       INTEGER NOT NULL
);

-- grain: one row per offer ROW; a package offer has several rows under one OfferId
CREATE TABLE IF NOT EXISTS fact_offer (
    OfferRowId   INTEGER PRIMARY KEY,
    OfferId      TEXT NOT NULL,
    StudentId    TEXT NOT NULL,
    CourseCode   TEXT NOT NULL,
    StartDate    TEXT NOT NULL,
    EndDate      TEXT NOT NULL,
    OfferStatus  TEXT,
    Stage        TEXT NOT NULL,
    LoadId       INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_coe (
    CoeId       TEXT PRIMARY KEY,
    StudentId   TEXT NOT NULL,
    CourseCode  TEXT NOT NULL,
    CoeStatus   TEXT NOT NULL,
    Commenced   INTEGER NOT NULL,     -- 1 / 0
    EndDate     TEXT NOT NULL,
    Location    TEXT NOT NULL,
    RiskLevel   TEXT NOT NULL,
    LoadId      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_subject_result (
    Seq          INTEGER PRIMARY KEY AUTOINCREMENT,   -- keeps the export's row order
    StudentId    TEXT NOT NULL,
    SubjectCode  TEXT NOT NULL,
    Term         TEXT NOT NULL,
    Grade        TEXT NOT NULL,
    LoadId       INTEGER NOT NULL,
    UNIQUE (StudentId, SubjectCode, Term)
);

-- ---------------------------------------------------------------- views for Power BI
CREATE VIEW IF NOT EXISTS vw_student AS
SELECT StudentId, AgentId, Nationality, Gender, BirthDate FROM dim_student;

CREATE VIEW IF NOT EXISTS vw_agent AS
SELECT AgentId, AgentName FROM dim_agent;

CREATE VIEW IF NOT EXISTS vw_coe AS
SELECT CoeId, StudentId, CourseCode, CoeStatus, Commenced, EndDate, Location, RiskLevel FROM fact_coe;

CREATE VIEW IF NOT EXISTS vw_subject_result AS
SELECT Seq, StudentId, SubjectCode, Term, Grade,
       CASE WHEN Grade IN ('HD', 'D', 'C', 'P') THEN 1 ELSE 0 END AS Passed
FROM fact_subject_result;

-- each offer row compared with the as-at date
CREATE VIEW IF NOT EXISTS vw_offer AS
SELECT o.*,
       CASE WHEN o.StartDate <= s.AsOfDate AND s.AsOfDate <= o.EndDate THEN 'current'
            WHEN o.EndDate < s.AsOfDate THEN 'past' ELSE 'future' END AS Segment
FROM fact_offer o CROSS JOIN report_settings s;

-- one row per offer: current beats past beats future, then the latest start date
CREATE VIEW IF NOT EXISTS vw_offer_deduped AS
SELECT OfferRowId, OfferId, StudentId, CourseCode, StartDate, EndDate, OfferStatus, Segment
FROM (SELECT *, ROW_NUMBER() OVER (
                    PARTITION BY OfferId
                    ORDER BY CASE Segment WHEN 'current' THEN 0 WHEN 'past' THEN 1 ELSE 2 END,
                             StartDate DESC, OfferRowId) AS Rn
      FROM vw_offer)
WHERE Rn = 1;

-- the cancelled share next to real attrition (students who started and then left)
CREATE VIEW IF NOT EXISTS vw_attrition AS
SELECT COUNT(*) AS CoEs,
       SUM(CoeStatus = 'Cancelled') AS Cancelled,
       SUM(Commenced) AS Commenced,
       SUM(Commenced AND CoeStatus = 'Cancelled') AS LeftAfterStart,
       1.0 * SUM(CoeStatus = 'Cancelled') / COUNT(*) AS CancelledShare,
       1.0 * SUM(Commenced AND CoeStatus = 'Cancelled') / SUM(Commenced) AS TrueAttrition,
       1.0 * (SUM(CoeStatus = 'Cancelled') - SUM(Commenced AND CoeStatus = 'Cancelled'))
           / SUM(CoeStatus = 'Cancelled') AS CancelledNeverCommencedShare
FROM fact_coe;

-- agent pass rate with the reliability rule: at least 10 graded results AND 3 students
CREATE VIEW IF NOT EXISTS vw_agent_score AS
WITH a AS (SELECT st.AgentId, COUNT(*) AS Graded, SUM(r.Passed) AS PassedResults,
                  COUNT(DISTINCT r.StudentId) AS Students
           FROM vw_subject_result r JOIN dim_student st ON st.StudentId = r.StudentId
           GROUP BY st.AgentId)
SELECT AgentId, Graded, PassedResults, Students,
       1.0 * PassedResults / Graded AS PassRate,
       CASE WHEN Graded >= 10 AND Students >= 3 THEN 1 ELSE 0 END AS Reliable,
       CASE WHEN NOT (Graded >= 10 AND Students >= 3) THEN 'Insufficient data'
            WHEN 1.0 * PassedResults / Graded < 0.70 THEN 'Red'
            WHEN 1.0 * PassedResults / Graded < 0.85 THEN 'Amber'
            ELSE 'Green' END AS RAG
FROM a;

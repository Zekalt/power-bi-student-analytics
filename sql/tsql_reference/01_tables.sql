-- SQL Server version of the warehouse layers. Reference only: this file has not
-- been run in this repository; sql/schema_sqlite.sql is what the demo and tests use.

CREATE SCHEMA stg;
GO
CREATE SCHEMA model;
GO
CREATE SCHEMA rpt;     -- views for Power BI; the report's SQL login can read only this schema
GO
CREATE SCHEMA etl;
GO

CREATE TABLE etl.LoadLog (
    LoadId        INT IDENTITY PRIMARY KEY,
    FileName      NVARCHAR(260) NOT NULL,
    FileHash      CHAR(64)      NOT NULL,
    ExportType    NVARCHAR(50)  NULL,
    Status        VARCHAR(10)   NOT NULL,       -- LOADED / SKIPPED / FAILED
    RowsRead      INT NULL,
    RowsLoaded    INT NULL,
    RowsIgnored   INT NULL,
    RowsRejected  INT NULL,
    Message       NVARCHAR(4000) NULL,
    LoadedAt      DATETIME2(0)  NOT NULL DEFAULT SYSDATETIME()
);

CREATE TABLE etl.RejectedRows (
    LoadId   INT NOT NULL REFERENCES etl.LoadLog (LoadId),
    RowNo    INT NOT NULL,
    Reason   NVARCHAR(200) NOT NULL,
    RowData  NVARCHAR(MAX) NOT NULL              -- the raw row as JSON
);

CREATE TABLE etl.ReportSettings (
    AsOfDate DATE NOT NULL                       -- set to the refresh date by the load job
);

-- staging: the export as it arrived, everything as text
CREATE TABLE stg.OfferList (
    LoadId       INT NOT NULL,
    RowNo        INT NOT NULL,
    OfferRowID   NVARCHAR(50)  NULL,
    OfferID      NVARCHAR(50)  NULL,
    StudentID    NVARCHAR(50)  NULL,
    CourseCode   NVARCHAR(50)  NULL,
    StartDate    NVARCHAR(50)  NULL,             -- dd/mm/yyyy
    EndDate      NVARCHAR(50)  NULL,
    OfferStatus  NVARCHAR(100) NULL
);
-- stg.AgentList, stg.StudentList, stg.CoeList and stg.SubjectResults follow the same pattern

CREATE TABLE model.DimAgent (
    AgentId    NVARCHAR(20) PRIMARY KEY,
    AgentName  NVARCHAR(200) NULL,
    LoadId     INT NOT NULL
);

CREATE TABLE model.DimStudent (
    StudentId    NVARCHAR(20) PRIMARY KEY,
    AgentId      NVARCHAR(20) NULL,
    Nationality  NVARCHAR(100) NULL,
    Gender       NVARCHAR(10) NULL,
    BirthDate    DATE NULL,
    LoadId       INT NOT NULL
);

-- grain: one row per offer ROW; a package offer has several rows under one OfferId
CREATE TABLE model.FactOffer (
    OfferRowId   INT PRIMARY KEY,
    OfferId      NVARCHAR(20) NOT NULL,
    StudentId    NVARCHAR(20) NOT NULL,
    CourseCode   NVARCHAR(20) NOT NULL,
    StartDate    DATE NOT NULL,
    EndDate      DATE NOT NULL,
    OfferStatus  NVARCHAR(100) NULL,
    LoadId       INT NOT NULL
);
CREATE INDEX IX_FactOffer_OfferId ON model.FactOffer (OfferId);

CREATE TABLE model.FactCoe (
    CoeId       NVARCHAR(20) PRIMARY KEY,
    StudentId   NVARCHAR(20) NOT NULL,
    CourseCode  NVARCHAR(20) NOT NULL,
    CoeStatus   NVARCHAR(50) NOT NULL,
    Commenced   BIT NOT NULL,
    LoadId      INT NOT NULL
);

CREATE TABLE model.FactSubjectResult (
    Seq          INT IDENTITY PRIMARY KEY,
    StudentId    NVARCHAR(20) NOT NULL,
    SubjectCode  NVARCHAR(20) NOT NULL,
    Term         NVARCHAR(10) NOT NULL,
    Grade        NVARCHAR(10) NOT NULL,
    LoadId       INT NOT NULL,
    CONSTRAINT UQ_FactSubjectResult UNIQUE (StudentId, SubjectCode, Term)
);

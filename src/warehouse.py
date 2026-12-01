"""Loads the demo warehouse from the student-system exports in the inbox.

Each export goes through the same steps as in the SQL Server design
(sql/tsql_reference/): check the columns, skip a file that was already loaded,
copy it as text into staging, then let SQL clean it and write the model. Bad rows
are kept in rejected_rows with a reason, and every file gets a line in load_log.
The load steps stand in for the stored procedures.

How an export replaces what is already there depends on what the export holds:
  upsert    lists (agents, students): rows in the file replace the same keys
  snapshot  offer and CoE lists: each export is the full list, so it replaces the table
  term      subject results: the trimesters in the file are replaced
"""

import csv
import hashlib
import sqlite3
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "sql" / "schema_sqlite.sql"
TEST_ACCOUNT_PREFIX = "TEST"
AS_OF = date(2026, 10, 22)   # the report's "data as of" date in the demo


def iso(col):
    """dd/mm/yyyy text -> yyyy-mm-dd. Day first: reading it month first silently moves rows."""
    c = f"TRIM({col})"
    return f"(substr({c}, 7, 4) || '-' || substr({c}, 4, 2) || '-' || substr({c}, 1, 2))"


def bad_date(col):
    return (f"NOT (TRIM(COALESCE({col}, '')) GLOB '[0-3][0-9]/[01][0-9]/[0-9][0-9][0-9][0-9]' "
            f"AND date({iso(col)}) = {iso(col)})")


def code(col):
    return f"UPPER(TRIM({col}))"


MISSING_ID = ("Sid = ''", "missing ID")

EXPORTS = {
    "agent_list": {
        "columns": {"Agent ID": "AgentID", "Agent Name": "AgentName"},
        "id": "AgentID", "key": "Sid", "target": "dim_agent", "mode": "upsert", "pk": "AgentId",
        "checks": [MISSING_ID],
        "insert": "INSERT INTO dim_agent (AgentId, AgentName, LoadId) SELECT Sid, TRIM(AgentName), :load",
    },
    "student_list": {
        "columns": {"Student ID": "StudentID", "Agent ID": "AgentID", "Nationality": "Nationality",
                    "Gender": "Gender", "Date of Birth": "DateOfBirth"},
        "id": "StudentID", "key": "Sid", "target": "dim_student", "mode": "upsert", "pk": "StudentId",
        "checks": [MISSING_ID, (bad_date("DateOfBirth"), "date of birth is not a valid dd/mm/yyyy date")],
        "insert": f"""INSERT INTO dim_student (StudentId, AgentId, Nationality, Gender, BirthDate, LoadId)
                      SELECT Sid, {code('AgentID')}, TRIM(Nationality), {code('Gender')}, {iso('DateOfBirth')}, :load""",
    },
    "offer_list": {
        "columns": {"Offer Row ID": "OfferRowID", "Offer ID": "OfferID", "Student ID": "StudentID",
                    "Course Code": "CourseCode", "Start Date": "StartDate", "End Date": "EndDate",
                    "Offer Status": "OfferStatus", "Stage": "Stage"},
        "id": "StudentID", "key": "TRIM(OfferRowID)", "target": "fact_offer", "mode": "snapshot",
        "checks": [MISSING_ID, ("TRIM(COALESCE(OfferRowID, '')) NOT GLOB '[0-9]*'", "offer row ID is not a number"),
                   (bad_date("StartDate"), "start date is not a valid dd/mm/yyyy date"),
                   (bad_date("EndDate"), "end date is not a valid dd/mm/yyyy date")],
        "insert": f"""INSERT INTO fact_offer (OfferRowId, OfferId, StudentId, CourseCode, StartDate, EndDate,
                                              OfferStatus, Stage, LoadId)
                      SELECT CAST(TRIM(OfferRowID) AS INTEGER), {code('OfferID')}, Sid, {code('CourseCode')},
                             {iso('StartDate')}, {iso('EndDate')}, TRIM(OfferStatus), TRIM(Stage), :load""",
    },
    "coe_list": {
        "columns": {"CoE ID": "CoeID", "Student ID": "StudentID", "Course Code": "CourseCode",
                    "CoE Status": "CoeStatus", "Commenced": "Commenced", "End Date": "EndDate",
                    "Location": "Location", "Risk Level": "RiskLevel"},
        "id": "StudentID", "key": "UPPER(TRIM(CoeID))", "target": "fact_coe", "mode": "snapshot",
        "checks": [MISSING_ID, ("TRIM(COALESCE(CoeStatus, '')) = ''", "missing CoE status"),
                   ("UPPER(TRIM(COALESCE(Commenced, ''))) NOT IN ('YES', 'NO')", "commenced is not Yes or No"),
                   (bad_date("EndDate"), "end date is not a valid dd/mm/yyyy date")],
        "insert": f"""INSERT INTO fact_coe (CoeId, StudentId, CourseCode, CoeStatus, Commenced, EndDate, Location, RiskLevel, LoadId)
                      SELECT {code('CoeID')}, Sid, {code('CourseCode')}, TRIM(CoeStatus),
                             UPPER(TRIM(Commenced)) = 'YES', {iso('EndDate')}, TRIM(Location), TRIM(RiskLevel), :load""",
    },
    "subject_results": {
        "columns": {"Student ID": "StudentID", "Unit Code": "UnitCode", "Study Period": "StudyPeriod",
                    "Grade": "Grade"},
        "id": "StudentID", "key": "Sid, UPPER(TRIM(UnitCode)), TRIM(StudyPeriod)", "target": "fact_subject_result",
        "mode": "term",
        "checks": [MISSING_ID, ("TRIM(COALESCE(UnitCode, '')) = ''", "missing unit code"),
                   ("TRIM(StudyPeriod) NOT GLOB 'T[1-3] [0-9][0-9][0-9][0-9]'", "unknown study period"),
                   ("TRIM(COALESCE(Grade, '')) = ''", "missing grade")],
        "insert": f"""INSERT INTO fact_subject_result (StudentId, SubjectCode, Term, Grade, LoadId)
                      SELECT Sid, {code('UnitCode')}, TRIM(StudyPeriod), {code('Grade')}, :load""",
    },
}


def connect(path=":memory:", as_of=AS_OF):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    with conn:
        conn.execute("DELETE FROM report_settings")
        conn.execute("INSERT INTO report_settings (AsOfDate) VALUES (?)", (as_of.isoformat(),))
    return conn


def export_type(path):
    name = Path(path).stem
    return next((k for k in EXPORTS if name.startswith(k)), None)


def _log(conn, path, digest, kind, status, message="", rows_read=None):
    cur = conn.execute(
        "INSERT INTO load_log (FileName, FileHash, ExportType, Status, RowsRead, Message, LoadedAt) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (Path(path).name, digest, kind, status, rows_read, message, datetime.now().isoformat(timespec="seconds")))
    return cur.lastrowid


def _result(conn, load_id):
    return dict(conn.execute("SELECT * FROM load_log WHERE LoadId = ?", (load_id,)).fetchone())


def load_export(conn, path):
    """Load one export file. Returns its load_log row as a dict."""
    path = Path(path)
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    kind = export_type(path)

    if kind is None:
        return _result(conn, _log(conn, path, digest, None, "FAILED", "unknown export type"))
    if conn.execute("SELECT 1 FROM load_log WHERE FileHash = ? AND Status = 'LOADED'", (digest,)).fetchone():
        return _result(conn, _log(conn, path, digest, kind, "SKIPPED", "same file already loaded"))

    spec = EXPORTS[kind]
    rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
    header = list(rows[0]) if rows else []
    missing = [c for c in spec["columns"] if c not in header]
    if missing:
        return _result(conn, _log(conn, path, digest, kind, "FAILED",
                                  "missing columns: " + ", ".join(missing), len(rows)))

    stg, cols, target = f"stg_{kind}", list(spec["columns"].values()), spec["target"]
    with conn:  # one transaction: the model changes completely or not at all
        load = _log(conn, path, digest, kind, "LOADED", rows_read=len(rows))
        conn.executemany(
            f"INSERT INTO {stg} (LoadId, RowNo, {', '.join(cols)}) VALUES (?, ?, {', '.join('?' * len(cols))})",
            [(load, i, *(r[h] for h in spec["columns"])) for i, r in enumerate(rows, start=1)])

        bad = " OR ".join(f"({c})" for c, _ in spec["checks"])
        reason = "CASE " + " ".join(f"WHEN {c} THEN '{r}'" for c, r in spec["checks"]) + " END"
        ranked = f"""WITH s AS (SELECT *, UPPER(TRIM(COALESCE({spec['id']}, ''))) AS Sid
                                FROM {stg} WHERE LoadId = :load),
                          k AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY {spec['key']} ORDER BY RowNo) AS Rn
                                FROM s)"""
        good = (f"{ranked}, good AS (SELECT * FROM k WHERE Rn = 1 AND NOT ({bad}) "
                f"AND Sid NOT LIKE '{TEST_ACCOUNT_PREFIX}%')")

        conn.execute(f"""INSERT INTO rejected_rows (LoadId, RowNo, Reason, RowData)
                         {ranked} SELECT :load, RowNo, {reason},
                                         json_object({', '.join(f"'{c}', {c}" for c in cols)})
                         FROM k WHERE {bad}""", {"load": load})
        if spec["mode"] == "snapshot":
            conn.execute(f"DELETE FROM {target}")
        elif spec["mode"] == "term":
            conn.execute(f"{good} DELETE FROM {target} WHERE Term IN (SELECT DISTINCT TRIM(StudyPeriod) FROM good)",
                         {"load": load})
        else:
            conn.execute(f"{good} DELETE FROM {target} WHERE {spec['pk']} IN (SELECT Sid FROM good)", {"load": load})
        conn.execute(f"{good} {spec['insert']} FROM good ORDER BY RowNo", {"load": load})

        loaded = conn.execute(f"SELECT COUNT(*) FROM {target} WHERE LoadId = ?", (load,)).fetchone()[0]
        rejected = conn.execute("SELECT COUNT(*) FROM rejected_rows WHERE LoadId = ?", (load,)).fetchone()[0]
        conn.execute("UPDATE load_log SET RowsLoaded = ?, RowsRejected = ?, RowsIgnored = ? WHERE LoadId = ?",
                     (loaded, rejected, len(rows) - loaded - rejected, load))
    return _result(conn, load)


def load_inbox(conn, folder):
    return [load_export(conn, p) for p in sorted(Path(folder).glob("*.csv"))]


def build(path=":memory:", data=ROOT / "sample-data"):
    conn = connect(path)
    load_inbox(conn, Path(data) / "inbox")
    return conn


def read_model(conn):
    """What Power BI sees: the vw_ views, in the shape metrics.py and the pages use."""
    def rows(sql, dates=(), flags=()):
        out = []
        for r in conn.execute(sql):
            d = dict(r)
            for c in dates:
                d[c] = date.fromisoformat(d[c])
            for c in flags:
                d[c] = bool(d[c])
            out.append(d)
        return out
    return {
        "dim_agent": rows("SELECT AgentId, AgentName FROM vw_agent ORDER BY AgentId"),
        "dim_student": rows("SELECT StudentId, AgentId, Nationality, Gender, BirthDate FROM vw_student "
                            "ORDER BY StudentId", dates=("BirthDate",)),
        "fact_offer": rows("SELECT OfferRowId, OfferId, StudentId, CourseCode, StartDate, EndDate, OfferStatus, Stage "
                           "FROM vw_offer ORDER BY OfferRowId", dates=("StartDate", "EndDate")),
        "fact_coe": rows("SELECT CoeId, StudentId, CourseCode, CoeStatus, Commenced, EndDate, Location, RiskLevel FROM vw_coe ORDER BY CoeId",
                         dates=("EndDate",), flags=("Commenced",)),
        "fact_subject_result": rows("SELECT StudentId, SubjectCode, Term, Grade FROM vw_subject_result "
                                    "ORDER BY Seq"),
    }


def summary(conn):
    return {"log": [dict(r) for r in conn.execute(
                "SELECT FileName, Status, RowsRead, RowsLoaded, RowsIgnored, RowsRejected, Message FROM load_log")],
            "rejected": [dict(r) for r in conn.execute("SELECT LoadId, RowNo, Reason, RowData FROM rejected_rows")]}

import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import metrics as m  # noqa: E402
import warehouse as w  # noqa: E402
from generate_data import generate  # noqa: E402

INBOX = ROOT / "sample-data" / "inbox"


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


class WarehouseTests(unittest.TestCase):

    def setUp(self):
        self.conn = w.build()
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp)

    def rewrite(self, source, name, edit=None, drop_column=None):
        with (INBOX / source).open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        if edit:
            edit(rows)
        cols = [c for c in rows[0] if c != drop_column]
        path = self.tmp / name
        with path.open("w", encoding="utf-8", newline="") as f:
            out = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            out.writeheader()
            out.writerows(rows)
        return path

    def test_views_give_back_exactly_the_generated_data(self):
        self.assertEqual(w.read_model(self.conn), generate())

    def test_warehouse_coe_locations_cover_every_record(self):
        total = count(self.conn, "fact_coe")
        located = self.conn.execute("SELECT COUNT(*) FROM fact_coe WHERE Location IN ('Onshore', 'Offshore')").fetchone()[0]
        self.assertEqual(located, total)

    def test_loading_the_same_files_again_changes_nothing(self):
        tables = ("dim_agent", "dim_student", "fact_offer", "fact_coe", "fact_subject_result")
        before = {t: count(self.conn, t) for t in tables}
        self.assertEqual({r["Status"] for r in w.load_inbox(self.conn, INBOX)}, {"SKIPPED"})
        self.assertEqual({t: count(self.conn, t) for t in tables}, before)

    def test_file_with_a_missing_column_is_refused_and_nothing_changes(self):
        before = count(self.conn, "fact_offer")
        r = w.load_export(self.conn, self.rewrite("offer_list.csv", "offer_list_bad.csv", drop_column="End Date"))
        self.assertEqual(r["Status"], "FAILED")
        self.assertIn("End Date", r["Message"])
        self.assertEqual(count(self.conn, "fact_offer"), before)

    def test_test_accounts_repeats_and_bad_rows_are_kept_out(self):
        for table in ("dim_student", "fact_offer", "fact_coe", "fact_subject_result"):
            self.assertEqual(self.conn.execute(f"SELECT COUNT(*) FROM {table} "
                                               "WHERE StudentId LIKE 'TEST%'").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM fact_offer "
                                           "WHERE CourseCode <> UPPER(TRIM(CourseCode))").fetchone()[0], 0)
        reasons = sorted(r["Reason"] for r in w.summary(self.conn)["rejected"])
        self.assertEqual(reasons, ["missing ID", "start date is not a valid dd/mm/yyyy date"])

    def test_dates_are_read_day_first(self):
        def one_row(rows):
            rows[:] = [dict(rows[0], **{"Start Date": "03/07/2026", "End Date": "02/07/2027"})]
        w.load_export(self.conn, self.rewrite("offer_list.csv", "offer_list_one.csv", edit=one_row))
        start = self.conn.execute("SELECT StartDate FROM fact_offer").fetchone()[0]
        self.assertEqual(start, "2026-07-03")   # 3 July, not 7 March

    def test_new_offer_export_replaces_the_list_and_results_replace_their_term(self):
        def keep_half(rows):
            rows[:] = rows[: len(rows) // 2]
        r = w.load_export(self.conn, self.rewrite("offer_list.csv", "offer_list_v2.csv", edit=keep_half))
        self.assertEqual(count(self.conn, "fact_offer"), r["RowsLoaded"])

        before_other = self.conn.execute("SELECT COUNT(*) FROM fact_subject_result "
                                         "WHERE Term <> 'T2 2026'").fetchone()[0]

        def only_t2_2026(rows):
            rows[:] = [r for r in rows if r["Study Period"] == "T2 2026"][:5]
        w.load_export(self.conn, self.rewrite("subject_results.csv", "subject_results_v2.csv", edit=only_t2_2026))
        terms = dict(self.conn.execute("SELECT Term = 'T2 2026', COUNT(*) FROM fact_subject_result "
                                       "GROUP BY Term = 'T2 2026'").fetchall())
        self.assertEqual(terms, {1: 5, 0: before_other})

    def test_sql_offer_dedupe_matches_the_python_rule(self):
        t = w.read_model(self.conn)
        py = {o["OfferId"]: (o["OfferRowId"], o["Segment"]) for o in m.dedupe_offers(t["fact_offer"], w.AS_OF)}
        sql = {r["OfferId"]: (r["OfferRowId"], r["Segment"])
               for r in self.conn.execute("SELECT OfferId, OfferRowId, Segment FROM vw_offer_deduped")}
        self.assertEqual(sql, py)

    def test_sql_attrition_and_agent_scores_match_the_python_rules(self):
        t = w.read_model(self.conn)
        py = m.cancellation_metrics(t["fact_coe"])
        row = self.conn.execute("SELECT * FROM vw_attrition").fetchone()
        self.assertAlmostEqual(row["CancelledShare"], py["cancelled_share"])
        self.assertAlmostEqual(row["TrueAttrition"], py["true_attrition"])
        self.assertAlmostEqual(row["CancelledNeverCommencedShare"], py["cancelled_never_commenced_share"])

        scores = m.agent_scores(t["fact_subject_result"], t["dim_student"])
        rows = list(self.conn.execute("SELECT * FROM vw_agent_score"))
        self.assertEqual(len(rows), len(scores))
        for r in rows:
            s = scores[r["AgentId"]]
            self.assertEqual((r["Graded"], r["Students"], bool(r["Reliable"]), r["RAG"]),
                             (s["graded"], s["students"], s["reliable"], s["rag"]))
            self.assertAlmostEqual(r["PassRate"], s["pass_rate"])


if __name__ == "__main__":
    unittest.main()

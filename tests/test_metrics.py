import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import metrics as m  # noqa: E402
from generate_data import generate  # noqa: E402

TODAY = date(2026, 10, 22)


def offer(oid, start, end):
    return {"OfferId": oid, "StartDate": start, "EndDate": end}


class OfferDedupeTests(unittest.TestCase):

    def test_current_beats_past_and_future(self):
        rows = [offer("A", date(2025, 3, 1), date(2025, 6, 1)),     # past
                offer("A", date(2026, 6, 1), date(2027, 6, 1)),     # current
                offer("A", date(2027, 3, 1), date(2028, 3, 1))]     # future
        (kept,) = m.dedupe_offers(rows, TODAY)
        self.assertEqual(kept["Segment"], "current")

    def test_latest_start_wins_within_segment(self):
        rows = [offer("B", date(2024, 3, 1), date(2024, 6, 1)),
                offer("B", date(2025, 3, 1), date(2025, 6, 1))]
        (kept,) = m.dedupe_offers(rows, TODAY)
        self.assertEqual(kept["StartDate"], date(2025, 3, 1))

    def test_past_beats_future(self):
        rows = [offer("C", date(2027, 3, 1), date(2028, 3, 1)),
                offer("C", date(2025, 3, 1), date(2025, 6, 1))]
        self.assertEqual(m.dedupe_offers(rows, TODAY)[0]["Segment"], "past")

    def test_one_row_per_offer_and_no_ties_on_synthetic_data(self):
        t = generate()
        kept = m.dedupe_offers(t["fact_offer"], TODAY)
        self.assertEqual(len(kept), len({r["OfferId"] for r in t["fact_offer"]}))
        self.assertFalse(m.has_ties(t["fact_offer"], TODAY))


class AttritionTests(unittest.TestCase):

    def test_true_attrition_uses_commenced_denominator(self):
        coes = ([{"CoeStatus": "Cancelled", "Commenced": False}] * 6
                + [{"CoeStatus": "Cancelled", "Commenced": True}] * 1
                + [{"CoeStatus": "Studying", "Commenced": True}] * 3)
        r = m.cancellation_metrics(coes)
        self.assertAlmostEqual(r["cancelled_share"], 0.7)
        self.assertAlmostEqual(r["true_attrition"], 0.25)            # 1 of 4 who started
        self.assertAlmostEqual(r["cancelled_never_commenced_share"], 6 / 7)

    def test_generated_lifecycle_funnel_is_monotonic_and_has_graduates(self):
        t = generate()
        offers = m.dedupe_offers(t["fact_offer"], TODAY)
        stages = {o["Stage"] for o in offers}
        applications = len(offers)
        assessed = sum(o["Stage"] != "Application" for o in offers)
        became = sum(o["Stage"] in {"Commenced", "Graduated", "Withdrawn"} for o in offers)
        current = sum(c["CoeStatus"] == "Studying" and c["EndDate"] >= TODAY for c in t["fact_coe"])
        graduated = sum(c["CoeStatus"] == "Graduated" and c["EndDate"] < TODAY for c in t["fact_coe"])
        self.assertTrue({"Application", "Assessed", "Offered", "Accepted", "Commenced",
                         "Graduated", "Withdrawn", "Deferred", "Cancelled"}.issubset(stages))
        self.assertEqual(m.funnel_counts(applications, assessed, became, current, graduated),
                         [applications, assessed, became, current, graduated])
        self.assertGreater(graduated, 0)
        self.assertGreaterEqual(graduated / became, .15)
        self.assertLessEqual(graduated / became, .25)

    def test_generated_coe_locations_sum_to_total(self):
        coes = generate()["fact_coe"]
        self.assertEqual(sum(c["Location"] == "Onshore" for c in coes)
                         + sum(c["Location"] == "Offshore" for c in coes), len(coes))


class AgentTests(unittest.TestCase):

    def students(self, n, agent="AG1"):
        return [{"StudentId": f"S{i}", "AgentId": agent} for i in range(n)]

    def test_few_students_is_insufficient_even_with_many_rows(self):
        results = [{"StudentId": f"S{i % 2}", "Grade": "F"} for i in range(20)]  # 2 students, 20 rows
        s = m.agent_scores(results, self.students(2))["AG1"]
        self.assertFalse(s["reliable"])
        self.assertEqual(s["rag"], "Insufficient data")

    def test_thresholds(self):
        def rag(passes):
            results = [{"StudentId": f"S{i % 4}", "Grade": "P" if i < passes else "F"} for i in range(20)]
            return m.agent_scores(results, self.students(4))["AG1"]["rag"]
        self.assertEqual(rag(13), "Red")     # 65%
        self.assertEqual(rag(14), "Amber")   # 70% -> not below 70
        self.assertEqual(rag(16), "Amber")   # 80%
        self.assertEqual(rag(17), "Green")   # 85%

    def test_coverage(self):
        scores = {"A": {"students": 30, "reliable": True}, "B": {"students": 10, "reliable": False}}
        self.assertAlmostEqual(m.coverage(scores), 0.75)


class AgeTests(unittest.TestCase):

    def test_age_at_course_start_not_today(self):
        self.assertEqual(m.age_at(date(2000, 7, 1), date(2020, 6, 30)), 19)
        self.assertEqual(m.age_at(date(2000, 7, 1), date(2020, 7, 1)), 20)

    def test_age_groups(self):
        self.assertEqual([m.age_group(a) for a in (19, 20, 24, 25, 39, 40, None)],
                         ["<20", "20-24", "20-24", "25-29", "35-39", "+40", "Check"])


class CohortTests(unittest.TestCase):

    def test_day_first_parsing(self):
        self.assertEqual(m.parse_day_first("07/08/2026"), date(2026, 8, 7))

    def test_cohort_boundaries(self):
        self.assertEqual([m.cohort_key(date(2026, mth, 1)) for mth in (5, 6, 8, 9)], [20261, 20262, 20262, 20263])

    def test_month_first_parsing_would_move_rows(self):
        # 07/08/2026 is 7 August (T2). Read month-first it becomes 8 July: same term here,
        # but 01/09/2026 (1 Sep, T3) month-first is 9 Jan (T1).
        self.assertEqual(m.cohort_key(m.parse_day_first("01/09/2026")), 20263)
        self.assertEqual(m.cohort_key(date(2026, 1, 9)), 20261)

    def test_cohort_table_and_conversion(self):
        coes = ([{"StartDate": "20/07/2026", "Status": "Current Student"}] * 4
                + [{"StartDate": "20/07/2026", "Status": "Deferred"}] * 3
                + [{"StartDate": "20/07/2026", "Status": "Did Not Commence"}] * 3)
        table, unmapped = m.cohort_table(coes)
        self.assertEqual(unmapped, [])
        self.assertEqual(table[20262]["CoEs issued"], 10)
        self.assertAlmostEqual(table[20262]["Conversion"], 0.4)

    def test_unmapped_status_is_reported_not_dropped(self):
        table, unmapped = m.cohort_table([{"StartDate": "20/07/2026", "Status": "On Hold"}])
        self.assertEqual(unmapped, ["On Hold"])
        self.assertEqual(table[20262]["CoEs issued"], 1)


if __name__ == "__main__":
    unittest.main()


class NewPageMetricTests(unittest.TestCase):
    def test_funnel_counts_monotonic(self):
        self.assertEqual(m.funnel_counts(100,80,60,40,10), [100,80,60,40,10])
        with self.assertRaises(ValueError): m.funnel_counts(100,80,90,40,10)
    def test_attrition_denominator_is_commenced(self):
        self.assertEqual(m.attrition_rate(23,100), .23)
    def test_return_rate_matrix_diagonal_is_100_percent(self):
        matrix=m.return_rate_matrix({0:[{0,1},{0}],1:[{1}]},3)
        self.assertEqual(matrix[0][0],1.0); self.assertEqual(matrix[1][0],1.0)

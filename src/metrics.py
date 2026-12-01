"""Reference implementation of the dashboard's key measures.

The dashboard computes these in DAX (see dax/measures.dax). Re-implementing
them in Python lets the logic be unit-tested and lets any DAX change be
checked against a known answer on the same data.
"""

from collections import defaultdict
from datetime import date

PASS_GRADES = {"HD", "D", "C", "P"}
MIN_GRADED_ROWS = 10
MIN_STUDENTS = 3
RED_BELOW, AMBER_BELOW = 0.70, 0.85


# ------------------------------------------------ 1. time-aware offer de-duplication

def segment(start, end, today):
    if start <= today <= end:
        return "current"
    return "past" if end < today else "future"


PRIORITY = {"current": 0, "past": 1, "future": 2}


def dedupe_offers(rows, today):
    """One row per OfferId. Priority current > past > future; within a segment the
    latest StartDate wins. Package offers (several course rows) collapse to the
    row that describes where the student is now."""
    best = {}
    for r in rows:
        seg = segment(r["StartDate"], r["EndDate"], today)
        rank = (PRIORITY[seg], -r["StartDate"].toordinal())
        if r["OfferId"] not in best or rank < best[r["OfferId"]][0]:
            best[r["OfferId"]] = (rank, {**r, "Segment": seg})
    return [v[1] for v in best.values()]


def has_ties(rows, today):
    """True if two rows of one offer share the same segment AND start date (rule ambiguous)."""
    seen = set()
    for r in rows:
        key = (r["OfferId"], segment(r["StartDate"], r["EndDate"], today), r["StartDate"])
        if key in seen:
            return True
        seen.add(key)
    return False


# ------------------------------------------------ 2. cancelled share vs true attrition

def cancellation_metrics(coes):
    total = len(coes)
    cancelled = [c for c in coes if c["CoeStatus"] == "Cancelled"]
    commenced = [c for c in coes if c["Commenced"]]
    left_after_start = [c for c in commenced if c["CoeStatus"] == "Cancelled"]
    return {
        "cancelled_share": len(cancelled) / total,
        "true_attrition": len(left_after_start) / len(commenced),
        "cancelled_never_commenced_share": (len(cancelled) - len(left_after_start)) / len(cancelled),
    }


# ------------------------------------------------ 3. agent progression with a reliability rule

def agent_scores(results, students):
    agent_of = {s["StudentId"]: s["AgentId"] for s in students}
    rows = defaultdict(lambda: {"graded": 0, "passed": 0, "students": set()})
    for r in results:
        a = rows[agent_of[r["StudentId"]]]
        a["graded"] += 1
        a["passed"] += r["Grade"] in PASS_GRADES
        a["students"].add(r["StudentId"])
    out = {}
    for agent, a in rows.items():
        rate = a["passed"] / a["graded"]
        reliable = a["graded"] >= MIN_GRADED_ROWS and len(a["students"]) >= MIN_STUDENTS
        if not reliable:
            rag = "Insufficient data"
        elif rate < RED_BELOW:
            rag = "Red"
        elif rate < AMBER_BELOW:
            rag = "Amber"
        else:
            rag = "Green"
        out[agent] = {"pass_rate": rate, "graded": a["graded"], "students": len(a["students"]),
                      "reliable": reliable, "rag": rag}
    return out


def coverage(scores):
    """Share of students covered by reliably scored agents: the headline to lead with."""
    total = sum(s["students"] for s in scores.values())
    covered = sum(s["students"] for s in scores.values() if s["reliable"])
    return covered / total


# ------------------------------------------------ 4. age at course start

def age_at(birth, start):
    return start.year - birth.year - ((start.month, start.day) < (birth.month, birth.day))


def age_group(age):
    if age is None:
        return "Check"
    if age < 20:
        return "<20"
    if age >= 40:
        return "+40"
    lo = 20 + (age - 20) // 5 * 5
    return f"{lo}-{lo + 4}"


# ------------------------------------------------ 5. Academic Board cohort table (Excel / Power Query)

def parse_day_first(text):
    """Source exports store dates as dd/mm/yyyy text; month-first parsing silently moves rows."""
    d, mth, y = (int(x) for x in text.split("/"))
    return date(y, mth, d)


def cohort_key(start):
    """Trimester cohort from the course start month: >=9 -> T3, >=6 -> T2, else T1. T2 2026 -> 20262."""
    term = 3 if start.month >= 9 else 2 if start.month >= 6 else 1
    return start.year * 10 + term


STATUS_BUCKET = {
    "Current Student": "Commenced", "Reported": "Commenced", "Finished": "Commenced",
    "Graduated": "Commenced", "Completed": "Commenced",
    "Deferred": "Deferred", "Did Not Commence": "Did not commence", "Cancelled": "Cancelled",
    "Visa Refused": "Visa refusal", "Withdrawn": "Withdrawn",
}


def cohort_table(coes, statuses=STATUS_BUCKET):
    """Rows of {'StartDate': 'dd/mm/yyyy', 'Status': str}. Returns {cohort: Counter} plus the
    unmapped statuses, which must be empty: a new status in the source shows up here instead
    of silently dropping out of the totals."""
    table, unmapped = defaultdict(lambda: defaultdict(int)), set()
    for c in coes:
        key = cohort_key(parse_day_first(c["StartDate"]))
        bucket = statuses.get(c["Status"])
        if bucket is None:
            unmapped.add(c["Status"])
            bucket = "UNMAPPED"
        table[key]["CoEs issued"] += 1
        table[key][bucket] += 1
    for row in table.values():
        row["Conversion"] = row["Commenced"] / row["CoEs issued"]
    return dict(table), sorted(unmapped)


def today_fixed():
    return date(2026, 10, 22)


def funnel_counts(applications, assessed, student_stage, active, graduated):
    """Return ordered lifecycle counts; each later stage must be a subset of the prior."""
    values = [applications, assessed, student_stage, active, graduated]
    if any(a < b for a, b in zip(values, values[1:])): raise ValueError("funnel stages must be non-increasing")
    return values

def attrition_rate(left, commenced):
    """Share of commenced students who later left."""
    return left / commenced if commenced else 0.0

def return_rate_matrix(cohorts, terms):
    """Return cohort retention by term index; each cohort starts at 100%."""
    return {start: [sum(start + offset in ts for ts in members) / len(members) if start + offset <= terms - 1 else None for offset in range(terms)] for start, members in cohorts.items() if members}

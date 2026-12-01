"""Generate a synthetic international-student dataset.

generate() returns the clean star schema the report works on:
  dim_agent            AgentId, AgentName
  dim_student          StudentId, AgentId, Nationality, Gender, BirthDate
  fact_offer           OfferRowId, OfferId, StudentId, CourseCode, StartDate, EndDate, OfferStatus, Stage
  fact_coe             CoeId, StudentId, CourseCode, CoeStatus, Commenced, EndDate, Location, RiskLevel
  fact_subject_result  StudentId, SubjectCode, Term, Grade

write() saves it the way it reaches the warehouse: as student-system exports in
sample-data/inbox/, with export header names, dates as dd/mm/yyyy text, Yes/No
flags and the usual noise (test accounts, repeated rows, untidy codes, a row
without a student ID and an impossible date). src/warehouse.py loads them.

All values are random. Agent names are invented ("Agent 001" ...).
"""

import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

COURSES = ["MBA", "MDA", "BBUS", "DIPIT"]
NATIONS = ["India", "Nepal", "Colombia", "Vietnam", "Philippines", "Brazil", "Pakistan", "Thailand"]
GRADES = ["HD", "D", "C", "P", "F", "F"]  # F weighted so some agents fall below thresholds
INTAKES = [date(2025, 3, 3), date(2025, 6, 30), date(2025, 10, 20), date(2026, 3, 2), date(2026, 6, 29), date(2027, 3, 1)]
TERMS = ["T1 2025", "T2 2025", "T3 2025", "T1 2026", "T2 2026"]
REPORT_DATE = date(2026, 10, 22)


def generate(seed=11, n_agents=40, n_students=500):
    rng = random.Random(seed)
    agents = [{"AgentId": f"AG{i:03d}", "AgentName": f"Agent {i:03d}"} for i in range(1, n_agents + 1)]
    # skewed: a few agents bring most students, many bring 1-2 (as in real recruitment data)
    weights = [1 / (i ** 0.9) for i in range(1, n_agents + 1)]
    agent_quality = {a["AgentId"]: rng.uniform(0.55, 0.95) for a in agents}
    stage_plan = ["Application"] * round(n_students * .15) + ["Assessed"] * round(n_students * .15) \
        + ["Offered"] * round(n_students * .15) + ["Accepted"] * round(n_students * .10) \
        + ["Commenced"] * round(n_students * .25) + ["Graduated"] * round(n_students * .10) \
        + ["Withdrawn"] * round(n_students * .05) + ["Deferred"] * round(n_students * .03)
    stage_plan += ["Cancelled"] * (n_students - len(stage_plan))
    rng.shuffle(stage_plan)

    students, offers, coes, results = [], [], [], []
    offer_row = 0
    for s in range(1, n_students + 1):
        sid = f"STU{s:05d}"
        agent = rng.choices(agents, weights=weights)[0]["AgentId"]
        students.append({"StudentId": sid, "AgentId": agent, "Nationality": rng.choice(NATIONS), "Gender": rng.choice("FMM"),
                         "BirthDate": date(1984, 1, 1) + timedelta(days=rng.randint(0, 8400))})
        # Applications move through a seeded, ordered lifecycle. About 85% are assessed.
        stage = stage_plan[s - 1]
        offer_status = {"Application":"Application", "Assessed":"Assessed", "Offered":"Offered",
                        "Accepted":"Accepted", "Commenced":"Commenced", "Graduated":"Graduated",
                        "Withdrawn":"Withdrawn", "Deferred":"Deferred", "Cancelled":"Cancelled"}[stage]
        # package offers: one offer id can contain several course rows (pathway)
        offer_id = f"OF{s:05d}"
        n_rows = rng.choice([1, 1, 1, 2, 3])
        max_start = len(INTAKES) - n_rows
        if stage in {"Commenced", "Graduated", "Withdrawn"}:
            max_start = min(max_start, 2 if stage == "Graduated" else 4)
            start_i = rng.randrange(max_start + 1)
        else:
            start_i = rng.randrange(max_start + 1)
        course = rng.choice(COURSES)
        for k in range(n_rows):
            offer_row += 1
            start = INTAKES[start_i + k]
            offers.append({"OfferRowId": offer_row, "OfferId": offer_id, "StudentId": sid,
                           "CourseCode": course if k == n_rows - 1 else "ELICOS",
                           "StartDate": start, "EndDate": start + timedelta(days=rng.choice([84, 365, 730])),
                           "OfferStatus": offer_status, "Stage": stage})
        status = {"Application":"Approved", "Assessed":"Approved", "Offered":"Approved",
                  "Accepted":"Approved", "Commenced":"Studying", "Graduated":"Graduated",
                  "Withdrawn":"Cancelled", "Deferred":"Deferred", "Cancelled":"Cancelled"}[stage]
        commenced = stage in {"Commenced", "Graduated", "Withdrawn"}
        course_end = (date(2026, rng.randint(1, 8), rng.randint(1, 20)) if stage == "Graduated"
                      else date(2027, 6, 30) if stage == "Commenced" else start + timedelta(days=365))
        location = "Onshore" if rng.random() < .75 else "Offshore"
        risk = ("High" if status == "Cancelled" or status == "Deferred" else
                "Medium" if status == "Approved" else "Low")
        coes.append({"CoeId": f"CE{s:05d}", "StudentId": sid, "CourseCode": course,
                     "CoeStatus": status, "Commenced": commenced, "EndDate": course_end,
                     "Location": location, "RiskLevel": risk})
        if commenced:
            q = agent_quality[agent]
            # consecutive terms from the first one; students who left stop after one or two
            first = rng.randrange(len(TERMS))
            last = len(TERMS) - 1 if status == "Studying" else min(len(TERMS) - 1, first + rng.choice([0, 0, 1]))
            for term in TERMS[first:last + 1]:
                for subj in range(rng.randint(2, 4)):
                    passed = rng.random() < q
                    results.append({"StudentId": sid, "SubjectCode": f"{course}{100 + subj}", "Term": term,
                                    "Grade": rng.choice(GRADES[:4]) if passed else "F"})
    return {"dim_agent": agents, "dim_student": students, "fact_offer": offers,
            "fact_coe": coes, "fact_subject_result": results}


def dmy(d):
    return d.strftime("%d/%m/%Y")


def export_files(tables, seed=5):
    """The five exports, with the header names and noise of a real export."""
    rng = random.Random(seed)
    files = {
        "agent_list": [{"Agent ID": a["AgentId"], "Agent Name": a["AgentName"]} for a in tables["dim_agent"]],
        "student_list": [{"Student ID": s["StudentId"], "Agent ID": s["AgentId"], "Nationality": s["Nationality"],
                          "Gender": s["Gender"], "Date of Birth": dmy(s["BirthDate"])} for s in tables["dim_student"]],
        "offer_list": [{"Offer Row ID": o["OfferRowId"], "Offer ID": o["OfferId"], "Student ID": o["StudentId"],
                        "Course Code": o["CourseCode"], "Start Date": dmy(o["StartDate"]),
                           "End Date": dmy(o["EndDate"]), "Offer Status": o["OfferStatus"], "Stage": o["Stage"]} for o in tables["fact_offer"]],
        "coe_list": [{"CoE ID": c["CoeId"], "Student ID": c["StudentId"], "Course Code": c["CourseCode"],
                      "CoE Status": c["CoeStatus"], "Commenced": "Yes" if c["Commenced"] else "No",
                      "End Date": dmy(c["EndDate"]), "Location": c["Location"], "Risk Level": c["RiskLevel"]}
                     for c in tables["fact_coe"]],
        "subject_results": [{"Student ID": r["StudentId"], "Unit Code": r["SubjectCode"], "Study Period": r["Term"],
                             "Grade": r["Grade"]} for r in tables["fact_subject_result"]],
    }
    test = {"student_list": {"Student ID": "TEST0001", "Agent ID": "AG001", "Nationality": "India", "Gender": "F",
                             "Date of Birth": "01/01/2000"},
            "offer_list": {"Offer Row ID": 90001, "Offer ID": "OFTEST1", "Student ID": "TEST0001", "Course Code": "MBA",
                           "Start Date": "02/03/2026", "End Date": "02/03/2027", "Offer Status": "Accepted", "Stage": "Accepted"},
            "coe_list": {"CoE ID": "CETEST1", "Student ID": "TEST0001", "Course Code": "MBA",
                         "CoE Status": "Studying", "Commenced": "Yes", "End Date": "02/03/2027",
                         "Location": "Onshore", "Risk Level": "Low"},
            "subject_results": {"Student ID": "TEST0001", "Unit Code": "MBA100", "Study Period": "T1 2026",
                                "Grade": "HD"}}
    for name, row in test.items():
        rows = files[name]
        rows.insert(rng.randrange(len(rows)), row)
    for name in ("student_list", "offer_list", "coe_list", "subject_results"):
        rows = files[name]
        rows += [dict(r) for r in rng.sample([r for r in rows if r["Student ID"] != "TEST0001"], 3)]
    for name in ("offer_list", "coe_list"):
        for r in rng.sample(files[name], 8):
            r["Course Code"] = " " + r["Course Code"].lower()
    files["subject_results"].append({"Student ID": "", "Unit Code": "MBA101", "Study Period": "T2 2026", "Grade": "P"})
    files["offer_list"].append({"Offer Row ID": 90002, "Offer ID": "OF99999", "Student ID": "STU00001",
                                "Course Code": "MBA", "Start Date": "31/02/2026", "End Date": "31/02/2027",
                                "Offer Status": "Offered"})
    return files


def write_csv(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{path.parent.name}/{path.name}: {len(rows)} rows")


def write(tables, out_dir):
    for name, rows in export_files(tables).items():
        write_csv(rows, Path(out_dir) / "inbox" / f"{name}.csv")


if __name__ == "__main__":
    write(generate(), sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "sample-data")

"""Rebuild the six report pages from the demo warehouse and save them as PNG screenshots.

Like the Power BI report, the pages read the warehouse: it is built from the exports
in sample-data/inbox/ and read through warehouse.read_model(). The layout, colours and
visuals follow my Power BI report, and every number comes from the generated data
(through metrics.py where a rule exists), so nothing real is shown.

Usage:  python src/render_pages.py      (needs: pip install playwright && playwright install chromium)
"""

import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as m  # noqa: E402
import pbi_page as ui  # noqa: E402
import warehouse  # noqa: E402
from generate_data import COURSES, TERMS  # noqa: E402

BRAND = "#1E2A44"
TABS = ["Definitions", "Offer lifecycle", "CoE compliance", "Intake", "Demographics", "Conversion", "Retention"]
OUT = Path(__file__).resolve().parent.parent / "screenshots"


def rate_colour(v):
    return ui.RED if v < m.RED_BELOW else ui.AMBER if v < m.AMBER_BELOW else ui.TEAL


def intake_label(start):
    k = m.cohort_key(start)
    return f"T{k % 10} {k // 10}"


def intake_order(labels):
    return sorted(labels, key=lambda s: (s[3:], s[:2]))


def outcome(c):
    if c["CoeStatus"] == "Studying":
        return "Studying"
    if c["CoeStatus"] == "Approved":
        return "Not started yet"
    return "Left after starting" if c["Commenced"] else "Cancelled before start"


def page(title, subtitle, active, slicers, note, kpis, body, foot=""):
    return ui.page(title, subtitle, TABS, active, slicers, note, kpis, body, BRAND, foot)


# ------------------------------------------------ 1. definitions

def definitions_page(t):
    kpis = [("Red", "Exit / risk", "below 70%, left, refused", ui.RED),
            ("Amber", "Paused / review", "70% to 85%, deferred, pending", ui.AMBER),
            ("Teal", "Progressing", "85% and above, enrolled, completed", ui.TEAL),
            ("Grey", "New / no data", "not enough data to judge", ui.GREY),
            ("Navy", "Brand", "headers and navigation", BRAND)]
    cards = [
        ("Offer & CoE", [("Offer row", "One course line in the export. A package offer has several."),
                         ("Offer", "One row per OfferId after the time-aware rule: current, then past, "
                                   "then future; latest start date wins inside a group."),
                         ("Active CoE", "CoE records not cancelled."),
                         ("Peak intake", "The intake with the most CoEs issued.")]),
        ("Progression", [("Application", "A submitted student application."), ("Assessed", "An application with a recorded decision."),
                       ("Enrolled", "An accepted student who became active."), ("Graduate", "A student recorded as having graduated.")]),
        ("Demographics", [("Current student", "Offer in the current segment on the report date."),
                          ("Age", "Age on the course start date, not today, so history does not drift."),
                          ("Age group", "<20, 20-24, 25-29, 30-34, 35-39, +40; blank birth date = Check."),
                          ("Average age by nationality", "Only nationalities with 5 or more students.")]),
        ("Conversion", [("Intake", "Trimester from the start month: 9+ = T3, 6+ = T2, else T1."),
                        ("Commenced", "CoE status shows the student started."),
                        ("Starts % of CoE", "Commenced / CoEs issued for the intake."),
                        ("Not started yet", "Future start; left out of intake comparisons.")]),
        ("Attrition", [("Cancelled share", "Cancelled CoEs / all CoEs. Mostly students who never started."),
                       ("True attrition", "Students who commenced and later left / all who commenced."),
                       ("Cohort", "First trimester with a graded result."),
                       ("Return rate T+n", "Share of the cohort with results n trimesters after the first.")]),
    ]
    inner = "".join(ui.card(name, ui.rules(rows)) for name, rows in cards)
    body = f'<div class="grid" style="grid-template-columns: 1fr 1fr 1fr">{inner}' \
           f'{ui.card("Data scope", ui.rules([("Source", "Generated star schema with synthetic student records."), ("Report date", "22/10/2026, fixed so the pages are repeatable."), ("Tests", "Every rule above has a unit test in tests/.")]))}</div>'
    return page("Metric Definitions & Colour Legend", "One page that explains every number in the report",
                "Definition", [("Pages", TABS[1:])], "Every visual uses the same five colours.", kpis, body)


# ------------------------------------------------ 2. offer & CoE

def offer_page(t):
    today = m.today_fixed()
    rows = t["fact_offer"]
    offers = m.dedupe_offers(rows, today)
    coes = t["fact_coe"]
    status = Counter(o["OfferStatus"] for o in offers)
    student_offer = {o["StudentId"]: o for o in offers}
    by_stage = Counter(o["Stage"] for o in offers)
    commenced = sum(by_stage[s] for s in ("Commenced", "Graduated", "Withdrawn"))
    current = sum(c["CoeStatus"] == "Studying" and c["EndDate"] >= today for c in coes)
    graduated = sum(c["CoeStatus"] == "Graduated" and c["EndDate"] < today for c in coes)
    applications = len({o["OfferId"] for o in rows})
    assessed = applications - by_stage["Application"]
    active_rate = current / applications if applications else 0
    kpis = [("Total applications", f"{applications:,}", "unique offer IDs", BRAND),
            ("Became students", f"{commenced:,}", "commenced, graduated or withdrew", ui.TEAL),
            ("Current student", f"{current:,}", "CoE status is studying", ui.TEAL),
            ("Graduated", str(graduated), "course finished before report date", ui.GREY),
            ("App to active rate", f"{active_rate:.1%}", "current students / applications", ui.AMBER)]
    funnel = ui.funnel([("Applications", applications), ("Assessed", assessed),
                        ("Became students", commenced), ("Current student", current), ("Graduated", graduated)], width=600)
    status_groups = [("Progressing / Positive", sum(status[s] for s in ("Offered", "Accepted", "Commenced", "Graduated")), ui.TEAL),
                     ("Exit / Risk", sum(status[s] for s in ("Withdrawn", "Cancelled")), ui.RED),
                     ("Paused / Under review", sum(status[s] for s in ("Assessed", "Deferred")), ui.AMBER),
                     ("New / Unassessed", status["Application"], ui.GREY)]
    status_bars = ui.hbars(status_groups, width=520, label_w=160)
    quarters = Counter(f"{o['StartDate'].year} Q{(o['StartDate'].month - 1)//3 + 1}" for o in rows)
    qlabels = sorted(quarters)
    qline = ui.lines([("Applications", [quarters[q] for q in qlabels], BRAND)], qlabels, width=680, height=340,
                     fmt="{:.0f}", vmin=0, vmax=max(quarters.values(), default=1))
    detail=[]
    for o in offers[:14]:
        detail.append([o["OfferId"], o["StudentId"], o["CourseCode"], o["OfferStatus"],
                       o["StartDate"].isoformat(), o["EndDate"].isoformat(), "Yes" if o["StartDate"] <= today <= o["EndDate"] else ""])
    detail_tbl=ui.table(["OfferID","StudentID","Course","Status","Start","Finish","Today"],detail)
    body=(f'<div class="grid" style="grid-template-columns:1.2fr 1fr">'
          f'{ui.card("Admissions funnel, application to graduation",funnel,"Step labels show share of applications")} '
          f'{ui.card("Offer database status",status_bars,"Latest de-duplicated offer row")}</div>'
          f'<div class="grid" style="grid-template-columns:1fr 1.2fr;margin-top:14px">'
          f'{ui.card("Applications logged per quarter",qline)}'
          f'{ui.card("Segment detail",detail_tbl,"Today tick marks offers active on the report date")}</div>')
    return page("Offer & Enrolment Lifecycle", "Applications through active enrolment", "Offer & CoE",
                [("Course", list(COURSES) + ["ELICOS"]), ("Segment", ["Past", "Current", "Future"])],
                "Stages are generated from seeded application records; rates use the fixed report date.", kpis, body)


# ------------------------------------------------ 4. demographics

def demographics_page(t):
    today = m.today_fixed()
    current = [o for o in m.dedupe_offers(t["fact_offer"], today) if o["Segment"] == "current"]
    student = {s["StudentId"]: s for s in t["dim_student"]}
    ages = {o["StudentId"]: m.age_at(student[o["StudentId"]]["BirthDate"], o["StartDate"]) for o in current}
    nat = Counter(student[o["StudentId"]]["Nationality"] for o in current)
    top_nat, top_n = nat.most_common(1)[0]
    course = Counter(o["CourseCode"] for o in current)
    top_course, top_c = course.most_common(1)[0]
    female = sum(1 for o in current if student[o["StudentId"]]["Gender"] == "F")
    n = len(current)

    kpis = [("Current students", str(n), "one row per student", BRAND),
            ("Average age", f"{sum(ages.values()) / n:.1f}", "at course start", BRAND),
            ("Top nationality", f"{top_nat} {top_n}", f"{top_n / n:.1%} of current students", ui.TEAL),
            ("Programme concentration", f"{top_c / n:.1%}", f"{top_course}, the largest course", ui.AMBER),
            ("Female students", f"{female / n:.0%}", f"{female} of {n}", ui.TEAL)]

    by_gender = defaultdict(Counter)
    for o in current:
        s = student[o["StudentId"]]
        by_gender[s["Nationality"]][s["Gender"]] += 1
    order = [k for k, _ in nat.most_common()]
    gender = ui.stacked_100([(k, by_gender[k]) for k in order], [("F", ui.TEAL), ("M", BRAND)], width=900, label_w=90) \
        + ui.legend([("Female", ui.TEAL), ("Male", BRAND)])
    nat_bars = ui.hbars([(k, nat[k], BRAND) for k in order], width=480, label_w=90)

    groups = Counter(m.age_group(a) for a in ages.values())
    age_order = ["<20", "20-24", "25-29", "30-34", "35-39", "+40"]
    age = ui.vbars([(g, groups.get(g, 0) / n, BRAND) for g in age_order], width=480, height=230, fmt="{:.1%}")

    by_nat_age = defaultdict(list)
    for sid, a in ages.items():
        by_nat_age[student[sid]["Nationality"]].append(a)
    avg = sorted(((sum(v) / len(v), k) for k, v in by_nat_age.items() if len(v) >= 5), reverse=True)
    avg_bars = ui.hbars([(k, a, ui.TEAL) for a, k in avg], width=480, label_w=90, fmt="{:.1f}")

    course_bars = ui.vbars([(k, v, BRAND) for k, v in course.most_common()], width=480, height=230)

    body = (f'<div class="grid" style="grid-template-columns: 1fr 1fr 1fr">'
            f'{ui.card("Current students by nationality", nat_bars)}'
            f'{ui.card("Age group distribution", age, "Share of current students")}'
            f'{ui.card("Average age by nationality", avg_bars, "Nationalities with 5 or more students")}'
            f'</div><div class="grid" style="grid-template-columns: 1fr 1fr; margin-top:14px">'
            f'{ui.card("Gender split by nationality", gender)}'
            f'{ui.card("Enrolment by course", course_bars, "Course on the current offer row")}</div>')
    return page("Demographics", "Who our current students are", "Demographics",
                [("Course", list(COURSES)), ("Nationality", sorted(nat))],
                "Scope: current students only.", kpis, body)


# ------------------------------------------------ 5. conversion

def conversion_page(t):
    today = m.today_fixed()
    coes = t["fact_coe"]
    offers = m.dedupe_offers(t["fact_offer"], today)
    start = {o["StudentId"]: o["StartDate"] for o in offers}
    started_intakes = [c for c in coes if start[c["StudentId"]] <= today]
    commenced = [c for c in coes if c["Commenced"]]
    studying = [c for c in coes if c["CoeStatus"] == "Studying"]
    before = sum(1 for c in coes if outcome(c) == "Cancelled before start")
    future = sum(1 for c in coes if outcome(c) == "Not started yet")

    kpis = [("CoEs issued", f"{len(coes):,}", "one per student after de-duplication", BRAND),
            ("Commenced", f"{len(commenced):,}", "CoE shows the student started", ui.TEAL),
            ("Starts % of CoE", f"{len(commenced) / len(coes):.1%}", "all intakes", ui.TEAL),
            ("Cancelled before start", f"{before:,}", f"{before / len(coes):.0%} of CoEs", ui.GREY),
            ("Not started yet", f"{future:,}", "approved, future start", ui.AMBER)]

    fun = ui.funnel([("CoEs issued", len(coes)), ("Commenced", len(commenced)), ("Still studying", len(studying))])

    series = [("Studying", ui.TEAL), ("Left after starting", ui.RED),
              ("Cancelled before start", ui.GREY), ("Not started yet", ui.AMBER)]
    by_cohort = defaultdict(Counter)
    for c in started_intakes:
        by_cohort[intake_label(start[c["StudentId"]])][outcome(c)] += 1
    order = intake_order(by_cohort)
    stack = ui.stacked_100([(k, by_cohort[k]) for k in order], series, width=860) + ui.legend(series)

    trend = []
    for k in order:
        total = sum(by_cohort[k].values())
        trend.append((by_cohort[k]["Studying"] + by_cohort[k]["Left after starting"]) / total)
    line = ui.lines([("Starts % of CoE", trend, BRAND)], order, width=560, height=230, vmin=0.3, vmax=0.8)

    nation = defaultdict(lambda: [0, 0])
    nat_of = {s["StudentId"]: s["Nationality"] for s in t["dim_student"]}
    for c in coes:
        nation[nat_of[c["StudentId"]]][0] += 1
        nation[nat_of[c["StudentId"]]][1] += c["Commenced"]
    rows = [[n, a, b, b / a] for n, (a, b) in sorted(nation.items(), key=lambda kv: -kv[1][0])]
    total = ["Total", len(coes), len(commenced), len(commenced) / len(coes)]
    tbl = ui.table(["Nationality", "CoEs", "Commenced", "Starts % of CoE"], rows, numeric=(1, 2, 3),
                   colour_cols={3: lambda v: ui.heat(v, 0.4, 0.65)}, total=total)

    body = (f'<div class="grid" style="grid-template-columns: 500px 1fr">'
            f'{ui.card("CoE funnel", fun, "Share of CoEs issued")}'
            f'{ui.card("CoE outcome by intake (% of CoEs)", stack, "Intakes that have started")}'
            f'</div><div class="grid" style="grid-template-columns: 600px 1fr; margin-top:14px">'
            f'{ui.card("Conversion trend by intake", line, "Commenced as a share of CoEs issued")}'
            f'{ui.card("Conversion by nationality", tbl)}</div>')
    return page("Recruitment Conversion", "From CoE to the first day of class", "Conversion",
                [("Course", list(COURSES)), ("Intake", order)],
                "Cancelled before start is a recruitment loss, not attrition.", kpis, body,
                "Intake comes from the start date on the de-duplicated offer row.")


# ------------------------------------------------ 6. attrition

def attrition_page(t):
    coes = t["fact_coe"]
    cm = m.cancellation_metrics(coes)
    terms_of = defaultdict(set)
    for r in t["fact_subject_result"]:
        terms_of[r["StudentId"]].add(TERMS.index(r["Term"]))
    cohort = defaultdict(list)
    for sid, ts in terms_of.items():
        cohort[min(ts)].append(ts)
    latest = len(TERMS) - 1
    enrolled_now = [sid for sid, ts in terms_of.items() if latest in ts]
    new_now = [sid for sid, ts in terms_of.items() if min(ts) == latest]

    kpis = [("Enrolled, " + TERMS[-1], str(len(enrolled_now)), "students with results this trimester", BRAND),
            ("Continuing", str(len(enrolled_now) - len(new_now)), "started in an earlier trimester", ui.TEAL),
            ("New commencements", str(len(new_now)), "first trimester", ui.TEAL),
            ("CoEs marked Cancelled", f"{cm['cancelled_share']:.0%}", "share of all CoEs", ui.GREY),
            ("True attrition", f"{cm['true_attrition']:.0%}", "commenced, then left", ui.RED)]

    palette = ["#0F7B6C", "#3C9A8C", "#F28C28", "#D7262B", "#1E2A44"]
    offsets = [f"T+{n}" for n in range(len(TERMS))]
    series = []
    for i, (k, members) in enumerate(sorted(cohort.items())):
        if k == latest:
            continue
        vals = [sum(1 for ts in members if k + n in ts) / len(members) if k + n <= latest else None
                for n in range(len(TERMS))]
        series.append((TERMS[k], vals, palette[i % len(palette)]))
    line = ui.lines(series, offsets, width=720, height=260, vmin=0, vmax=1)

    first_year = [(TERMS[k], 1 - sum(1 for ts in cohort[k] if k + 1 in ts) / len(cohort[k]), ui.AMBER)
                  for k in sorted(cohort) if k < latest]
    fy = ui.vbars(first_year, width=520, height=260, fmt="{:.1%}")

    rows = []
    for k, members in sorted(cohort.items()):
        row = [f"{TERMS[k]} (n={len(members)})"]
        for j in range(len(TERMS)):
            row.append(sum(1 for ts in members if j in ts) / len(members) if j >= k else "")
        rows.append(row)
    matrix = ui.table(["Cohort"] + TERMS, rows, numeric=tuple(range(1, len(TERMS) + 1)),
                      colour_cols={j: ui.heat for j in range(1, len(TERMS) + 1)})

    body = (f'<div class="grid" style="grid-template-columns: 1fr 560px">'
            f'{ui.card("Return rate by trimesters from start", line, "% of each cohort still enrolled n trimesters later")}'
            f'{ui.card("Did not return after first trimester", fy, "By cohort")}'
            f'</div><div class="grid" style="margin-top:14px">'
            f'{ui.card("Progression matrix (enrolled as % of commenced)", matrix, "Rows are cohorts, columns are trimesters")}</div>')
    return page("Retention & Attrition", "Who stays after they start", "Attrition",
                [("Course", list(COURSES)), ("Cohort", TERMS)],
                "Cohort = first trimester with a graded result.", kpis, body,
                "True attrition only counts students who commenced. Most cancellations happen before day one.")


def compliance_page(t):
    coes=t["fact_coe"]; students={s["StudentId"]:s for s in t["dim_student"]}
    status=Counter(c["CoeStatus"] for c in coes)
    locations=Counter(c["Location"] for c in coes)
    risks=Counter(c["RiskLevel"] for c in coes)
    active=[c for c in coes if c["CoeStatus"] != "Cancelled"]
    course=Counter(c["CourseCode"] for c in active)
    top_course,top_count=course.most_common(1)[0]
    offer_by_student={o["StudentId"]:o for o in m.dedupe_offers(t["fact_offer"],m.today_fixed())}
    intake=Counter(intake_label(offer_by_student[c["StudentId"]]["StartDate"]) for c in coes if c["StudentId"] in offer_by_student)
    peak= max(intake,key=intake.get) if intake else "No data"
    kpis=[("Active CoE records",f"{len(active):,}","not cancelled",BRAND),
          ("Active CoE students",f"{len({c['StudentId'] for c in active}):,}","distinct students",ui.TEAL),
          ("Top course share of CoE records",f"{top_count/max(1,len(active)):.1%}",top_course,ui.AMBER),
          ("Peak intake trimester",peak,f"{intake[peak]:,} CoE records",BRAND)]
    donut=ui.donut([(k,locations[k],c) for k,c in [("Onshore",ui.TEAL),("Offshore",ui.AMBER)]],190,str(len(coes)),"CoEs")+ui.legend([(f"{k}: {locations[k]}",c) for k,c in [("Onshore",ui.TEAL),("Offshore",ui.AMBER)]])
    by_intake=defaultdict(Counter)
    for c in coes:
        o=offer_by_student.get(c["StudentId"])
        if o: by_intake[intake_label(o["StartDate"])]["Actual" if c["Commenced"] else "Proposed"]+=1
    terms=intake_order(by_intake)
    trend=ui.lines([("Actual",[by_intake[k]["Actual"] for k in terms],ui.TEAL),
                    ("Proposed",[by_intake[k]["Proposed"] for k in terms],ui.AMBER)],terms,width=620,height=220,fmt="{:.0f}",vmin=0,vmax=max([sum(x.values()) for x in by_intake.values()] or [1]))
    course_bars=ui.hbars([(k,v,BRAND) for k,v in course.most_common()],width=500,label_w=100)
    risk_bars=ui.hbars([(k,risks[k],col) for k,col in [("Low",ui.TEAL),("Medium",ui.AMBER),("High",ui.RED)]],width=500,label_w=100)
    nationality=Counter(students[c["StudentId"]]["Nationality"] for c in coes if c["StudentId"] in students)
    nat_bars=ui.hbars([(k,v,BRAND) for k,v in nationality.most_common(10)],width=500,label_w=120)
    status_bars=ui.vbars([(k,status[k],col) for k,col in [("Studying",ui.TEAL),("Graduated",ui.TEAL),
                                                           ("Approved",ui.AMBER),("Deferred",ui.AMBER),
                                                           ("Cancelled",ui.RED)]],width=470,height=210)
    agents=Counter(students[c["StudentId"]]["AgentId"] for c in active if c["StudentId"] in students)
    agent_bars=ui.hbars([(f"Agent {a[-3:]}",v,ui.TEAL) for a,v in agents.most_common(10)],width=520,label_w=110)
    body=(f'<div class="grid" style="grid-template-columns: .9fr 1.2fr 1fr">'
          f'{ui.card("Onshore vs Offshore CoE %",donut)} '
          f'{ui.card("CoE by trimester",trend,"Commenced actual vs not-yet-commenced proposed")}'
          f'{ui.card("Active CoE by course",course_bars+ui.card("Risk level distribution",risk_bars))}</div>'
          f'<div class="grid" style="grid-template-columns:1fr 1fr 1fr;margin-top:14px">'
          f'{ui.card("Top 10 nationalities",nat_bars)}{ui.card("CoE status breakdown",status_bars)}'
          f'{ui.card("Top 10 agents by active students",agent_bars,"Synthetic Agent 001 style labels")}</div>')
    return page("CoE Compliance","Status, intake and student mix across CoE records","CoE compliance",
                [("Course",list(COURSES)),("Year",[str(y) for y in sorted({o["StartDate"].year for o in t["fact_offer"]})])],
                "Risk is High for cancelled or deferred records, Medium for approved records, and Low for commenced records.",kpis,body)

def intake_page(t):
    offers=m.dedupe_offers(t["fact_offer"],m.today_fixed())
    years=sorted({o["StartDate"].year for o in offers})
    by_term=defaultdict(Counter); outcomes=defaultdict(Counter); natterm=defaultdict(Counter)
    student={s["StudentId"]:s for s in t["dim_student"]}
    coe_by_student={c["StudentId"]:c for c in t["fact_coe"]}
    for o in offers:
        label=intake_label(o["StartDate"]); tri=label[:2]; year=label[3:]
        by_term[(year,tri)][o["CourseCode"]]+=1
        c=coe_by_student.get(o["StudentId"]); oc=outcome(c) if c else "No CoE"
        outcomes[label][oc]+=1
        nat=student.get(o["StudentId"],{}).get("Nationality","Unknown")
        natterm[nat][tri]+=1
    periods=sorted(by_term,key=lambda x:(x[0],x[1]))
    labels=[f"{tri} {year}" for year,tri in periods]
    # draw clustered course bars in SVG with one group per intake period
    yearly=defaultdict(Counter)
    for o in offers:
        label=intake_label(o["StartDate"])
        yearly[int(label[3:])][label[:2]]+=1
    grouped=ui.grouped_vbars([str(y) for y in years],
                             [(tri,[yearly[y][tri] for y in years],col) for tri,col in [("T1",BRAND),("T2",ui.TEAL),("T3",ui.AMBER)]],
                             width=880,height=250)
    grouped += ui.legend([("Trimester 1",BRAND),("Trimester 2",ui.TEAL),("Trimester 3",ui.AMBER)])
    outcome_names=["Studying","Not started yet","Left after starting","Cancelled before start","No CoE"]
    stacked=ui.stacked_100([(lab,outcomes[lab]) for lab in labels],[(n,[ui.TEAL,ui.AMBER,ui.RED,ui.GREY,BRAND][i]) for i,n in enumerate(outcome_names)],width=760,label_w=100)+ui.legend([(n,[ui.TEAL,ui.AMBER,ui.RED,ui.GREY,BRAND][i]) for i,n in enumerate(outcome_names)])
    outcomes_order=["Studying","Not started yet","Left after starting","Cancelled before start","No CoE"]
    heatrows=[]
    for course in COURSES:
        counts=Counter()
        for o in offers:
            if o["CourseCode"] != course: continue
            coe=coe_by_student.get(o["StudentId"])
            counts[outcome(coe) if coe else "No CoE"] += 1
        heatrows.append([course]+[counts[name] for name in outcomes_order])
    heat_max=max((v for row in heatrows for v in row[1:]),default=1) or 1
    heatmap=ui.table(["Course"]+outcomes_order,heatrows,numeric=tuple(range(1,len(outcomes_order)+1)),
                     colour_cols={j:lambda v:ui.heat(v,0,heat_max) for j in range(1,len(outcomes_order)+1)})
    nats=sorted(natterm,key=lambda n:-sum(natterm[n].values()))[:10]
    matrixrows=[[n]+[natterm[n][tri] for tri in ("T1","T2","T3")]+[sum(natterm[n].values())] for n in nats]
    matrix=ui.table(["Nationality","T1","T2","T3","Total"],matrixrows,numeric=(1,2,3,4),total=["Total"]+[sum(r[i] for r in matrixrows) for i in range(1,5)])
    counts=Counter(intake_label(o["StartDate"])[0:2] for o in offers)
    kpis=[("Total course intakes",f"{len(offers):,}","de-duplicated course rows",BRAND),
          ("Trimester 1",str(counts["T1"]),"course starts",ui.TEAL),("Trimester 2",str(counts["T2"]),"course starts",ui.AMBER),
          ("Trimester 3",str(counts["T3"]),"course starts",ui.RED)]
    body=(f'<div class="grid" style="grid-template-columns:1.4fr 1fr">{ui.card("Course intakes by year and trimester",grouped)}{ui.card("Course x Outcome",heatmap)}</div>'
          f'<div class="grid" style="grid-template-columns:1fr 1fr;margin-top:14px">{ui.card("Outcome mix by intake period",stacked)}{ui.card("Nationality x trimester",matrix,"Top 10 nationalities with totals")}</div>')
    return page("Intake by Trimester","Course starts grouped into teaching periods","Intake",
                [("Year",[str(y) for y in years])],"Intake is derived from synthetic offer start dates.",kpis,body)

PAGES = [("01_definitions", definitions_page), ("02_offer_enrolment_lifecycle", offer_page),
         ("03_coe_compliance", compliance_page), ("04_intake_trimester", intake_page),
         ("05_demographics", demographics_page), ("06_recruitment_conversion", conversion_page),
         ("07_retention_attrition", attrition_page)]


def main():
    t = warehouse.read_model(warehouse.build())
    for name, build in PAGES:
        ui.save_png(build(t), OUT / "html" / f"{name}.html", OUT / f"{name}.png")


if __name__ == "__main__":
    main()

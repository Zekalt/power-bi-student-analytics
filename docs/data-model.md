# Data model and KPI definitions

## Demo star schema

```mermaid
erDiagram
    dim_agent ||--o{ dim_student : "recruits"
    dim_student ||--o{ fact_offer : "receives"
    dim_student ||--o{ fact_coe : "holds"
    dim_student ||--o{ fact_subject_result : "earns"

    dim_agent { string AgentId PK
                string AgentName }
    dim_student { string StudentId PK
                  string AgentId FK
                  string Nationality
                  date BirthDate }
    fact_offer { int OfferRowId PK
                 string OfferId
                 string StudentId FK
                 string CourseCode
                 date StartDate
                 date EndDate
                 string OfferStatus
                 string Stage }
    fact_coe { string CoeId PK
               string StudentId FK
               string CourseCode
               string CoeStatus
               bool Commenced
               date EndDate
               string Location
               string RiskLevel }
    fact_subject_result { string StudentId FK
                          string SubjectCode
                          string Term
                          string Grade }
```

Model conventions I use:
- **Relationships:** many-to-one, single direction, from facts to dimensions. They are built in the model view, not as Power Query merges, so each table keeps its own grain.
- **No auto-detect:** I delete auto-detected relationships after loading. In the original model, auto-detect created a wrong direct path that caused ambiguity.
- **Grain is written down for every fact:** an offer **row** is not an offer (package offers have several rows), and a CoE is not a student.
- **Lifecycle funnel:** application stages are seeded as 15% Application, 15% Assessed, 15% Offered, 10% Accepted, 25% Commenced, 10% Graduated, 5% Withdrawn, 3% Deferred and the remainder Cancelled. The assessed population is 85%; graduated students are 25% of the commenced, graduated and withdrawn group.
- **Graduation:** a CoE is graduated when its generated status is Graduated and its generated course end date is before the fixed 22/10/2026 report date.
- **CoE location:** generated independently at 75% Onshore / 25% Offshore; each record receives one location.
- **CoE risk:** High for Cancelled or Deferred, Medium for Approved, Low for Studying or Graduated. This is an explicit synthetic rule, separate from status counts.

In the real environment, students could not be matched across the three source systems by a shared ID. The join used the LMS `idnumber` field. 526 students were verified in all three systems.

## KPI definitions

| KPI | Definition | Why it is defined this way |
|---|---|---|
| Offers | Distinct `OfferId` | Package offers (e.g. English + degree) create several rows per offer |
| Current / past / future offer | Each offer row is compared with today's date. Priority: current > past > future. Within a segment, the latest start date wins | Gives one row per offer that describes where the student is now. Checked for ties: 0 on the real data |
| Cancelled share | Cancelled CoEs / all CoEs | Shown only for context |
| **True attrition** | Students who **commenced** and then cancelled / students who commenced | The "Cancelled" figure mostly counts students who never started |
| Pass rate | Passing grades / graded results | Per agent, per course or per term |
| **Reliable agent** | ≥ 10 graded results **and** ≥ 3 distinct students | A student's subjects are correlated, so 20 results from one or two students is not a meaningful sample |
| Agent RAG | Insufficient data if not reliable, otherwise Red below 70%, Amber below 85%, Green from 85% | Thresholds used on the live page (a management choice) |
| Coverage | Students of reliable agents / all graded students | Leading with "x% of students covered" says more than "54 of 167 agents" |
| Age group | Age at **course start** (not today): <20, 20-24, …, 35-39, +40, Check | Age today drifts every year and changes historic reports |

## Data-quality checks used

- Dates stored as text (dd/mm/yyyy) are parsed day-first.
- Current-student count: a "max start date" rule missed students on multi-row pathways. The time-aware segment rule fixed this (in the real data, 23 students were being missed).
- Reissued CoEs and future-dated pathway rows are flagged, not deleted.
- When a fix doesn't clear a refresh error, check **Manage relationships** for a second relationship on the same column.

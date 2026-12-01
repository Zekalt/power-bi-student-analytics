# Model and measure index

The model relationships below are transcribed from the supplied report metadata. The repository demo uses a smaller synthetic SQLite schema.

```mermaid
erDiagram
  Offer_Detail }o--|| Conversation_History : "CohortKey to CohortKey"
  Offer_Detail }o--|| Conversation_Auto : "CohortKey to CohortKey"
  Conversion }o--|| Conversation_Auto : "Version to Version"
  Conversion }o--|| Conversation_History : "Offers to Offers"
  ReportData_Course_Status_2 }o--|| LocalDateTable_2c08406f-7e80-4cbc-ae76-81f92ecfc732 : "Visa Expiry to Date"
  ReportData_Course_Status_2 }o--|| LocalDateTable_03d9a701-0f8a-41b6-bb6f-22e035401f2f : "DoB to Date"
  ReportData_Course_Status_2 }o--|| LocalDateTable_aa422f5c-ab45-43fe-9967-02d104ec901a : "Start Date to Date"
  ReportData_Course_Status_2 }o--|| LocalDateTable_2008854d-764c-412e-b9bc-e8db0f4f33e6 : "Finish Date to Date"
```

## Complete source DAX coverage

Every source measure, calculated column and calculated table is included. Measures are grouped by source table; agent and at-risk-by-agent measures are in the handover agent file. Source table names and measure logic are retained, and external model names are anonymised.

### Measures

| DAX file | Measures | Source table |
|---|---:|---|
| `dax/coe_and_student.dax` | 11 | `CoE and Student` |
| `dax/subject_enrolment_grade.dax` | 21 | `Subject_Enrolment_Grade` |
| `dax/reportdata_course_status.dax` | 12 | `ReportData_Course_Status` |
| `dax/offer_database.dax` | 23 | `Offer Database` |
| `dax/conversion.dax` | 3 | `Conversion` |
| `dax/offer_detail.dax` | 9 | `Offer_Detail` |
| `dax/progression.dax` | 5 | `Progression` |
| `dax/firstyear.dax` | 5 | `FirstYear` |
| `dax/returnrate.dax` | 1 | `ReturnRate` |
| `dax/reportdata_course_status_2.dax` | 41 | `ReportData_Course_Status 2` |
| `_PRIVATE_handover/ref_student/agent_measures_for_marketing.dax` | 25 | Agent / at-risk measures |

**Coverage:** 156 source measures = 131 repo measures + 25 agent measures; 165 calculated columns; 28 calculated tables.

Calculated columns are grouped by source table in `dax/calculated_columns.dax` (165 total). Calculated tables are grouped by source table in `dax/calculated_tables.dax` (28 total).

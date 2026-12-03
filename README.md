# Student analytics dashboard

*The page images are exported from my real Power BI report. Before exporting, I pointed every query at anonymised copies of the source exports: student IDs, names, agents and contact details are replaced, about 8% of students are removed and the numbers are shifted, so no figure on these pages is real.*

I built this dashboard to follow a student journey from application through enrolment and progression. The repo uses generated records and generic course codes so the examples can be explored without institutional data.

## What the report shows

The lifecycle page follows applications through assessment, acceptance, active enrolment and graduation. Funnel stages use nested populations, so later counts cannot exceed earlier counts. The CoE and intake pages show status, start periods and student mix. Demographics and recruitment conversion add context by course, nationality and trimester. Retention follows cohorts from their first observed study period.

The Python demo in this repo runs on its own smaller generated sample. With the default seed and 22 October 2026 report date, it has 500 applications, 425 assessed, 200 students who commenced, graduated or withdrew, 125 currently studying and 50 graduates. Those 50 graduates are 25% of the became-student group. CoE location and risk fields are generated for every record; the location split varies slightly around 75% Onshore and 25% Offshore.

**The attrition denominator matters.** A cancellation count can include students who never commenced. The report separates pre-start cancellations from students who commenced and later left; attrition is left students divided by commenced students.

**Offer rows are not offers.** Pathway records can have more than one course row. The model collapses rows to the current offer record using a time-aware segment rule.

## How the data gets in

Generated student-system exports are written to `sample-data/inbox/`, loaded into a small SQLite warehouse, then queried by the renderer. The sample data is synthetic throughout.

```mermaid
flowchart LR
    A[Generated exports] --> B[Inbox] --> C[Warehouse loader]
    C --> D[Model tables] --> E[Python metrics] --> F[Seven report pages]
```

## Pages

![Offer enrolment lifecycle](screenshots/02_offer_enrolment_lifecycle.png)

<table>
<tr><td width="50%"><a href="screenshots/01_definitions.png"><img src="screenshots/01_definitions.png" alt="Definitions"></a><br><b>Definitions.</b> Metric rules and colour key.</td><td width="50%"><a href="screenshots/02_offer_enrolment_lifecycle.png"><img src="screenshots/02_offer_enrolment_lifecycle.png" alt="Offer lifecycle"></a><br><b>Offer enrolment lifecycle.</b> Application stages, offers and intake patterns.</td></tr>
<tr><td width="50%"><a href="screenshots/03_coe_compliance.png"><img src="screenshots/03_coe_compliance.png" alt="CoE compliance"></a><br><b>CoE compliance.</b> Status, course and nationality summaries.</td><td width="50%"><a href="screenshots/04_intake_trimester.png"><img src="screenshots/04_intake_trimester.png" alt="Intake by trimester"></a><br><b>Intake by trimester.</b> Starts by year and course.</td></tr>
<tr><td width="50%"><a href="screenshots/05_demographics.png"><img src="screenshots/05_demographics.png" alt="Demographics"></a><br><b>Demographics.</b> Nationality, gender, age and course.</td><td width="50%"><a href="screenshots/06_recruitment_conversion.png"><img src="screenshots/06_recruitment_conversion.png" alt="Recruitment conversion"></a><br><b>Recruitment conversion.</b> CoE funnel, intake outcomes and nationality rates.</td></tr>
<tr><td width="50%"><a href="screenshots/07_retention_attrition.png"><img src="screenshots/07_retention_attrition.png" alt="Retention and attrition"></a><br><b>Retention and attrition.</b> Return rates and cohort progression.</td><td></td></tr>
</table>

## Run it

```bash
python src/generate_data.py
python src/run_demo.py
python -m unittest discover -s tests -v
python src/render_pages.py
```

The agent reliability rules remain documented in `docs/` and are planned for a separate marketing project.

The supplied model DAX is indexed in [`docs/model.md`](docs/model.md): all 156 measures, 165 calculated columns and 28 calculated tables are included. Agent and at-risk-by-agent measures are kept in the handover agent file; external model names are anonymised.

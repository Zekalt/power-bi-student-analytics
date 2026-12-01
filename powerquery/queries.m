// Source paths are placeholders. Keep the remaining transformation steps from the supplied query definitions.

// Query: CoE and Student
let
  Source = Excel.Workbook(File.Contents("<inbox folder>/coe_and_student.xlsx"), null, false),
  #"CoE and Student Export_sheet" = Source{[Item = "CoE and Student Export", Kind = "Sheet"]}[Data],
  #"Filter null and whitespace" = each List.Select(_, each _ <> null and (not (_ is text) or Text.Trim(_) <> "")),
  #"Removed bottom rows" = Table.RemoveLastN(#"CoE and Student Export_sheet", each try List.IsEmpty(List.Skip(#"Filter null and whitespace"(Record.FieldValues(_)), 1)) otherwise false),
  #"Removed top rows" = Table.Skip(#"Removed bottom rows", each try List.IsEmpty(List.Skip(#"Filter null and whitespace"(Record.FieldValues(_)), 1)) otherwise false),
    #"Promoted Headers" = Table.PromoteHeaders(#"Removed top rows", [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"Provider Code", type text}, {"COE Code", type text}, {"COE Status", type text}, {"COE Type", type text}, {"Principal CoE", type text}, {"Immigration Post", type text}, {"Provider Student ID", type text}, {"MARA/ Overseas Education Agent Id", Int64.Type}, {"Agent Name", type text}, {"Agent Business Phone", type text}, {"Agent Mobile Phone", type text}, {"Contact Channel", type text}, {"Courtesy Title", type text}, {"First Name", type text}, {"Second Name", type text}, {"Family Name", type text}, {"Gender", type text}, {"Date Of Birth", type date}, {"Country Of Birth", type text}, {"Nationality", type text}, {"Country Of Passport", type text}, {"Passport Number", type text}, {"Contact Channel", type text}, {"Mobile", Int64.Type}, {"Phone", type text}, {"Student Address Line 1", type text}, {"Student Address Line 2", type text}, {"Student Address Line 3", type text}, {"Student Address Line 4", type text}, {"Student Address Locality", type text}, {"Student Address State", type text}, {"Student Address Country", type text}, {"Student Address Post Code", Int64.Type}, {"ProviderArrangedHealthCover (OSHC)", type text}, {"OSHC Start Date", type any}, {"OSHC End Date", type any}, {"OSHC Provider", type text}, {"English Test Exemption Reason", type text}, {"English Test Type", type text}, {"English Test Score", type number}, {"English Test Date", type date}, {"Other Form Of Testing", type text}, {"Other Form Of Testing Comments", type text}, {"Provider Confirmed Study Commencement", type text}, {"Course Code", type text}, {"Course Name", type text}, {"Course Sector", type text}, {"Is Dual Qualification", Int64.Type}, {"Broad Field Of Education 1", type text}, {"Narrow Field Of Education 1", type text}, {"Detailed Field Of Education 1", type text}, {"Broad Field Of Education 2", type text}, {"Narrow Field Of Education 2", type text}, {"Detailed Field Of Education 2", type text}, {"Course Level", type text}, {"VET National Code", type text}, {"Foundation Studies", Int64.Type}, {"Work Component", Int64.Type}, {"Work Component Hrs/ Wk", Int64.Type}, {"Work Component Weeks", Int64.Type}, {"Work Component Total Hours", Int64.Type}, {"Course Language", type text}, {"Duration In Weeks", Int64.Type}, {"Current Total Course Fee", type number}, {"Proposed Start Date", type date}, {"Proposed End Date", type date}, {"Actual Start Date", type date}, {"Actual End Date", type date}, {"Total Course Fee", Int64.Type}, {"Prepaid Course Fee", Int64.Type}, {"Visa Granted", type text}, {"Visa Grant Status", type text}, {"Visa Grant Number", Int64.Type}, {"Visa Non  Grant Status", type text}, {"Visa Non Grant Action Date", type date}, {"Visa Effective Date", type date}, {"Visa End Date", type date}, {"COE Created Date", type datetime}, {"Created By", type text}, {"COE Last Updated", type datetime}, {"Enrolment Comments", type text}, {"Student Comments", type text}, {"Location Name", type text}, {"Active Location", type text}}),
    #"Replaced Value" = Table.ReplaceValue(#"Changed Type","","No Agent",Replacer.ReplaceValue,{"Agent Name"}),
    #"Added Custom" = Table.AddColumn(#"Replaced Value", "StartUsed", each if [Actual Start Date] <> null then [Actual Start Date] else [Proposed Start Date]),
    #"Added Custom1" = Table.AddColumn(#"Added Custom", " IntakeQuarter", each Number.ToText(Date.Year([StartUsed])) & "Q" & Number.ToText(Date.QuarterOfYear([StartUsed]))),
    #"Added Custom2" = Table.AddColumn(#"Added Custom1", "IntakeQuarterSor", each Date.Year([StartUsed]) * 10 + Date.QuarterOfYear([StartUsed])),
    #"Added Custom3" = Table.AddColumn(#"Added Custom2", "IntakeType", each if [Actual Start Date] <> null then "Current" else "Future"),
    #"Added Custom4" = Table.AddColumn(#"Added Custom3", "IntakeTrimester", each let
    IsPQP = Text.Contains([Course Name], "PQP"),
    M = Date.Month([StartUsed]),
    TriLabel =
        if IsPQP and List.Contains({12,1,2}, M) then "T1"
        else if IsPQP and List.Contains({3,4,5}, M) then "T2"
        else if IsPQP and List.Contains({6,7,8}, M) then "T3"
        else if IsPQP then "Other"
        else if List.Contains({1,2,3,4,5}, M) then "T1"
        else if List.Contains({6,7,8,9}, M) then "T2"
        else if List.Contains({10,11,12}, M) then "T3"
        else "Other",
    YearAdj = if IsPQP and M = 12 then Date.Year([StartUsed]) + 1 else Date.Year([StartUsed])
in
    Number.ToText(YearAdj) & TriLabel),
    #"Added Custom5" = Table.AddColumn(#"Added Custom4", "IntakeTrimesterSort", each let
    IsPQP = Text.Contains([Course Name], "PQP"),
    M = Date.Month([StartUsed]),
    TriNum =
        if IsPQP and List.Contains({12,1,2}, M) then 1
        else if IsPQP and List.Contains({3,4,5}, M) then 2
        else if IsPQP and List.Contains({6,7,8}, M) then 3
        else if IsPQP then 4
        else if List.Contains({2,3,4,5}, M) then 1
        else if List.Contains({6,7,8,9}, M) then 2
        else if List.Contains({10,11,12}, M) then 3
        else 4,
    YearAdj = if IsPQP and M = 12 then Date.Year([StartUsed]) + 1 else Date.Year([StartUsed])
in
    YearAdj * 10 + TriNum),
    #"Merged Queries" = Table.NestedJoin(#"Added Custom5", {"Provider Student ID"}, ReportData_Course_Status, {"StudentId"}, "ReportData_Course_Status", JoinKind.LeftOuter),
    #"Expanded ReportData_Course_Status" = Table.ExpandTableColumn(#"Merged Queries", "ReportData_Course_Status", {"StudentId", "CourseID"}, {"ReportData_Course_Status.StudentId", "ReportData_Course_Status.CourseID"})
in
    #"Expanded ReportData_Course_Status"


// Query: Subject_Enrolment_Grade
let
    Source = Excel.Workbook(File.Contents("<inbox folder>/subject_enrolment_grade.xlsx"), null, true),
    ReportData_Sheet = Source{[Item="ReportData",Kind="Sheet"]}[Data],
    #"Promoted Headers" = Table.PromoteHeaders(ReportData_Sheet, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"Campus Name", type text}, {"StudentId", type text}, {"FirstName", type text}, {"LastName", type text}, {"Origin", type text}, {"Email", type text}, {"Mobile", Int64.Type}, {"CollegeEmail", type text}, {"DoB", type date}, {"CourseID", type text}, {"CourseName", type text}, {"CourseAttempt", Int64.Type}, {"StartDate", type date}, {"FinishDate", type date}, {"AgentName", type text}, {"Status", type text}, {"CourseMajor", type text}, {"SubjectID", type text}, {"SubjectName", type text}, {"SubAttempt", Int64.Type}, {"Batch", type text}, {"Semester", type text}, {"Subject_Startdate", type date}, {"CensusDate", type date}, {"SubjectCompletionDate", type date}, {"SubjectWithdrawalDate", type text}, {"Subject_Finishdate", type date}, {"Competency", type text}, {"Grade", type text}, {"Marks", type number}, {"UnitDetails", type text}, {"Account Manager", type text}, {"CourseEnrolmentID", Int64.Type}}),
    #"Filtered Rows" = Table.SelectRows(#"Changed Type", each ([Grade] <> "Ex") and ([CensusDate] <> null)),
    #"Changed Type1" = Table.TransformColumnTypes(#"Filtered Rows",{{"StartDate", type text}}),
    Cohort = Table.AddColumn(#"Changed Type1", "Cohort", each let
    d = Date.FromText([StartDate]),
    term = if Date.Month(d) >= 9 then "T3"
           else if Date.Month(d) >= 6 then "T2"
           else "T1"
in
    Text.From(Date.Year(d)) & " " & term),
    CensusYear = Table.AddColumn(Cohort, "CensusYear", each Date.Year([CensusDate])),
    CensusMonth = Table.AddColumn(CensusYear, "CensusMonth", each Date.MonthName([CensusDate])),
    #"Added PeriodKey" = Table.AddColumn(CensusMonth, "PeriodKey", each [CensusYear]*100 + List.PositionOf({"January","February","March","April","May","June","July","August","September","October","November","December"}, [CensusMonth]) + 1),
    #"Grouped" = Table.Group(#"Added PeriodKey", {"Cohort", "CourseID"}, {{"AllRows", each _, type table}}),
    #"Added Rank" = Table.AddColumn(#"Grouped", "RankedRows", each let distinctPeriods = List.Sort(List.Distinct([AllRows][PeriodKey])), withRank = Table.AddColumn([AllRows], "RelativePeriod", each List.PositionOf(distinctPeriods, [PeriodKey])) in withRank),
    #"Expanded" = Table.ExpandTableColumn(#"Added Rank", "RankedRows", List.RemoveItems(Table.ColumnNames(#"Added PeriodKey"), {"Cohort", "CourseID"}) & {"RelativePeriod"}),
    #"Added Conditional Column" = Table.AddColumn(Expanded, "Calculated Grade", each if [Marks] >= 84.99 then "HD" else if [Marks] >= 74.99 then "D" else if [Marks] >= 64.99 then "CR" else if [Marks] >= 49.99 then "P" else "F"),
    #"Reordered Columns" = Table.ReorderColumns(#"Added Conditional Column",{"Campus Name", "StudentId", "FirstName", "LastName", "Origin", "Email", "Mobile", "CollegeEmail", "DoB", "CourseID", "CourseName", "CourseAttempt", "StartDate", "FinishDate", "AgentName", "Status", "CourseMajor", "SubjectID", "SubjectName", "SubAttempt", "Batch", "Semester", "Subject_Startdate", "CensusDate", "SubjectCompletionDate", "SubjectWithdrawalDate", "Subject_Finishdate", "Competency", "Grade", "Marks", "Calculated Grade", "UnitDetails", "Account Manager", "CourseEnrolmentID"}),
    #"Added Conditional Column1" = Table.AddColumn(#"Reordered Columns", "WW GRADE", each if [Grade] = "WW" then "WW" else if [Marks] >= 84.99 then "HD" else if [Marks] >= 74.99 then "D" else if [Marks] >= 64.99 then "CR" else if [Marks] >= 49.99 then "P" else "F"),
    #"Reordered Columns1" = Table.ReorderColumns(#"Added Conditional Column1",{"Campus Name", "StudentId", "FirstName", "LastName", "Origin", "Email", "Mobile", "CollegeEmail", "DoB", "CourseID", "CourseName", "CourseAttempt", "StartDate", "FinishDate", "AgentName", "Status", "CourseMajor", "SubjectID", "SubjectName", "SubAttempt", "Batch", "Semester", "Subject_Startdate", "CensusDate", "SubjectCompletionDate", "SubjectWithdrawalDate", "Subject_Finishdate", "Competency", "Grade", "Marks", "Calculated Grade", "WW GRADE", "UnitDetails", "Account Manager", "CourseEnrolmentID"}),
    #"Filtered Rows1" = Table.SelectRows(#"Reordered Columns1", each ([Grade] <> "Enrolled" and [Grade] <> "Ex")),
    #"Merged Queries" = Table.NestedJoin(#"Filtered Rows1", {"StudentId"}, #"Removed Dublicated Column", {"StudentId"}, "Removed Dublicated Column", JoinKind.LeftOuter),
    #"Expanded Removed Dublicated Column" = Table.ExpandTableColumn(#"Merged Queries", "Removed Dublicated Column", {"Gender", "Nationality"}, {"Removed Dublicated Column.Gender", "Removed Dublicated Column.Nationality"}),
    #"Filtered Rows2" = Table.SelectRows(#"Expanded Removed Dublicated Column", each ([StudentId] <> "student systemxxxxx")),
    #"Added Custom" = Table.AddColumn(#"Filtered Rows2", "UNIQUE KEY", each [StudentId]&[SubjectID]&[Semester]),
    #"Merged Queries1" = Table.NestedJoin(#"Added Custom", {"UNIQUE KEY"}, #"AF list Old", {"UNIQUE KEY"}, "Table1", JoinKind.LeftOuter),
    #"Expanded Table1" = Table.ExpandTableColumn(#"Merged Queries1", "Table1", {"Final Grade"}, {"Table1.Final Grade"}),
    #"Added Conditional Column2" = Table.AddColumn(#"Expanded Table1", "AF GRADE", each if [Grade] = "WW" then "WW" else if [Grade] = "AF" then "AF" else if [Table1.Final Grade] = "AF" then "AF" else if [Marks] >= 84.99 then "HD" else if [Marks] >= 74.99 then "D" else if [Marks] >= 64.99 then "CR" else if [Marks] >= 49.99 then "P" else "F"),
    #"Added Custom1" = Table.AddColumn(#"Added Conditional Column2", "GradeOrder", each if [AF GRADE] = "HD" then 1
else if [AF GRADE] = "D" then 2
else if [AF GRADE] = "CR" then 3
else if [AF GRADE] = "P" then 4
else if [AF GRADE] = "F" then 5
else if [AF GRADE] = "AF" then 6
else if [AF GRADE] = "WW" then 7
else 99),
  Custom = Table.AddColumn(#"Added Custom1", "Removed Dublicated Column.Age", each
let s = Date.FromText([StartDate]), d = [DoB]
in if d = null then null
else Date.Year(s) - Date.Year(d)
- (if Date.Month(s)*100 + Date.Day(s) < Date.Month(d)*100 + Date.Day(d) then 1 else 0), Int64.Type),
  #"Custom 1" = Table.AddColumn(Custom, "Removed Dublicated Column.Age Group", each
if [Removed Dublicated Column.Age] = null then "Check"
else if [Removed Dublicated Column.Age] < 20 then "<20"
else if [Removed Dublicated Column.Age] < 25 then "20-24"
else if [Removed Dublicated Column.Age] < 30 then "25-29"
else if [Removed Dublicated Column.Age] < 35 then "30-34"
else if [Removed Dublicated Column.Age] < 40 then "35-39"
else "+40", type text)  
in
    #"Custom 1"


// Query: ReportData_Course_Status
let
    Source = Excel.Workbook(File.Contents("<inbox folder>/reportdata_course_status.xlsx"), null, true),
    ReportData_Sheet = Source{[Item="ReportData",Kind="Sheet"]}[Data],
    #"Promoted Headers" = Table.PromoteHeaders(ReportData_Sheet, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"EntityName", type text}, {"Campus Name", type text}, {"StudentId", type text}, {"USI", type text}, {"Name", type text}, {"FirstName", type text}, {"LastName", type text}, {"Gender", type text}, {"EngTestScore", type text}, {"VisaType", type text}, {"Visa Expiry", type date}, {"DoB", type date}, {"PassportNo", type text}, {"Student Status", type text}, {"CourseID", type text}, {"CourseName", type text}, {"Course_template", type text}, {"CourseAttempt", Int64.Type}, {"Admission Staff", type text}, {"AgentName", type text}, {"Start Date", type date}, {"Finish Date", type date}, {"Status", type text}, {"Promotion Name", type text}, {"AVETMISS_Claim", type text}, {"AccountManager", type text}, {"Employer_Name", type text}, {"Nationality", type text}, {"Email", type text}, {"College Email", type text}, {"StreetAddress", type text}, {"Suburb", type text}, {"State", type text}, {"Postcode", Int64.Type}, {"Country", type text}, {"Phone", Int64.Type}, {"Mobile", type text}}),
    #"Added Custom" = Table.AddColumn(#"Changed Type", "Age", each if [DoB] = null or [Start Date] = null then null else Date.Year([Start Date]) - Date.Year([DoB]) - (if Date.Month([Start Date])*100 + Date.Day([Start Date]) < Date.Month([DoB])*100 + Date.Day([DoB]) then 1 else 0)),
    #"Filtered Rows1" = Table.SelectRows(#"Added Custom", each true),
    #"Changed Type1" = Table.TransformColumnTypes(#"Filtered Rows1",{{"Age", Int64.Type}}),
    #"Added Conditional Column" = Table.AddColumn(#"Changed Type1", "Age Group", each if [Age] = null then "Check" else if [Age] < 20 then "<20" else if [Age] < 25 then "20-24" else if [Age] < 30 then "25-29" else if [Age] < 35 then "30-34" else if [Age] < 40 then "35-39" else "+40", type text),
    #"Filtered Rows" = Table.SelectRows(#"Added Conditional Column", each ([StudentId] <> "student systemxxxxx" and [StudentId] <> "Test123") and ([Status] = "Current Student"))
in
    #"Filtered Rows"


// Query: Offer Database
let
    Source = Excel.Workbook(File.Contents("<inbox folder>/offer_database.xlsx"), null, true),
    ReportData_Sheet = Source{[Item="ReportData",Kind="Sheet"]}[Data],
    #"Promoted Headers" = Table.PromoteHeaders(ReportData_Sheet, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"Campus Name", type text}, {"DateApplied", type date}, {"Date Approved", type date}, {"Stage", type text}, {"Studentid", type text}, {"OfferID", Int64.Type}, {"Name", type text}, {"DOB", type date}, {"Nationality", type text}, {"Email", type text}, {"Address", type text}, {"State/Province", type text}, {"Phone", type text}, {"Mobile", type text}, {"Student_Type", type text}, {"CourseID", type text}, {"CourseName", type text}, {"Courseattempt", Int64.Type}, {"AgentName", type text}, {"AgentContact", type text}, {"Agent_Manager", type text}, {"StartDate", type date}, {"FinishDate", type date}, {"Status", type text}, {"Tracking Status", type text}, {"CoENo", type text}, {"Duration Week", Int64.Type}, {"CourseNormalFee", Int64.Type}, {"CourseActualFee", type number}, {"EnrolFee", Int64.Type}, {"MaterialFee", Int64.Type}, {"UpfrontFee", type number}, {"AccountManager", type text}, {"SpecialCondition", type text}, {"Admission Staff", type text}}),
    #"Changed Type with Locale" = Table.TransformColumnTypes(#"Changed Type", {{"StartDate", type date}}, "en-AU"),
    #"Changed Type with Locale1" = Table.TransformColumnTypes(#"Changed Type with Locale", {{"DateApplied", type date}}, "en-AU"),
    #"Sorted Rows" = Table.Sort(#"Changed Type with Locale1",{{"StartDate", Order.Descending}}),
    #"Duplicated Column" = Table.DuplicateColumn(#"Sorted Rows", "OfferID", "OfferID - Copy"),
    #"Changed Type1" = Table.TransformColumnTypes(#"Duplicated Column",{{"OfferID - Copy", type text}})
in
    #"Changed Type1"


// Query: Conversation_History
let
    Source = Excel.Workbook(File.Contents("<inbox folder>/conversation_history.xlsx"), null, true),
    Data = Source{[Item="Conv_History", Kind="Table"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Data, {{"Intake", type text}, {"CohortKey", Int64.Type}, {"Version", type text}, {"Offers", Int64.Type}, {"NoConversion", Int64.Type}, {"CoE", Int64.Type}, {"Starts", Int64.Type}, {"VisaRefusal", Int64.Type}, {"Withdrawn", Int64.Type}, {"Deferred", Int64.Type}, {"EnrolAfterCensus", Int64.Type}})
in
    #"Changed Type"


// Query: Conversation_Auto
let
    Source = Excel.Workbook(File.Contents("<inbox folder>/conversation_auto.xlsx"), null, true),
    ReportData_Sheet = Source{[Item="ReportData",Kind="Sheet"]}[Data],
    #"Promoted Headers" = Table.PromoteHeaders(ReportData_Sheet, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"StartDate", type date}, {"Status", type text}, {"CourseID", type text}, {"Duration Week", Int64.Type}}),
    #"Added Cohort" = Table.AddColumn(#"Changed Type", "Intake", each
        if Date.Month([StartDate]) >= 9 then "T3 " & Text.From(Date.Year([StartDate]))
        else if Date.Month([StartDate]) >= 6 then "T2 " & Text.From(Date.Year([StartDate]))
        else "T1 " & Text.From(Date.Year([StartDate])), type text),
    #"Filtered Rows" = Table.SelectRows(#"Added Cohort", each [CourseID] <> "PQP" and [Duration Week] > 15),
    #"Added CohortKey" = Table.AddColumn(#"Filtered Rows", "CohortKey", each Date.Year([StartDate]) * 10 + Number.From(Text.Middle([Intake], 1, 1)), Int64.Type),

    // DONEM SECIMI: sadece burayi degistir (T3 2026 = 20263)
    #"Filtered Term" = Table.SelectRows(#"Added CohortKey", each [CohortKey] = 20263),

    NoConvList = {"Expired Offer", "New Application Request", "Offered", "Pending", "ReConsider", "Rejected"},
    StartList  = {"Current Student", "Reported", "Finished", "Graduated", "Completed"},
    Count = (t as table, l as list) => List.Count(List.Select(t[Status], each List.Contains(l, _))),

    #"Grouped Rows" = Table.Group(#"Filtered Term", {"Intake", "CohortKey"}, {
        {"Offers",       each Table.RowCount(_), Int64.Type},
        {"NoConversion", each Count(_, NoConvList), Int64.Type},
        {"Starts",       each Count(_, StartList), Int64.Type},
        {"VisaRefusal",  each Count(_, {"Offshore Visa Refusal"}), Int64.Type},
        {"Withdrawn",    each Count(_, {"Withdrawn"}), Int64.Type},
        {"Deferred",     each Count(_, {"Deferred"}), Int64.Type}
    }),
    #"Added CoE"     = Table.AddColumn(#"Grouped Rows", "CoE", each [Offers] - [NoConversion], Int64.Type),
    #"Added Census"  = Table.AddColumn(#"Added CoE", "EnrolAfterCensus", each 0, Int64.Type),
    #"Added Version" = Table.AddColumn(#"Added Census", "Version", each "Auto", type text)
in
    #"Added Version"


// Query: Conversion
let
    Combined = Table.Combine({Conversation_History, Conversation_Auto}),
    #"Added Other" = Table.AddColumn(Combined, "Other", each [CoE] - [Starts] - [VisaRefusal] - [Withdrawn] - [Deferred], Int64.Type),
    #"Added Label" = Table.AddColumn(#"Added Other", "Intake Label", each
        if [Version] = "Auto" then [Intake] & " (Auto)"
        else if [CohortKey] = 20262 then [Intake] & " (06 Aug)"
        else [Intake], type text),
    #"Added Sort" = Table.AddColumn(#"Added Label", "Intake Sort", each [CohortKey] * 10 + (if [Version] = "Auto" then 1 else 0), Int64.Type),
    #"Selected Columns" = Table.SelectColumns(#"Added Sort", {"Intake Label", "Intake Sort", "Version", "Offers", "CoE", "Starts", "Deferred", "VisaRefusal", "Withdrawn", "Other"})
in
    #"Selected Columns"


// Query: Offer_Detail
let
    Source = Excel.Workbook(File.Contents("<inbox folder>/offer_detail.xlsx"), null, true),
    ReportData_Sheet = Source{[Item="ReportData",Kind="Sheet"]}[Data],
    #"Promoted Headers" = Table.PromoteHeaders(ReportData_Sheet, [PromoteAllScalars=true]),
    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers",{{"Campus Name", type text}, {"DateApplied", type date}, {"Date Approved", type date}, {"Stage", type text}, {"Studentid", type text}, {"OfferID", Int64.Type}, {"Name", type text}, {"DOB", type date}, {"Nationality", type text}, {"Email", type text}, {"Address", type text}, {"State/Province", type text}, {"Phone", type text}, {"Mobile", type text}, {"Student_Type", type text}, {"CourseID", type text}, {"CourseName", type text}, {"Courseattempt", Int64.Type}, {"AgentName", type text}, {"AgentContact", type text}, {"Agent_Manager", type text}, {"StartDate", type date}, {"FinishDate", type date}, {"Status", type text}, {"Tracking Status", type text}, {"CoENo", type text}, {"Duration Week", Int64.Type}, {"CourseNormalFee", Int64.Type}, {"CourseActualFee", type number}, {"EnrolFee", Int64.Type}, {"MaterialFee", Int64.Type}, {"UpfrontFee", type number}, {"AccountManager", type text}, {"SpecialCondition", type text}, {"Admission Staff", type text}}),
    #"Changed Type1" = Table.TransformColumnTypes(#"Changed Type",{{"StartDate", type text}}),
    #"Added Custom" = Table.AddColumn(#"Changed Type1", "Custom", each if Date.Month(Date.FromText([StartDate])) >= 9 then "T3 " & Text.From(Date.Year(Date.FromText([StartDate])))
else if Date.Month(Date.FromText([StartDate])) >= 6 then "T2 " & Text.From(Date.Year(Date.FromText([StartDate])))
else "T1 " & Text.From(Date.Year(Date.FromText([StartDate])))),
    #"Renamed Columns" = Table.RenameColumns(#"Added Custom",{{"Custom", "Cohort"}}),
    #"Filtered Rows" = Table.SelectRows(#"Renamed Columns", each ([CourseID] <> "PQP")),
    #"Filtered Rows1" = Table.SelectRows(#"Filtered Rows", each [Duration Week] > 15),
    #"Added Custom1" = Table.AddColumn(#"Filtered Rows1", "CohortKey", each Date.Year(Date.FromText([StartDate]))*10 + Number.From(Text.Middle([Cohort],1,1))),
    #"Changed Type2" = Table.TransformColumnTypes(#"Added Custom1",{{"CohortKey", Int64.Type}}),

    // DÖNEM SEÇİMİ: sadece burayı değiştir (T3 2026 = 20263)
    #"Filtered Rows2" = Table.SelectRows(#"Changed Type2", each ([CohortKey] = 20263)),

    #"Added Funnel Stage" = Table.AddColumn(#"Filtered Rows2", "Funnel Stage", each if List.Contains({"Expired Offer","New Application Request","Offered","Pending","ReConsider","Rejected"}, [Status]) then "No Conversion"
        else if List.Contains({"Current Student","Reported","Finished","Graduated","Completed"}, [Status]) then "Start"
        else "CoE - not started"),

    // Pivot için sayılabilir 1/0 kolonları
    #"Added Offer"   = Table.AddColumn(#"Added Funnel Stage", "Offer", each 1, Int64.Type),
    #"Added IsCoE"   = Table.AddColumn(#"Added Offer", "IsCoE", each if [Funnel Stage] = "No Conversion" then 0 else 1, Int64.Type),
    #"Added IsStart" = Table.AddColumn(#"Added IsCoE", "IsStart", each if [Funnel Stage] = "Start" then 1 else 0, Int64.Type)
in
    #"Added IsStart"


// Query: FirstYear
let
    Source = Excel.Workbook(File.Contents("<inbox folder>/firstyear.xlsx"), null, true),
    Data = Source{[Item="FirstYear_Attrition", Kind="Table"]}[Data],
    #"Changed Type" = Table.TransformColumnTypes(Data, {{"CohortNo", type text}, {"Cohort", type text}, {"CohortKey", Int64.Type}, {"R1", Int64.Type}, {"R2", Int64.Type}, {"R3", Int64.Type}}),
    #"Added Label" = Table.AddColumn(#"Changed Type", "Cohort Label", each [CohortNo] & ", " & [Cohort], type text)
in
    #"Added Label"


// Query: Progression
let
    Label = (k as number) as text => if k = 20243 then "T3/4 2024" else "T" & Text.From(Number.Mod(k, 10)) & " " & Text.From(Number.IntegerDivide(k, 10)),
    Combined = Table.Combine({Prog_History, Prog_Auto}),
    #"Merged Commenced" = Table.NestedJoin(Combined, {"CohortKey"}, Cohort_History, {"CohortKey"}, "C", JoinKind.LeftOuter),
    #"Expanded Commenced" = Table.ExpandTableColumn(#"Merged Commenced", "C", {"Commenced"}),
    #"Added Cohort" = Table.AddColumn(#"Expanded Commenced", "Cohort", each Label([CohortKey]) & " (n=" & Text.From([Commenced]) & ")", type text),
    #"Added Term" = Table.AddColumn(#"Added Cohort", "Term", each Label([EnrolledTermKey]) &
        (if [Version] = "Auto" then " (Auto)" else if [EnrolledTermKey] = 20262 then " (06 Aug)" else ""), type text),
    #"Added Term Sort" = Table.AddColumn(#"Added Term", "Term Sort", each [EnrolledTermKey] * 10 + (if [Version] = "Auto" then 1 else 0), Int64.Type)
in
    #"Added Term Sort"


// Query: ReturnRate
let
    Label = (k as number) as text => if k = 20243 then "T3/4 2024" else "T" & Text.From(Number.Mod(k, 10)) & " " & Text.From(Number.IntegerDivide(k, 10)),
    Idx = (k as number) as number => Number.IntegerDivide(k, 10) * 3 + Number.Mod(k, 10),
    #"Merged Commenced" = Table.NestedJoin(Prog_History, {"CohortKey"}, Cohort_History, {"CohortKey"}, "C", JoinKind.LeftOuter),
    #"Expanded Commenced" = Table.ExpandTableColumn(#"Merged Commenced", "C", {"Commenced"}),
    #"Added T" = Table.AddColumn(#"Expanded Commenced", "T", each Idx([EnrolledTermKey]) - Idx([CohortKey]), Int64.Type),
    Later = Table.SelectColumns(Table.SelectRows(#"Added T", each [T] > 0), {"CohortKey", "T", "Enrolled", "Commenced"}),
    T0 = Table.AddColumn(Table.AddColumn(Cohort_History, "T", each 0, Int64.Type), "Enrolled", each [Commenced], Int64.Type),
    AllRows = Table.Combine({Later, Table.SelectColumns(T0, {"CohortKey", "T", "Enrolled", "Commenced"})}),
    #"Added Rate" = Table.AddColumn(AllRows, "Rate", each [Enrolled] / [Commenced], type number),
    Cohorts = Table.AddColumn(#"Added Rate", "Series", each Label([CohortKey]), type text),
    AvgGroup = Table.Group(#"Added Rate", {"T"}, {{"Rate", each List.Average([Rate]), type number}, {"n", each Table.RowCount(_), Int64.Type}}),
    AvgRows = Table.AddColumn(Table.AddColumn(Table.SelectRows(AvgGroup, each [n] >= 4), "Series", each "Average", type text), "CohortKey", each 99999, Int64.Type),
    Final = Table.Combine({Table.SelectColumns(Cohorts, {"Series", "CohortKey", "T", "Rate"}), Table.SelectColumns(AvgRows, {"Series", "CohortKey", "T", "Rate"})}),
    #"Added T Label" = Table.AddColumn(Final, "T Label", each if [T] = 0 then "T=0" else "T+" & Text.From([T]), type text)
in
    #"Added T Label"

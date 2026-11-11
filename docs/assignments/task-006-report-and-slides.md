# Task 006: Report scaffold, literature and slide outline

| | |
|---|---|
| Claim it | Assign yourself on the GitHub issue "Task 006: Report scaffold, literature and slide outline" |
| Kind | Writing, not code. It lives in the team's shared report document, not in the repository. |
| Done when | The report has every section below with placeholders, the reference list is started, and the slide outline exists |
| Target | drafted by Tuesday, November 24 |
| Depends on | nothing; start any time. Two people can split it (report and references, slides). |

## Report scaffold
Set up the final report in the document the team is using, with these sections and the placeholders shown in
square brackets:

1. **Title, team, course** (INFO-I 501, Group 5).
2. **Background**: from the proposal; tremor artifact on ECGs and why it could matter.
3. **Methods**: write this now from the proposal, `docs/COHORT_DEFINITION.md`, `docs/ANALYSIS_TABLE.md` and
   `docs/MODELING_PLAN.md`: data sources, case and control definitions (ICD codes), matching (sex, age within 5
   years, up to 3 controls), one ECG per patient, ECG features, tremor features, statistical tests, the two models,
   grouped splits, metrics.
4. **Results**: placeholders only, for example "[Figure 1: cohort flow]", "[Table 1: characteristics by group]",
   "[Table 2: comparisons]", "[Figure 2: ROC curves]", "[N cases] and [N controls]".
5. **Discussion, Limitations, Conclusion**: start Limitations now from the proposal (unknown sample size, artifact
   not caused by tremor, diagnosis codes do not show tremor severity, retrospective design).
6. **References**.

Keep a note of anything in the Methods that the code does differently from the proposal and tell the technical lead.

## Literature and slides
- Collect the background references into the report's reference list (the proposal's references plus anything new
  on ECG tremor artifact, pseudo-flutter, and machine learning on ECGs). Use only sources you have read.
- Draft the slide deck outline: title, problem, data and cohort, methods, results (placeholder slides for the five
  figures and two tables), limitations, conclusion. Same order as the report.

## Rules
Never put real patient numbers or small counts that could identify someone into the report draft; final numbers will
be filled in from the real results, in aggregate only.

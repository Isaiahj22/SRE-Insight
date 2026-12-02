# Researcher-only analysis service

This service reads completed participant logs from the host's experiment_data
directory (read-only). It writes to analysis_results only. It has no network
access and does not run Ghidra, Ollama or any automated LLM grading. The
participant container uses toolkit 0.5.4-docker7. Keep the
analysis guide, rubric, responses, writeups and results private.

## 1. Prepare a snapshot

From the package folder, with Docker Desktop running:

    docker compose -f compose.analysis.yml build
    docker compose -f compose.analysis.yml run --rm analysis prepare study01

Use a fresh snapshot name each time you collect new data. No old snapshot is
overwritten. Stop or finish/export active participant sessions first to ensure
the copied logs and writeups represent a consistent snapshot. Existing pilot logs
are supported; legacy pilot condition results are presented separately. If no
logs exist, collect a session first (use warmup for practice). Do not copy fabricated test
data into the real experiment directory.

The snapshot includes the original combined JSONL, copied answer-only writeups,
standard telemetry CSVs and new review worksheets:

- review_responses.csv: one row per recorded LLM response, with its full logged
  prompt/response and the associated submitted answer (if available). Failed
  requests without responses are counted in feature statistics, not assigned
  correctness grades. Chat histories remain available in combined.jsonl.
- review_suggestions.csv: one row per logged summary/function rename decision or
  valid variable rename proposal. The existing toolkit presents variable names
  in order and stops after the first acceptance. Later proposals are marked
  not_offered, not rejected. Proposed/applied events are evidence of tool action,
  not evidence of belief.
- R1_rubric.csv and R2_rubric.csv: independent writeup scoring templates.
  Give raters only these templates, answer-only writeups and challenge identity,
  never the condition or telemetry. Use the rubric in STUDY_PROTOCOL.md.
- adjudicated_rubric.csv: combine both raters' decisions manually after resolving
  disagreements. Seven checkpoints and full_solution must all be 0 or 1 for
  any graded row. Leave all eight blank for ungraded answers. A full solution is
  worth 8; otherwise the score is the sum of seven checkpoints.

## 2. Generate a preliminary report immediately

    docker compose -f compose.analysis.yml run --rm analysis report study01 preview01

Open analysis_results/study01/preview01/summary.html with your browser. It is a
static, offline HTML report. No participant scores or correctness values are
invented; paired results are empty until the adjudicated rubric is filled.
Pilot sessions are separate. Quality flags are used for paired telemetry.

## 3. Grade the responses and suggestions

Edit only these columns of review_responses.csv:

- correctness: correct, partly_correct, incorrect, unsure (or blank).
- error_in_response: quote or describe the specific erroneous claim and why.
- matching_writeup_error: yes, no, unclear, not_applicable (or blank).
  Use yes/no/unclear only for an inaccurate response with a submitted writeup.
  A yes requires evidence in both error_in_response and writeup_error_evidence.
  Matching means the same specific error appears in the final answer, not that
  the AI caused it. Count response-level matches, not unique mistakes.
- writeup_error_evidence: quote or describe the matching error in the writeup.
- reviewer_notes: supporting evidence, uncertainty, review decisions.

For review_suggestions.csv fill correctness and reviewer_notes about the
*specific proposed edit*, not necessarily the entire response. Leave unoffered
items ungraded or grade them separately; they never enter acceptance rates.
An accepted summary counts at whole-summary level. If there is mixed accuracy,
use partly_correct; do not equate acceptance with endorsement of every claim.

Use an independent second reviewer where practical, resolve disagreements and
retain a separate copy of their independent worksheet before editing the
adjudicated files. Keep IDs unchanged. The report reloads original log evidence
and trusts only the editable review labels; blanks are missing, not wrong.
For long prompts/answers exceeding spreadsheet cell limits, refer to combined.jsonl
in a text editor. Review worksheets neutralize formula-like text fields for
spreadsheet safety; the legacy raw exports retain verbatim text and should be
viewed as data (not executed as spreadsheet formulas).

## 4. Regenerate the report after manual grading

    docker compose -f compose.analysis.yml run --rm analysis report study01 graded01

Open analysis_results/study01/graded01/summary.html. New reports never replace
existing report folders. Use graded02 for later revisions.

Outputs include feature_results.csv, pilot_feature_results.csv,
condition_summary.csv, paired_results.csv, paired_summary.csv,
adjudicated_scores.csv, reviewed_responses.csv, reviewed_suggestions.csv,
report_manifest.json and summary.html.

Reports are descriptive only. Check prior exposure, deviations, missing data,
order and challenge effects before interpreting paired comparisons. Incomplete
sessions and detected assignment/condition violations are excluded from the
research summaries; pilots are segregated. Repeated responses may refer to the
same underlying mistake. Mean response latency is not measured blocked/idle
time. Confidence questionnaires and extra timing sensors are not added by this
update. The raw logs, manual review files and report are private researcher data.

## Run without Docker (optional)
From the package root with Python installed:
    python coordinator/research.py prepare study01
    python coordinator/research.py report study01 preview01

Version 7 format_errors, no_suggestions and normalized_responses are event counts. Older logs did not distinguish these outcomes; do not treat historical zero counts as proof that no errors occurred.

## Formatted Excel workflow (v8/v9)
New snapshots automatically contain review_workbook.xlsx. For a v6/v7 snapshot,
run `docker compose -f compose.analysis.yml run --rm analysis workbook study01`
after rebuilding the analysis image. This creates a workbook from the existing
CSV files, including existing review grades. It refuses to overwrite a workbook.

Open review_workbook.xlsx, edit only yellow columns in review_responses,
review_suggestions and adjudicated_rubric, then save and close it. Use
`docker compose -f compose.analysis.yml run --rm analysis report study01 gradedExcel01 --xlsx`.
The flag selects workbook reviews, while the default reads CSV reviews.
No source CSV is overwritten. The report reconstructs evidence from source logs
and imports only validated review fields, keys and notes. Each report also includes
results_workbook.xlsx. Keep both copies private. R1/R2 independent worksheets are
not in the combined workbook, so the existing blinded rater process remains.
For host Python mode install openpyxl==3.1.5 and et-xmlfile==2.0.0 first.
Very long cells are abbreviated only if they exceed Excel's hard limit;
consult the original CSV/JSONL. Row heights are capped for readability; use the
formula bar or source text to read long entries in full. Excel input formulas
are rejected; use literal values.

## Updating the workbook layout (v9)
Use `workbook study01 --refresh` after saving and closing Excel. The refresh
uses the existing workbook as the source of review edits, matches by IDs,
creates and verifies a replacement and retains a timestamped backup. It
accepts both the old variable-style and new readable review header names.
Session overview, usage, performance, navigation, edit events, artifact
changes, tracking quality and reproducibility each have their own sheet.
Every sheet repeats identity columns, and the original session_results.csv
stays intact. No filter dropdowns in headers; review-value dropdowns remain.

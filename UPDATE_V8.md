# Package v8 — formatted researcher workbooks

Includes the v7 fixes (assisted/unassisted only, validated variable rename
responses and accurate rejection tracking) without changing the v7 participant
toolkit version. Adds a researcher-only Excel workflow.

CSV is a plain-text format and cannot store table colors, widths or row heights.
Each snapshot now generates review_workbook.xlsx; original CSV and JSONL
evidence remains intact. The workbook has formatted tables, frozen headers,
filters, review dropdowns and yellow editable cells. Prompt, response, writeup,
proposal and notes columns are wider, wrapped, and rows adapt to content.

Existing snapshots:
    docker compose -f compose.analysis.yml build
    docker compose -f compose.analysis.yml run --rm analysis workbook study01

Then open analysis_results/study01/review_workbook.xlsx and edit the review
columns. Save and close, then generate a new report name:
    docker compose -f compose.analysis.yml run --rm analysis report study01 reviewedExcel01 --xlsx

The report reads ONLY workbook review labels/notes; original evidence comes
from the snapshot. Without --xlsx, it reads the existing review CSVs instead.
Each report also generates results_workbook.xlsx. No original CSVs, workbook
or previously generated report are overwritten by these commands.

Long text is preserved in the CSV/JSONL files. Excel's maximum cell length
and maximum row height mean some very long text must be read in the formula
bar or source file. The workbook explicitly marks text shortened because of
the cell limit. No model grading is performed.

42 automated tests passed, including actual XLSX serialization, import of
review values, identity/evidence preservation, and rejection of formulas.
Live Docker/Ghidra/Ollama and Excel UI operation remain to be checked on the
host. Docker build installs pinned openpyxl only in the analysis image.

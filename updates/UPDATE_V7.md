# Version 7 — conditions and variable rename reliability

New sessions accept only assisted and unassisted, with self-reported novice or
expert experience. Warmup remains a practice-only binary and can be prepared
using either condition. Existing legacy pilot logs remain readable; they are
excluded from formal comparisons. Old pilot run environment files cannot
launch a new session in v7. Use a fresh run ID; preserve your old data.

Variable rename now passes an explicit JSON schema to the local Ollama API,
uses a literal renames key and checks the output before offering any edit.
The specific previously observed alias key_renames is accepted only if the
rest of the object is valid; normalization is recorded. Invalid JSON, wrong
keys, unknown/ambiguous variables, collisions and invalid identifiers result
in format_error, with no participant decision. Empty or unchanged valid
mappings result in no_suggestions. A decline indicates a real proposal was
offered and rejected. One approved rename at most is applied per invocation.
Names remain proposals, not ground truth; inspect the suggested names first.

Raw responses, approvals, outcomes and the schema are logged. New export
columns are format_errors, no_suggestions and normalized_responses. Old logs
do not have this instrumentation; no historical outcomes are rewritten.
Research analysis reports counts of the new events. Do not mix toolkit
versions silently.

To test on Windows (PowerShell, inside the extracted package):

    python .\prepare.py --repo "$env:USERPROFILE\OneDrive\Desktop\SRE Project\dec-synergy-study" --run-id check007 --participant TEST007 --challenge warmup --condition assisted
    docker compose --env-file runs/check007.env -p reallm-check007 up --build -d

Open the VNC URL printed by prepare.py, start a session (experience novice
or expert, condition assisted), select a function with local variables and
run RenameVariables. Verify a useful proposal appears if the model supplies
one, that a rejection is recorded only after the actual dialog, and that a
format error/empty mapping never appears as a rejection.
End session and export results. Warmup is excluded from formal analysis.
Use a separate fresh run with rpc or secrets to reproduce the actual
challenge context; keep dry-run data separate from research participants.
Build the updated analysis image separately if needed:

    docker compose -f compose.analysis.yml build

40 automated tests passed, including mocked Ghidra/Ollama control flow.
Live model and Ghidra behavior must still be confirmed.

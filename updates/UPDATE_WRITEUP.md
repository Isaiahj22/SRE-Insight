# Docker4: session-specific writeup editor

EndSession.py prints the UUID to Ghidra Console and finishes instrumentation.
It then creates a persistent, unique writeup-<UUID>.txt in the run's project
folder and opens Mousepad after the completion dialog is dismissed. Native
Windows uses the default text editor and ~/reallm_logs/drafts. The header
includes participant ID, session UUID, challenge and neutral instructions.
It does not include experience, AI condition, or solution hints.

Save an answer below the divider. SubmitWriteup.py still asks for the session
UUID but now offers the matching draft automatically. Blank or mismatched
templates are rejected. Only the answer is copied into the UUID-named
submitted writeup in logs/writeups, so the header is not exposed to blinded
raters. The original draft remains available; no completed answer can be
overwritten accidentally. Plain text submissions from old pilots remain supported.
ExportResults.py then produces the updated CSV.

The analysis timer stops BEFORE the writeup (the user requested post-session
writing). Use the same rule and standardized writing allowance for all formal
participants; no further analysis or AI after EndSession. Report session
duration as analysis duration, not total solve-and-writeup time.

Docker3 auto-import and toolbar behavior is unchanged. All 25 Python tests
pass, including mocked EndSession console and editor interaction, matching
header verification, no-overwrite and legacy submissions. Actual GUI opening
requires live validation. Stop a completed container and extract the package
over the existing project; preserve experiment_data/ and runs/. Prepare a
fresh pilot, then run docker compose up --build -d with that run's env file.

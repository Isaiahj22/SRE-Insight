# SRE-Insight

SRE-Insight is a Ghidra-based framework for studying human–LLM collaboration in software reverse engineering.

This project reproduces and extends the experimental infrastructure developed for *Decompiling the Synergy: An Empirical Study of Human–LLM Teaming in Software Reverse Engineering* (Basque et al., NDSS 2026).

## Project Contributions

- Ghidra-based implementation of the original study's AI-assisted reverse engineering features.
- Local LLM integration through Ollama.
- Automated collection of analyst behavior and AI interactions.
- Extended measurements for AI reliability, suggestion acceptance, and tracking quality.
- Docker-based experimental environment.
- Automated generation of Excel review workbooks and HTML analysis reports.

## Original Research

This project is an independent implementation inspired by the original REaLLM study. It uses the original study's challenge binaries while replacing its IDA Pro-based experimental infrastructure with Ghidra.

- [Original Research Paper](https://www.zionbasque.com/files/papers/dec-synergy-study.pdf)
- [Original Study Repository](https://github.com/mahaloz/dec-synergy-study)
- [DAILA](https://github.com/mahaloz/DAILA)

All credit for the original study, experimental design, and challenge binaries belongs to their respective authors.

## 1. Prerequisites (Windows)
- Docker Desktop running Linux containers (WSL 2 backend).
- Your existing paper repo with its supplied binaries and descriptions.
- Python on Windows (only for preparing assignments and coordinator tools).
- For assisted sessions, your running Ollama model `qwen3.5:4b`.
- A browser. First Docker build downloads Ghidra and its Linux dependencies.
  Allow several GB of storage. Docker containers run Linux; the binaries are
  for static analysis only, not execution. Keep the project on a local drive
  outside OneDrive when possible, to avoid synchronization of private logs.

```powershell
git clone https://github.com/Isaiahj22/SRE-Insight.git
cd SRE-Insight
```

Check that `docker version` shows both Client and Server and `docker compose version`
works. Docker must be started before running these commands.

## 2. Prepare a practice run
```powershell
python .\prepare.py --repo "$env:USERPROFILE\OneDrive\Desktop\SRE Project\dec-synergy-study" --run-id pilot001 --participant TEST005 --challenge warmup --condition assisted
docker compose --env-file runs/pilot001.env -p reallm-pilot001 up --build -d
docker compose --env-file runs/pilot001.env -p reallm-pilot001 ps
```
A fresh run ID is required for every new challenge/session. Warmup may use either condition but is excluded from research comparisons. Use TEST IDs and separate data for dry runs. The preparation
command prints the password and start/stop commands. It copies both RPC and Secrets binaries (or just the practice-only warmup) and the assigned
challenge description, checks/records both binary hashes and repo revision,
and creates a private run folder. Do not give students the host package because
it contains grading materials. The image deliberately excludes the source,
coordinator files and automated benchmark dataset. Ensure correct assignment
and consent; this is not a hardened exam sandbox.

Visit http://localhost:6080/vnc.html?autoconnect=true&resize=scale
and enter the generated VNC password. It is also in `runs/pilot001.env`.
The desktop is bound to localhost, not a public web server. The first launch
may take time. For diagnostics:
```powershell
docker compose --env-file runs/pilot001.env -p reallm-pilot001 logs --tail 100 ghidra
```

## 3. Model connection (host Ollama recommended)
Keep Ollama on Windows for the existing Intel GPU setup. Inside the container,
localhost refers to Linux, so the toolkit uses host.docker.internal:11434.
Test the endpoint from the container before starting assisted activity:
```powershell
docker compose --env-file runs/pilot001.env -p reallm-pilot001 exec ghidra python -c "import urllib.request; print(urllib.request.urlopen('http://host.docker.internal:11434/api/tags',timeout=10).read().decode())"
```
If it fails while Windows `Invoke-RestMethod http://localhost:11434/api/tags`
works, check Ollama's listener and Windows firewall. Ollama defaults to
loopback; Docker might not reach it. On a trusted private machine only, if
needed quit Ollama completely (tray icon), then in PowerShell:
```powershell
$env:OLLAMA_HOST = "0.0.0.0:11434"
ollama serve
```
Leave that terminal open; repeat the container connectivity test in another
terminal. Restrict inbound access to your own machine/Docker network with the
firewall. Do not expose port 11434 to the Internet or a shared campus network.
Stop that instance when done; don't persist the broad listener unnecessarily.
This endpoint has no authentication by default.

Optional CPU-only Ollama: prepare another run using `--backend container`;
use the exact compose command it prints, including both compose files. Pull
the model before starting the session:
```powershell
docker compose -f compose.yml -f compose.ollama.yml --env-file runs/pilot002.env -p reallm-pilot002 exec ollama ollama pull qwen3.5:4b
```
The override requests Ollama 0.35.0 (tag availability not tested here; set
OLLAMA_IMAGE_TAG to an available pinned version and record it if necessary).
The named volume reallm_ollama_models persists between runs. CPU performance
can differ materially from host GPU inference; do not mix backends within a
formal study without recording the deviation. Unassisted runs do not need
Ollama. Their toolkit API URL is deliberately disabled.

## 4. Inside the desktop

Docker3 adds native REaLLM controls to CodeBrowser's main toolbar, with a
matching REaLLM menu for overflow. Green = session management, blue = AI,
purple = data/settings. Hover over each button for its full label.
All 16 participant-facing toolkit scripts are registered automatically;
AI buttons are disabled in unassisted runs and the underlying scripts still
enforce this restriction. Automated benchmark and helper modules are
intentionally excluded. Participants still start/consent manually.
If toolbar registration fails, Script Manager remains the fallback. Check
the container logs for "REaLLM toolbar: 16/16 actions installed".

1. Wait for headless auto-analysis and the GUI to start; a fresh run creates
   `/home/analyst/project/Experiment.gpr` and automatically imports and analyzes RPC and Secrets (warmup alone for practice).
   The assigned binary opens in CodeBrowser; the other is visible in the project.
   Existing projects are preserved, not re-imported or overwritten.
2. The launcher attempts to open the assigned program in CodeBrowser and show
   Script Manager. If it cannot, open the project and double-click the binary
   manually. Verify the assigned program is open and analysis has completed.
   Never execute the challenge binary.
3. The REaLLM Local runnable scripts are installed in Ghidra's default user
   script directory (`/home/analyst/ghidra_scripts`). Open Window > Script Manager
   if it is not already visible. No custom script directory is needed.
4. Analyze only the assigned challenge. Do not open the other program during
   the session; observed switches are flagged in logs and not counted as assigned
   navigation. Give the participant the original prompt `/challenge/DESCRIPTION.md`.
   No writeup file is opened until the timed analysis ends.
5. Run StartSession.py; enter the assigned ID and condition, self-reported
   experience and prior exposure, and confirm consent. The container validates
   ID, condition, binary name and binary hash. If Ghidra assigned a different
   program name on import, rename the project program to its actual filename
   (warmup, secrets.out or rpc.out). No LLM before StartSession or in unassisted.
6. Analyze. For assisted sessions use summaries/renaming/custom prompts and
   other toolkit features. TrackingStatus.py checks telemetry during pilots.
   Both conditions use the same Ghidra navigation and artifact tracking.
7. Run EndSession.py to finish timed analysis. The UUID is printed in the
   Ghidra console and a template opens in Mousepad at
   `/home/analyst/project/writeup-<session UUID>.txt`. Use the existing notes
   and your understanding only; no further analysis or AI after ending.
   Write below the divider and save. Run SubmitWriteup.py, paste the UUID
   and confirm the proposed draft. The submitted file contains only the
   participant response, not the header; the original draft is retained.
   The same post-session writeup procedure applies to both conditions.
   The recorded session_seconds excludes the writeup period.
8. Run ExportResults.py. Verify files on the Windows host in
   `experiment_data\pilot001\logs`; save the Ghidra project, then shut down.
```powershell
Get-ChildItem .\experiment_data\pilot001\logs
Import-Csv .\experiment_data\pilot001\logs\session_results.csv | Format-List
Get-ChildItem .\experiment_data\pilot001\logs\writeups
docker compose --env-file runs/pilot001.env -p reallm-pilot001 down
```
Logs, writeups and project persist after down. Never remove the run folder or
reuse it for another participant. Do not run multiple sessions in one prepared
environment. A forced interruption may leave an active session; use
RecoverSession.py, preserve partial logs, and prepare a fresh run if needed.

## 5. Acceptance checklist BEFORE real participants
- [ ] Toolbar reports 16/16 actions installed; run one session control and one
  assisted tool through the toolbar and check the logs. Verify AI controls
  are disabled in the unassisted condition.
- [ ] A fresh RPC/Secrets run imports and analyzes both original binaries, then opens
  the correct CodeBrowser and REaLLM Local scripts without manual setup.
- [ ] Restart of the same run reuses its existing project and preserves edits;
  do not continue an interrupted timed session without recording the interruption.

- [ ] Image builds, healthy desktop and Ghidra 12.2/PyGhidra launch.
- [ ] Ghidra opens the assigned binary, with expected hash.
- [ ] Assisted pilot: request/response, approved rename/comment, clicks,
  function visits, dwell and edits all recorded; inspect tracking quality.
- [ ] Unassisted test on a fresh RPC or Secrets run (testers with prior
  exposure, exclude from analysis): LLM requests blocked, navigation/edits
  still recorded, no actual calls to Ollama.
- [ ] Both pilots: EndSession, SubmitWriteup, ExportResults, then down;
  check Windows folders retain session CSV, raw JSONL and writeup.
- [ ] Compare measurement quality with Windows pilot; resolve any partial
  event categories or timing issues. Record Docker image ID, actual Java/Python
  and Ollama versions before starting formal sessions.
- [ ] Have a second coordinator follow the written protocol once.

The noVNC layer changes how mouse events and window focus reach Ghidra. The
native Windows pilot does not establish equivalence for container tracking.

## 6. Formal assignments (coordinator only)
Read coordinator/STUDY_PROTOCOL.md and use its counterbalanced assignment
generator, keeping private participant mapping and consent records separate:
```powershell
python .\coordinator\assign.py P001 P002 P003 P004 P005 P006 --seed 42
```
Example only (use the actual random assignment):
```powershell
python .\prepare.py --repo "$env:USERPROFILE\OneDrive\Desktop\SRE Project\dec-synergy-study" --run-id p001-rpc --participant P001 --challenge rpc --condition assisted
docker compose --env-file runs/p001-rpc.env -p reallm-p001-rpc up -d
```
Run the other binary in a new container with an independent project and
opposite condition. If multiple local desktops are necessary, use separate
`--port` values, but avoid concurrent model use for comparable latency.
After all runs, collect raw logs without modifying originals:
```powershell
python .\coordinator\collect.py .\experiment_data .\combined_results
```
This creates a new directory of combined JSONL, CSVs and attached writeups.
Include only valid formal sessions when analyzing paired results; do not
treat prior-exposed pilots as participants. Give blinded raters only
session ID, challenge and writeup (not conditions). Follow the protocol
for independently scoring and adjudicating. Keep logs private. Back up
run folders securely and follow your consent/retention policy.

## Reproducibility limits
Ghidra ZIP is pinned and verified by SHA256, bundled PyGhidra packages used,
toolkit preserved with container-specific endpoint/assignment checks.
Base image and apt packages are not digest/snapshot pinned; archive the
successful built image ID and versions for this study. No screenshot or
keystroke recording; click and dwell tracking remain estimates, not total
activity or attention. A participant may still access outside tools via host.
The container is not an exact replication of the original IDA/BinSync stack.

## Researcher analysis (package v9)

Use the isolated analysis service after completing the sessions. See
[coordinator/ANALYSIS_GUIDE.md](coordinator/ANALYSIS_GUIDE.md) for review coding,
grading, and report regeneration.

```powershell
docker compose -f compose.analysis.yml build
docker compose -f compose.analysis.yml run --rm analysis prepare study01
docker compose -f compose.analysis.yml run --rm analysis report study01 preview01
```

Open `analysis_results/study01/preview01/summary.html`. Fill the manual review
worksheets and adjudicated rubric, then use a fresh report name to regenerate.
The service reads participant data read-only and never contacts an LLM.

### Formatted Excel review (v9)

Each newly prepared snapshot includes `review_workbook.xlsx` with styled
header tables, frozen headers, widened/wrapped evidence and yellow editable review
columns. The CSV and JSONL evidence remain unchanged. To format an existing
snapshot without re-collecting logs:

```powershell
docker compose -f compose.analysis.yml build
docker compose -f compose.analysis.yml run --rm analysis workbook study01
start analysis_results\study01\review_workbook.xlsx
```

Save and close the Excel workbook after review, then:
```powershell
docker compose -f compose.analysis.yml run --rm analysis report study01 gradedExcel01 --xlsx
start analysis_results\study01\gradedExcel01\summary.html
```
A separate `results_workbook.xlsx` is generated for each report. Omit `--xlsx`
only if you edited the CSV worksheets instead. Do not edit both sources
concurrently; the flag selects exactly one. Keep independent rater worksheets
separate from the combined researcher workbook, which contains condition data.

### Update the layout of an existing Excel review

Close the workbook first, then run:
```powershell
docker compose -f compose.analysis.yml build
docker compose -f compose.analysis.yml run --rm analysis workbook study01 --refresh
start analysis_results\study01\review_workbook.xlsx
```
This retains existing Excel review values, backs up the old workbook, removes
header filter buttons, uses readable title-case column headings and splits
Session Results into grouped sheets. CSV headers remain machine-readable for
the analysis pipeline. If no workbook exists, it is generated from the CSVs.

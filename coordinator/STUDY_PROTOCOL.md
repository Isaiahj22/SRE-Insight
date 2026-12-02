# REaLLM-Ghidra study protocol (v0.5)

**Coordinator only — do not give this directory to participants.** Based on Basque et al., *Decompiling the Synergy: An Empirical Study of Human–LLM Teaming in Software Reverse Engineering*, NDSS 2026, §V–VI. Original artifacts: https://github.com/mahaloz/dec-synergy-study.

## Research design
- Each participant does RPC and Secrets, one with LLM assistance and one without, randomly assigned in counterbalanced order. Warmup is practice only.
- Example: `python assign.py P001 P002 P003 P004 P005 P006 --seed 42`. Save assignment file before recruiting. With 6 participants, the full four-cell design cannot be exactly balanced, but 3 get RPC assisted, 3 Secrets assisted and 3 start each binary.
- Use a clean Ghidra project/import per participant and challenge; finish auto-analysis before starting. Docker5 and later pre-import both research binaries but still assigns exactly one per session, with the assigned one open on launch. Instruct participants not to open the other binary until its separate assigned run. The tracker excludes navigation on other programs and flags observed program switches (250 ms sampling); adjudicate these as protocol deviations. Exposure before or outside tracking cannot be detected; ask about it. Default paired analysis excludes observed off-assignment switches. Keep Ghidra version, binary hashes, model, prompt settings, annotation mode, time limit and rules fixed. Default annotation policy include. Record deviations, interruptions and prior exposure separately.
- Do not count the same participant's practice/repeated attempt as an independent participant. Prefer no previously exposed testers; if unavoidable flag exposed sessions and report sensitivity excluding them. Expertise is self-reported; do not claim expert comparisons with one expert.
- Obtain course/institution guidance and voluntary informed consent before experimental data collection. Participants can decline or withdraw. Use pseudonymous IDs, keep ID mapping separately under restricted access, agree on retention/deletion, and don't distribute raw logs publicly. No screen recording, keystrokes or system-wide application monitoring.
- In both conditions use only Ghidra static analysis and the designated writeup editor. Do not execute binaries, use original source/solutions, external AI, or other reverse engineering tools. Do not start DAILA. Disable other AI plugins. The scripts enforce only their own assisted commands, not all possible violations.
- Give the original challenge descriptions from the repository's infrastructure/reallm-dojo/challenge1 and challenge2 DESCRIPTION.md, and warmup description first. Do not show this scoring rubric. Standardize any time cap in advance; if time runs out mark protocol deviation and preserve partial submission.
- StartSession starts tracking after consent and collects experience and exposure. EndSession stops timed analysis and opens a session-specific writeup template. The participant then writes their own natural-language solution from understanding and existing notes, without further static analysis or AI assistance. Use the same post-session writeup procedure and a standardized writeup time allowance in both conditions. Session duration excludes writeup time; distinguish this measure from total task completion time and from earlier versions that included writing in the session. The submitted answer excludes the template header; retain the original draft separately. Foreground Ghidra metrics do not include an external editor.
- SubmitWriteup links completed session UUID to a .txt/.md file. Record post-study survey in survey.csv below. ExportResults after both sessions; preserve logs and writeups from each computer in unique directories. Do not overwrite logs from different computers. For combined export concatenate JSONL files into a NEW file (session UUIDs unique) and run `python -c "from StudyData import export_all; export_all('combined.jsonl','combined_exports')"` with toolkit directory on PYTHONPATH.

## Blinded scoring (paper §V-F)
Give two raters only session ID, binary and writeup, without condition, duration or participant experience. Award one point per explicitly demonstrated checkpoint (semantic equivalence is acceptable). Assign 8 instead of the checkpoint sum for a fully correct end-to-end solution even if not every algorithm is named. Do not reward unrelated details. Independently record misunderstandings and notes; resolve disagreements and preserve both independent ratings. An empty or irrelevant writeup is a quality concern, not automatically a completed score.

| Checkpoint | RPC | Secrets |
|---|---|---|
| 1 | Numeric operation for reading flag | File management/creation |
| 2 | Hardcoded admin credentials | Files can be encrypted |
| 3 | Random seed tied to time | Password-derived hash stored in .shadow |
| 4 | Need to handle encrypted/hashed data | Flawed derived key |
| 5 | Base64 | Path traversal in show command |
| 6 | Run-length encoding (RLE) | AES |
| 7 | Tiny Encryption Algorithm (TEA) | DJB2 |
| 8 | Complete valid end-to-end solution | Complete valid end-to-end solution |

Check exact semantics against the source and author's rubric, not the LLM answer. Quicksort is not a Secrets checkpoint. Rate full_solution independently of the seven checkpoints. The rubric paraphrases the paper; the adjudication rule implements the paper's holistic 8-point description. 
`python grade.py session_results.csv rater1.csv --rater R1`
Fill the binary columns 0 or 1; use another file for R2. 
`python grade.py rater1.csv rater1_scored.csv --score`
Create adjudicated rubric using both ratings, then score it with the same command. 
`python analyze.py session_results.csv adjudicated_scored.csv paired_results.csv`
Reports descriptive paired differences; use no claims of population generalization with a small class sample. Compare grade/solve time, understanding per minute, visits, raw clicks and edits. Separate automated model assessment from participant experiment.

## Metric interpretation
- Time: wall-clock from StartSession to EndSession, including idle/dialog overhead. Foreground function dwell is inferred from active main window and program-location events, not eye tracking; a visit is a continuous interval >1 s. Foreground changes sampled every 250 ms. Function entries include initial entry, re-entry from nonfunction location, or transitions to another function; not necessarily identical to IDA's metrics. Unfocused time, dialog and detached window activity excluded. Rapid events can be missed. Do not interpret dwell as attention.
- Clicks: main CodeBrowser window mouse-click events only, no position/keyboard; dialogs, context menus and detached windows may be excluded.
- Edits: raw domain DB notifications (not individual intentions). Some edits emit multiple events; first-time names may create symbols; function/variable snapshots measure net differences only, and ignore listing-only comments. Undo can reduce net edits. Do not add AI applied actions to raw edit counts or call the sum human edits. Use logged names and timestamps to review AI vs manual; source attribution is not guaranteed.
- AI: requests vs responses; logged latency, tokens, prompts, outcomes. Truncation/error counted separately. Chat includes history; no external tool enforcement. LLM answers unverified and may be incorrect.
- No tracking data from old v0.4 sessions is retroactively invented: blank means unrecorded, not zero. Partial sessions flagged; exclude partial telemetry from main metric analysis.
- Main outcome is comprehension (writeup score), not just number of clicks/renames. Secondary measures are exploratory.
- Paper used IDA Pro/BinSync, hosted environment, screen recording, different prompts and selectable cloud models; this is Ghidra/Ollama functional replication, not exact software/environment reproduction. Participant reimplementation and automated annotation robustness are separate contributions.

## Post-study survey
Ask after both challenges: self-reported expertise, whether prior exposure occurred, perceived difficulty of each challenge (1–5), whether AI helped comprehension (1–5), whether AI made incorrect suggestions (yes/no/unsure), which feature was useful, observed misleading output, and protocol deviations. Use participant IDs, leave optional free-text blank if declined.

### v0.5.3 metric refinement
Treat net artifact changes and sampled artifact changes as distinct from raw database notifications. Use net and sampled artifact measures for primary artifact comparisons; use raw event counts for diagnostics and secondary comparisons. First-time decompiler renames can create symbols, and a single action can emit several database events. Missing classifications are explicitly flagged, not imputed. Valid navigation measures remain usable when only event categorization is partial. A function rename to its existing name is logged as no_change instead of applied. For old logs, verify rename proposals against the original function name before interpreting applied counts. No backfilling of events. Function visits are foreground viewing intervals and may include returning focus to the same function; function_transitions distinguishes movement between function locations.

### Toolkit 0.5.4-docker7
Only assisted/unassisted conditions and novice/expert self-reported experience are selectable. Warmup remains practice-only with either condition and is excluded from research pairing. Keep other practice runs separate from formal data. Legacy pilot logs remain readable and segregated. Variable rename uses an explicit JSON schema and validates suggestions, rejecting invalid or ambiguous identifiers and name collisions. A known alias key_renames is normalized and logged. No valid change is no_suggestions; malformed output is format_error; declined means a real offer was rejected. Older outcomes are not retroactively reclassified.

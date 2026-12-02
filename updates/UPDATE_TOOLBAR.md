# Docker3 upgrade: native REaLLM toolbar

Stop any completed runs before replacing matching package files. Keep runs/
and experiment_data/ intact. Prepare a new pilot and build with --build.
The new image tag is reallm-ghidra:0.5.3-docker3.

CodeBrowser's native toolbar and REaLLM menu will contain all 16 study
commands. Green controls manage the session, blue controls assist analysis,
purple controls manage data/settings. Hover for the full action name.
For unassisted runs the AI buttons remain disabled and their direct scripts
still enforce the existing restriction. No automatic session start or
participant consent. The benchmark and internal helper modules are excluded.

Installation runs after the automatic project opener obtains its CodeBrowser.
If it fails, use Script Manager (Window > Script Manager); the normal scripts
remain available and no experiment logs are overwritten. To diagnose inspect
compose logs for "REaLLM toolbar: 16/16 actions installed".
If CodeBrowser is closed and a different tool is opened manually, toolbar
actions may need a fresh container launch; they are installed on the initial
CodeBrowser, not globally persisted across arbitrary tool instances.

All 21 Python unit tests pass including coverage of each runnable command,
condition enforcement and mocked script dispatch. Actual toolbar drawing and
Ghidra service integration require a live pilot on Ghidra 12.2. The package
retains the previous automatic import, noVNC/Fluxbox workaround and existing
experiment logging. Before formal sessions, validate toolbar-click tracking,
script invocation and response logging end to end.

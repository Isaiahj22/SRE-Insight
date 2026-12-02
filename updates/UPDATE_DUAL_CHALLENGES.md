# Docker update 5 — both research challenges

For a fresh RPC or Secrets run, prepare.py copies the original rpc.out and
secrets.out, records their individual SHA-256 hashes and supplies only the assigned
challenge's description. The launcher checks both hashes, imports and performs
auto-analysis on both files in Experiment.gpr, then opens the assigned binary.
Warmup still uses its own separate practice project.

Use a fresh run ID so previous participant databases and logs remain untouched.
Existing project databases are not overwritten or re-imported on restart.

Example (PowerShell, from the extracted package folder):

    python .\prepare.py --repo "$env:USERPROFILE\OneDrive\Desktop\SRE Project\dec-synergy-study" --run-id pilot006 --participant TEST010 --challenge rpc --condition assisted
    docker compose --env-file runs/pilot006.env -p reallm-pilot006 up --build -d
    docker compose --env-file runs/pilot006.env -p reallm-pilot006 logs -f ghidra

Open the browser address printed by prepare.py. Check both binaries in the
Ghidra project manager and RPC in CodeBrowser. Use --challenge secrets when
assigning the Secrets challenge. Both research binaries are present either way.

Only the assigned program is eligible for timed sessions and AI assistance.
Observed switches to other programs during tracking are recorded in
off_assignment_visits. This is sampled detection, not an access-control boundary;
it cannot guarantee detection of brief switches or inspection outside a session.
Avoid prior exposure; use independent fresh projects for participant assignments.
Coordinator analysis excludes sessions/groups with observed off-assignment visits.

All 29 automated tests passed (including simulated dual import, hash verification,
warmup isolation, and export). Live Docker/Ghidra GUI confirmation is still required.

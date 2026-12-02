# Docker2 upgrade (automatic setup)

Stop any completed runs first, preserving the host data folders.
Extract this package over the existing reallm-ghidra-docker folder, keeping
experiment_data/ and runs/ intact. Or extract to a fresh folder for new runs.
No existing pilot logs, binaries, assignments, or project files are included.

Then prepare a NEW pilot (e.g. pilot003) and use docker compose up --build -d
with the matching --env-file and -p arguments. Docker2 is a separate image tag.
The first boot of a fresh run headlessly imports/analyzes the binary, opens its
project, and attempts to bring CodeBrowser/Script Manager to the foreground.
Follow README.md for detailed instructions.

Local verification: 18 Python unit tests pass (including mocked headless
import, preservation, hash and ambiguity checks); shell syntax checked.
No actual Docker/Ghidra runtime is available for testing here. The launcher
uses the standard PyGhidra GUI launcher and Ghidra tool services. Live
automatic GUI opening and import/analysis must be verified on the user's
Ghidra 12.2 deployment. View compose logs if the GUI fails to open; if
automation stops on an existing damaged project, preserve the data and
prepare a fresh pilot rather than deleting the project.

The image incorporates the prior Fluxbox restart loop and x11vnc -noxdamage
workaround. Toolkit behavior, consent dialogs, prompts, metrics and native
Windows installation remain otherwise unchanged. Do not merge pilots into
formal participant results.

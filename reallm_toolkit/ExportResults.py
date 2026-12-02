#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "ghidra_scripts" / "reallm_toolkit"))
from ResultsExport import export
path = export()
popup('Session metrics saved to: ' + str(path))

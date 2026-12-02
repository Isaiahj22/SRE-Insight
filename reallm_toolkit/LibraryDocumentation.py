# Generate context-aware documentation for a library call.
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home()/ 'ghidra_scripts' / 'reallm_toolkit'))
from Toolkit import run
run('library_documentation', currentProgram, currentAddress, monitor, askString, askYesNo, popup)

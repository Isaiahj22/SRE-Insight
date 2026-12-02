# Local LLM-assisted reverse engineering: rename_variables
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'ghidra_scripts' / 'reallm_toolkit'))
from Toolkit import run
run('rename_variables', currentProgram, currentAddress, monitor, askString, askYesNo, popup)

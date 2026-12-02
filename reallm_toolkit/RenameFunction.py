# Local LLM-assisted reverse engineering: rename_function
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'ghidra_scripts' / 'reallm_toolkit'))
from Toolkit import run
run('rename_function', currentProgram, currentAddress, monitor, askString, askYesNo, popup)

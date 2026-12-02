# Local LLM-assisted reverse engineering: identify_source
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'ghidra_scripts' / 'reallm_toolkit'))
from Toolkit import run
run('identify_source', currentProgram, currentAddress, monitor, askString, askYesNo, popup)

#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'ghidra_scripts' / 'reallm_toolkit'))
from ActivityTracker import checkpoint
if currentProgram is None:
    popup('Open the session binary first.')
else:
    note = askString('Activity checkpoint', 'What are you examining or changing? (no personal information)')
    checkpoint(currentProgram, currentAddress, note)
    print('Activity checkpoint recorded.')

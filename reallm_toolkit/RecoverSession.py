# Close interrupted session without treating it as complete.
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home()/ 'ghidra_scripts' / 'reallm_toolkit'))
from SessionTracker import active, finish
from BehaviorMonitor import stop_tracking
s = active()
if s and askYesNo('Recover interrupted session', 'Mark this session incomplete? Existing records will remain available.'):
    stop_tracking('interrupted')
    finish(s['program'], status='interrupted')
    popup('Interrupted session retained.')

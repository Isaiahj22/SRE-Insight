#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'ghidra_scripts' / 'reallm_toolkit'))
from AnnotationPolicy import get_mode, set_mode
from SessionTracker import active
if active():
    popup('End the session before changing annotation mode.')
else:
    mode = str(askString('Annotation mode', 'Current: ' + get_mode() + '. Enter include or exclude:')).strip().lower()
    if mode in ('include', 'exclude'):
        set_mode(mode)
        popup('Annotation mode: ' + mode)
    else:
        popup('Invalid mode.')

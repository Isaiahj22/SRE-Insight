# Attach a participant's text writeup after ending their session.
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home()/ 'ghidra_scripts' / 'reallm_toolkit'))
from StudyData import attach_writeup
from SessionTracker import active
from WriteupTemplate import draft_path
from uuid import UUID
if active():
    raise RuntimeError('End the participant session first.')
sid = str(askString('Submit writeup','Completed session UUID:')).strip()
try:
    sid = str(UUID(sid))
    draft = draft_path(sid)
    if draft.is_file() and askYesNo('Submit writeup', 'Attach the saved session writeup?\n' + str(draft)):
        path = draft
    else:
        selected = askFile('Select participant writeup (.txt or .md)', 'Attach')
        path = Path(str(selected.getAbsolutePath()))
    out = attach_writeup(sid, path)
except (ValueError, OSError) as exc:
    popup('Writeup not submitted: ' + str(exc))
else:
    print('Writeup saved for session: ' + sid)
    print(str(out))
    popup('Writeup saved: '+str(out))

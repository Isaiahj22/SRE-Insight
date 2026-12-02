# End session and stop automatic tracking; attach a writeup separately.
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "ghidra_scripts" / "reallm_toolkit"))
from SessionTracker import finish, active
from BehaviorMonitor import stop_tracking
from ArtifactSnapshot import capture
from WriteupTemplate import create_draft, open_editor
if currentProgram is None:
    raise RuntimeError('Open the session binary first.')
s = active()
if not s or s['program'] != str(currentProgram.getName()):
    raise RuntimeError('No matching active session.')
if askYesNo('End session', 'End the timed analysis and open your writeup? Do not continue analysis after ending the session.'):
    stopped = stop_tracking()
    capture(currentProgram, s, 'after')
    seconds = finish(currentProgram.getName(), status='complete' if stopped else 'tracking_missing')
    # Print before any editor operations so the UUID is recoverable even on failure.
    print('\nSession ID: ' + s['session_id'])
    print('Analysis duration: %.2f seconds' % seconds)
    try:
        draft = create_draft(s)
        print('Writeup draft: ' + str(draft))
    except Exception as exc:
        print('Writeup draft could not be created: ' + str(exc))
        popup('Session ended. Copy the Session ID from the console and create a plain-text writeup manually.')
    else:
        popup('Session: '+s['session_id']+'\nAnalysis duration: %.2f seconds' % seconds +
              '\n\nYour writeup will open next. Save it and run SubmitWriteup.')
        try:
            if not open_editor(draft):
                print('Open the writeup draft manually: ' + str(draft))
        except Exception as exc:
            print('Editor could not open: ' + str(exc) + '\nOpen manually: ' + str(draft))

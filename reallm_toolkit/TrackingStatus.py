# Verify instrumentation is running and show observed counts.
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0,str(Path.home()/'ghidra_scripts'/'reallm_toolkit'))
from BehaviorMonitor import get_tracker, edt
from SessionTracker import active
from StudyData import records,summarize
tracker=get_tracker()
s=active()
if not s:
    popup('No active session.')
else:
    diagnostics = {}
    if tracker and tracker.running:
        try:
            tracker.flush_changes()
            edt(lambda: tracker.sample_artifacts(force=True))
            diagnostics = tracker.diagnostics()
        except Exception as exc:
            tracker.failure('edit_diagnostics', exc)
    rows, _, _, _=summarize([r for r in records() if r.get('session_id')==s['session_id']])
    row=rows[0]
    popup('Tracker running: '+str(bool(tracker and tracker.running))+
          '\nClicks: '+str(row.get('clicks','not recorded'))+
          '\nFunction entries: '+str(row.get('function_transitions','not recorded'))+
          '\nCompleted visits: '+str(row.get('visits','not recorded'))+
          '\nDB events: '+str(row.get('total_program_change_events','not recorded'))+
          '\nDB callback batches: '+str(diagnostics.get('db_callback_batches','unknown'))+
          '\nRaw DB records: '+str(diagnostics.get('db_raw_records','unknown'))+
          '\nRaw event types: '+str(diagnostics.get('db_raw_event_types',{}))[:400]+
          '\nProgram modification delta: '+str(diagnostics.get('modification_delta','unknown'))+
          '\nDomain events enabled: '+str(diagnostics.get('domain_events_enabled','unknown'))+
          '\nSnapshot scans: '+str(diagnostics.get('snapshot_scans','unknown'))+
          '\nObserved artifact changes: '+str(diagnostics.get('snapshot_changes','unknown'))+
          '\nTracking errors: '+str(row['tracking_errors']))

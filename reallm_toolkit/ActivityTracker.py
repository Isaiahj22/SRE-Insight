"""Opt-in manual checkpoints; no background listeners or surveillance."""
from ExperimentLogger import record
from SessionTracker import active

def checkpoint(program, address, note=''):
    s = active()
    if not s or s['program'] != str(program.getName()):
        raise RuntimeError('Start a session for this binary first.')
    f = program.getFunctionManager().getFunctionContaining(address) if address else None
    record('activity_checkpoint', **s, address=str(address), function=str(f.getName()) if f else '', function_entry=str(f.getEntryPoint()) if f else '', note=str(note))

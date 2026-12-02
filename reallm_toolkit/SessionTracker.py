import json
import os
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
from ExperimentLogger import record, LOG_PATH

STATE = LOG_PATH.parent / 'active_session.json'

def now():
    return datetime.now(timezone.utc).isoformat()

def active():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else None

def start(program, participant, experience, condition, **metadata):
    if active():
        raise RuntimeError('End the active session first.')
    if not participant.strip():
        raise ValueError('A pseudonymous participant ID is required.')
    if condition not in ('assisted', 'unassisted'):
        raise ValueError('Invalid condition.')
    if experience not in ('novice','expert'):
        raise ValueError('Invalid experience category.')
    session = dict(session_id=str(uuid4()), participant_id=participant.strip(), experience=experience, condition=condition, program=str(program), started_at=now(), **metadata)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with STATE.open('x', encoding='utf-8') as f:
        json.dump(session, f)
    record('session_start', **session)
    return session

def finish(program, status="complete", **metadata):
    session = active()
    if not session:
        raise RuntimeError('No active session.')
    if session['program'] != str(program):
        raise RuntimeError('Open the session binary first.')
    ended = now()
    elapsed = (datetime.fromisoformat(ended)-datetime.fromisoformat(session['started_at'])).total_seconds()
    record('session_end', **session, ended_at=ended, session_seconds=round(elapsed,3), status=status, **metadata)
    STATE.unlink()
    return elapsed

def context(program):
    session = active()
    if os.environ.get('REALLM_ASSIGNED_CONDITION') == 'unassisted':
        raise RuntimeError('LLM tools disabled for this assigned unassisted environment.')
    if not session:
        if os.environ.get('REALLM_RUN_ID'):
            raise RuntimeError('Start the assigned session before using LLM tools.')
        return {'condition':'unsessioned'}
    if session['program'] != str(program):
        raise RuntimeError('Active session belongs to another binary.')
    if session['condition'] not in ('assisted','unassisted'):
        raise RuntimeError('Legacy session condition is no longer supported; end it and start a new session.')
    if session['condition'] == 'unassisted':
        raise RuntimeError('LLM tools disabled during unassisted session.')
    return {k:v for k,v in session.items() if k != 'program'}

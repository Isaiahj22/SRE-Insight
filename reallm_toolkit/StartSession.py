# Start consented experiment and automatic tracking.
#@category REaLLM Local
#@runtime PyGhidra
import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path.home() / "ghidra_scripts" / "reallm_toolkit"))
from SessionTracker import start, active, finish
from BehaviorMonitor import start_tracking
from ArtifactSnapshot import capture
from AnnotationPolicy import get_mode
from OllamaClient import MODEL

if currentProgram is None:
    raise RuntimeError('Open the challenge binary first.')
if active():
    raise RuntimeError('End or recover the active session first.')
if os.environ.get('REALLM_ASSIGNED_BINARY') and currentProgram.getName() != os.environ['REALLM_ASSIGNED_BINARY']:
    raise RuntimeError('Open the assigned challenge binary.')
if os.environ.get('REALLM_EXPECTED_SHA256') and str(currentProgram.getExecutableSHA256() or '').lower() != os.environ['REALLM_EXPECTED_SHA256'].lower():
    raise RuntimeError('Binary SHA256 does not match the prepared challenge.')
participant = str(askString('Experiment', 'Pseudonymous participant ID:')).strip()
experience = str(askString('Experiment', 'Self-reported category (novice, expert):')).strip().lower()
condition = str(askString('Experiment', 'Assigned condition (assisted, unassisted):')).strip().lower()
years = str(askString('Experiment', 'Years of experience (or unknown):', 'unknown')).strip()
exposure = str(askString('Experiment', 'Prior exposure to this binary/source/solution? yes/no/unknown:', 'unknown')).strip().lower()
if os.environ.get('REALLM_ASSIGNED_PARTICIPANT') and participant != os.environ['REALLM_ASSIGNED_PARTICIPANT']:
    raise RuntimeError('Participant ID does not match the prepared assignment.')
if os.environ.get('REALLM_ASSIGNED_CONDITION') and condition != os.environ['REALLM_ASSIGNED_CONDITION']:
    raise RuntimeError('Condition does not match the prepared assignment.')
if experience not in ('novice','expert') or exposure not in ('yes','no','unknown'):
    raise ValueError('Invalid experience or exposure category.')
if askYesNo('Consent required', 'Confirm participant consent to local recording of Ghidra clicks, function visits, database edits, AI prompts/responses and writeup. No screenshots or keystrokes are collected. Assigned condition: '+condition):
    s = start(currentProgram.getName(), participant, experience, condition,
              experience_years=years, prior_exposure=exposure,
              annotation_mode_at_start=get_mode(), toolkit_version='0.5.4-docker7' if os.environ.get('REALLM_RUN_ID') else '0.5.4',
              executable_sha256=str(currentProgram.getExecutableSHA256() or ''),
              docker_run_id=os.environ.get('REALLM_RUN_ID', ''),
              model_assigned=MODEL if condition!='unassisted' else '',
              consent_confirmed=True)
    try:
        capture(currentProgram, s, "before")
        start_tracking(state.getTool(), currentProgram, s)
    except Exception as exc:
        finish(currentProgram.getName(), status='tracking_start_failed', failure=repr(exc))
        raise
    popup('Session and automatic tracking started: '+s['session_id'])

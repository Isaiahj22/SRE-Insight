import json
import threading
import sys
from pathlib import Path
from datetime import datetime, timezone

LOG_PATH = Path.home() / 'reallm_logs' / 'interactions.jsonl'
# PyGhidra scripts may import helpers into different module contexts.
_LOCK = getattr(sys, '_reallm_log_lock', None)
if _LOCK is None:
    _LOCK = threading.RLock()
    setattr(sys, '_reallm_log_lock', _LOCK)

def record(event, **fields):
    row = {'timestamp': datetime.now(timezone.utc).isoformat(), 'event': event, **fields}
    with _LOCK:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open('a', encoding='utf-8') as file:
            file.write(json.dumps(row, ensure_ascii=False) + '\n')

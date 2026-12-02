import re
from ExperimentLogger import LOG_PATH

PATH = LOG_PATH.parent / 'annotation_mode.txt'
MODES = ('include', 'exclude')
def get_mode():
    mode = PATH.read_text(encoding='utf-8').strip() if PATH.exists() else 'include'
    if mode not in MODES:
        raise ValueError('Invalid annotation mode.')
    return mode

def set_mode(mode):
    if mode not in MODES:
        raise ValueError('Invalid annotation mode.')
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(mode, encoding='utf-8')

def filter_code(code, mode):
    if mode == 'include':
        return code
    if mode != 'exclude':
        raise ValueError('Invalid annotation mode.')
    # Drop complete C block comments containing the toolkit marker only.
    return re.sub(r'/\*[\s\S]*?\*/', lambda m: '' if '[AI-generated; verify independently]' in m.group() else m.group(), code)

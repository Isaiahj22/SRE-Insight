# Run controlled annotation evaluation without modifying Ghidra programs
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'ghidra_scripts' / 'reallm_toolkit'))
from EvaluationDataset import load, DEFAULT
from BatchEvaluation import evaluate
from GhidraUtils import decompile
from SessionTracker import active

if active():
    popup('End the participant session before running automated experiments.')
else:
    try:
        path = str(askString('Annotation experiment', 'Dataset JSON path:', str(DEFAULT)))
        models = [x.strip() for x in str(askString('Annotation experiment', 'Ollama models (comma separated):', 'qwen3.5:4b')).split(',') if x.strip()]
        repeats = int(str(askString('Annotation experiment', 'Trials per condition (1-20):', '3')))
        seed = int(str(askString('Annotation experiment', 'Randomization seed:', '42')))
        if not models or len(set(models)) != len(models) or not 1 <= repeats <= 20:
            raise ValueError('Use distinct model names and 1-20 trials.')
        cases = [c for c in load(path) if c['program']==str(currentProgram.getName())]
        if not cases:
            raise ValueError('No dataset cases match the open program.')
        def extract(case):
            addr = currentProgram.getAddressFactory().getAddress(case['address'])
            fn = currentProgram.getFunctionManager().getFunctionAt(addr)
            if fn is None: raise ValueError('No function at '+case['address'])
            interface, result, code = decompile(currentProgram, fn, monitor)
            try: return code
            finally: interface.dispose()
        if askYesNo('Run experiment?', str(len(cases)*len(models)*repeats*3)+' LLM requests. No Ghidra edits will be made. Continue?'):
            folder = evaluate(cases, models, repeats, seed, extract, monitor.isCancelled)
            print('Results: '+str(folder))
            popup('Results saved to '+str(folder))
    except Exception as exc:
        print(repr(exc))
        popup(str(exc))

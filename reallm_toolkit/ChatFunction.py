# Multi-turn dialogue using selected function context. Reset each invocation.
#@category REaLLM Local
#@runtime PyGhidra
import sys
from pathlib import Path
from uuid import uuid4
sys.path.insert(0, str(Path.home()/ 'ghidra_scripts' / 'reallm_toolkit'))
from SessionTracker import context
from GhidraUtils import selected_function, decompile
from AnnotationPolicy import get_mode, filter_code
from ExperimentLogger import record
from OllamaClient import query

session = context(currentProgram.getName())
fn = selected_function(currentProgram,currentAddress)
interface, result, code = decompile(currentProgram,fn,monitor)
try:
    code = filter_code(code,get_mode())
finally:
    interface.dispose()
chat_id = str(uuid4())
history = []
for turn in range(1,7):
    if monitor.isCancelled(): break
    question = str(askString('Function chat', 'Question '+str(turn)+' (empty to end):','')).strip()
    if not question: break
    prompt = question + ('\n\nDECOMPILED CODE:\n'+code if not history else '')
    fields = dict(session, interaction_id=str(uuid4()), chat_id=chat_id, chat_turn=turn,
                  program=str(currentProgram.getName()), function=str(fn.getName()),
                  address=str(fn.getEntryPoint()), task='chat', annotation_mode=get_mode())
    record('request', **fields, prompt=prompt, history=history[:])
    try:
        answer, metrics = query(prompt, history=history, options={'num_ctx':8192})
        record('response', **fields, response=answer, **metrics)
        print(answer)
        popup(answer)
        if metrics.get('done_reason')=='length':
            record('truncated', **fields)
            break
        history += [{'role':'user','content':prompt},{'role':'assistant','content':answer}]
    except Exception as exc:
        record('error', **fields, error=repr(exc))
        raise
    if not askYesNo('Continue chat?', 'Ask a follow-up on the same function?'): break

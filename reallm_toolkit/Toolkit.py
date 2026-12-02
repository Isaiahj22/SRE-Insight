import json
from AnnotationPolicy import get_mode, filter_code
from RenameValidation import variable_schema, parse_variable_renames
from uuid import uuid4
from OllamaClient import query
from ExperimentLogger import record
from SessionTracker import context as session_context
from GhidraUtils import selected_function, decompile, transaction, valid_name, SourceType, HighFunctionDBUtil


def run(mode, program, address, monitor, ask_string, ask_yes_no, popup):
    session_fields = session_context(program.getName()) if program is not None else {}
    function = selected_function(program, address)
    interface, result, code = decompile(program, function, monitor)
    session = str(uuid4())
    context = {'interaction_id': session, 'program': str(program.getName()), 'function': str(function.getName()), 'address': str(function.getEntryPoint()), 'task': mode, **session_fields}
    try:
        symbols = {}
        structured = mode.startswith('rename')
        if mode == 'summary':
            instruction = 'Summarize the function in 3 to 6 sentences. Explain key operations, return behavior and uncertainty. Do not invent behavior.'
        elif mode == 'rename_function':
            instruction = 'Suggest a descriptive C identifier for this function. Return JSON with keys name and reason.'
        elif mode == 'rename_variables':
            iterator = result.getHighFunction().getLocalSymbolMap().getSymbols()
            while iterator.hasNext():
                symbol = iterator.next()
                name = str(symbol.getName())
                if name in symbols:
                    symbols[name] = None
                else:
                    symbols[name] = symbol
            names = [name for name, symbol in symbols.items() if symbol is not None]
            structured = variable_schema(names)
            instruction = ('Suggest at most five descriptive variable identifiers from this exact list: '
                           + json.dumps(names) + '. Return ONLY a JSON object with the literal property "renames", '
                           'for example {"renames": {"local_10": "result"}}. '
                           'The example is illustrative; use only names in the actual list. '
                           'Use {"renames": {}} if uncertain. Do not use the key "key_renames". '
                           'JSON schema: '+json.dumps(structured))
        elif mode == 'identify_source':
            instruction = 'Identify up to three recognizable algorithms or library idioms. Use at most 180 words. Explain evidence and uncertainty. Do not invent source URLs or claim exact provenance without evidence.'
        elif mode == 'review':
            instruction = 'Review up to three potential correctness and security weaknesses in at most 180 words. Describe evidence, uncertainty and defensive remediation. Check numeric constants carefully. Do not provide exploitation steps.'
        elif mode == 'library_documentation':
            library = str(ask_string('Library documentation', 'Name of library function called in the selected function:')).strip()
            if not library:
                raise ValueError('A library function name is required.')
            instruction = ('Document the standard or library function named '+json.dumps(library)+
                ' in the context of this decompiled caller. Explain arguments, return value, effects and any uncertainty. '
                'Distinguish documented general semantics from inferred use here. Do not invent signatures or citations.')
        elif mode == 'custom':
            instruction = str(ask_string('LLM question', 'Question about selected function:'))
        else:
            raise ValueError(mode)
        mode_policy = get_mode()
        context['annotation_mode'] = mode_policy
        prompt = instruction + '\n\nDECOMPILED CODE:\n' + filter_code(code, mode_policy)
        record('request', **context, prompt=prompt)
        text, metrics = query(prompt, structured)
        record('response', **context, response=text, **metrics)
        print(text)
        if metrics.get('done_reason') == 'length':
            record('truncated', **context)
            popup('Response reached the output limit. No automatic edits will be offered.')
            return
        if mode == 'summary':
            if ask_yes_no('LLM summary', text + '\n\nAppend this AI-generated summary to the function comment?'):
                old = str(function.getComment() or '')
                comment = (old + '\n\n' if old else '') + '[AI-generated; verify independently]\n' + text
                transaction(program, 'LLM summary', lambda: function.setComment(comment))
                record('applied', **context)
            else:
                record('declined', **context)
        elif mode == 'rename_function':
            obj = json.loads(text)
            name = obj.get('name')
            if not valid_name(name):
                raise ValueError('Invalid suggested function name')
            old_name = str(function.getName())
            if name == old_name:
                record('no_change', **context, old_name=old_name, new_name=name, reason='already_named')
                popup('The suggested name is already the current function name. No edit applied.')
                return
            if ask_yes_no('Rename function?', old_name + ' -> ' + name + '\n' + str(obj.get('reason', ''))):
                transaction(program, 'LLM function rename', lambda: function.setName(name, SourceType.USER_DEFINED))
                actual_name = str(function.getName())
                if actual_name == old_name:
                    record('no_change', **context, old_name=old_name, new_name=actual_name, reason='unchanged_after_transaction')
                else:
                    record('applied', **context, old_name=old_name, new_name=actual_name)
            else:
                record('declined', **context, new_name=name)
        elif mode == 'rename_variables':
            try:
                proposed, normalized = parse_variable_renames(text, names, symbols)
            except ValueError as exc:
                record('format_error', **context, error=str(exc))
                popup('Invalid AI rename response. No suggestions were offered or applied. '+str(exc))
                return
            if normalized:
                record('response_format_normalized', **context, original_key='key_renames', normalized_key='renames')
            if not proposed:
                record('no_suggestions', **context, reason='empty_or_unchanged_mapping')
                popup('No new variable names were suggested. No decision recorded.')
                return
            approved = []
            for old, new in proposed:
                if ask_yes_no('Rename one variable?', old + ' -> ' + new):
                    approved.append((old, new))
                    break
            record('approval', **context, proposed=proposed, approved=approved)
            # Apply at most one change per invocation: decompiler symbols may become stale after edits.
            if approved:
                old, new = approved[0]
                transaction(program, 'LLM variable rename', lambda: HighFunctionDBUtil.updateDBVariable(symbols[old], new, None, SourceType.USER_DEFINED))
                record('applied', **context, old_name=old, new_name=new)
                popup('Applied ' + old + ' -> ' + new + '. Run again for additional variables.')
            else:
                record('declined', **context)
        else:
            popup(text)
    except Exception as exc:
        record('error', **context, error=repr(exc))
        raise
    finally:
        interface.dispose()

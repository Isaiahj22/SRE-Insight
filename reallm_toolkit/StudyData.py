"""Local study data and descriptive exports. No upload or participant identifiers beyond assigned codes."""
import csv
import json
from pathlib import Path
from uuid import UUID
from collections import defaultdict
from ExperimentLogger import LOG_PATH, record
from WriteupTemplate import extract_answer

def records(path=None):
    path = Path(path or LOG_PATH)
    if not path.exists(): return []
    result = []
    for i, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
        if not line.strip(): continue
        try: result.append(json.loads(line))
        except ValueError as exc: raise ValueError(f'Invalid JSONL row {i}; preserve and repair a COPY of the log.') from exc
    return result

def attach_writeup(sid, path):
    sid = str(UUID(sid))
    rows = [r for r in records() if r.get('session_id')==sid]
    end = next((r for r in reversed(rows) if r['event']=='session_end'),None)
    if not end: raise ValueError('Session has not ended or ID not found.')
    if path.suffix.lower() not in ('.txt','.md'): raise ValueError('Use plain text or Markdown.')
    content = path.read_text(encoding='utf-8-sig')
    content = extract_answer(content, end, require_template=path.name == ('writeup-'+sid+'.txt'))
    folder = LOG_PATH.parent/'writeups'
    folder.mkdir(parents=True,exist_ok=True)
    target = folder/(sid+'.txt')
    with target.open('x',encoding='utf-8') as f: f.write(content)
    record('writeup_submitted', session_id=sid, program=end['program'],
           participant_id=end['participant_id'], file=target.name, bytes=len(content.encode('utf-8')))
    return target

def write_csv(path, rows, fields):
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        w = csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)

def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        if r.get('session_id'): groups[r['session_id']].append(r)
    sessions, functions, edits, interactions = [], [], [], []
    for sid, events in groups.items():
        start = next((r for r in events if r['event']=='session_start'),events[0])
        end = next((r for r in reversed(events) if r['event']=='session_end'),{})
        by_type = defaultdict(list)
        for r in events: by_type[r['event']].append(r)
        responses = by_type['response']
        requests = by_type['request']
        tracking = bool(by_type['tracking_start'])
        tracking_ended = any(r.get('reason')=='session_end' for r in by_type['tracking_end'])
        errors = by_type['tracking_error']
        good = tracking and tracking_ended and not errors and end.get('status')=='complete'
        row = {k:start.get(k,'') for k in ('session_id','participant_id','experience','experience_years','condition','program','prior_exposure','started_at','executable_sha256','model_assigned','annotation_mode_at_start','toolkit_version','docker_run_id')}
        row.update(ended_at=end.get('ended_at',''),session_seconds=end.get('session_seconds',''),
                   status=end.get('status','legacy_complete' if end else 'incomplete'),
                   tracking_quality='ok' if good else 'partial' if tracking else 'not_recorded',
                   tracking_errors=len(errors), requests=len(requests),responses=len(responses),
                   checkpoints=len(by_type['activity_checkpoint']),truncated=len(by_type['truncated']),
                   errors=len(by_type['error']),format_errors=len(by_type['format_error']) if start.get('toolkit_version') in ('0.5.4-docker7','0.5.4') else '',no_suggestions=len(by_type['no_suggestions']) if start.get('toolkit_version') in ('0.5.4-docker7','0.5.4') else '',normalized_responses=len(by_type['response_format_normalized']) if start.get('toolkit_version') in ('0.5.4-docker7','0.5.4') else '',applied=len(by_type['applied']),declined=len(by_type['declined']),no_change=len(by_type['no_change']),
                   prompt_tokens=sum(r.get('prompt_tokens') or 0 for r in responses),
                   output_tokens=sum(r.get('output_tokens') or 0 for r in responses),
                   total_response_seconds=round(sum(r.get('elapsed_seconds') or 0 for r in responses),3),
                   writeup_file=by_type['writeup_submitted'][-1]['file'] if by_type['writeup_submitted'] else '',
                   off_assignment_visits=(len(by_type['off_assignment_program'])
                       if start.get('toolkit_version') in ('0.5.3-docker5','0.5.4-docker7') and tracking else ''),
                   unassisted_violation=bool(requests) and start.get('condition')=='unassisted')
        function_rows = {}
        def item(r):
            entry = r.get('function_entry','')
            return function_rows.setdefault(entry,dict(session_id=sid,program=row['program'],function_entry=entry,
                function_name=r.get('function_name',''),transitions=0,visits=0,revisits=0,dwell_seconds=0))
        for r in by_type['function_transition']: item(r)['transitions']+=1
        for r in by_type['function_dwell']:
            fn=item(r)
            fn['visits']+=int(bool(r.get('qualifies_visit')))
            fn['dwell_seconds']+=r['dwell_seconds']
        for fn in function_rows.values():
            fn['revisits']=max(0,fn['visits']-1)
            fn['dwell_seconds']=round(fn['dwell_seconds'],3)
            functions.append(fn)
        change_rows = by_type['program_change']
        if tracking:
            row.update(clicks=len(by_type['ghidra_click']), function_transitions=len(by_type['function_transition']),
                       distinct_functions=len(function_rows), visits=sum(f['visits'] for f in function_rows.values()),
                       revisits=sum(f['revisits'] for f in function_rows.values()),
                       function_dwell_seconds=round(sum(f['dwell_seconds'] for f in function_rows.values()),3),
                       comment_change_events=sum(r.get('change_type')=='COMMENT_CHANGED' for r in change_rows),
                       function_rename_events=sum(r.get('change_type')=='SYMBOL_RENAMED' and r.get('symbol_type')=='FUNCTION' for r in change_rows),
                       variable_rename_events=sum(r.get('change_type')=='SYMBOL_RENAMED' and r.get('symbol_type') in ('LOCAL_VAR','PARAMETER') for r in change_rows),
                       variable_symbol_added_events=sum(r.get('change_type')=='SYMBOL_ADDED' and r.get('symbol_type') in ('LOCAL_VAR','PARAMETER') for r in change_rows),
                       total_program_change_events=len(change_rows))
        snapshots={r['phase']:r['artifacts'] for r in by_type['artifact_snapshot']}
        if 'before' in snapshots and 'after' in snapshots:
            before={v['entry']:v for v in snapshots['before']}
            after={v['entry']:v for v in snapshots['after']}
            common=before.keys() & after.keys()
            row['net_function_renames']=sum(before[k]['name']!=after[k]['name'] for k in common)
            row['net_function_comment_changes']=sum(before[k]['comment']!=after[k]['comment'] for k in common)
            def varmap(fn):
                return {(v['storage'],v['first_use']):v['name'] for v in fn['variables']}
            row['net_existing_variable_renames']=0
            row['net_variable_additions']=0
            for k in common:
                a,b=varmap(before[k]),varmap(after[k])
                row['net_existing_variable_renames']+=sum(a[v]!=b[v] for v in a.keys() & b.keys())
                row['net_variable_additions']+=len(b.keys()-a.keys())
        diag = by_type['tracking_diagnostics'][-1] if by_type['tracking_diagnostics'] else {}
        for key in ('db_callback_batches','db_raw_records','modification_delta','domain_events_enabled','snapshot_scans','snapshot_changes'):
            row[key] = diag.get(key,'')
        if tracker_observed := by_type['artifact_observed_change']:
            for k in ('function_rename','function_comment','variable_rename','variable_addition','variable_removal'):
                row['observed_'+k+'_changes'] = sum(r.get('artifact_kind')==k for r in tracker_observed)
        elif diag and 'snapshot_scans' in diag:
            for k in ('function_rename','function_comment','variable_rename','variable_addition','variable_removal'):
                row['observed_'+k+'_changes'] = 0
        if tracking:
            net = sum(row.get(k,0) for k in ('net_function_renames','net_function_comment_changes','net_existing_variable_renames','net_variable_additions'))
            if net and not change_rows:
                row['artifact_tracking_quality'] = 'snapshot_only'
                row['tracking_quality'] = 'partial'
            elif net and (
                (row.get('net_function_comment_changes',0)>0 and not row.get('comment_change_events')) or
                (row.get('net_function_renames',0)>0 and not row.get('function_rename_events')) or
                (row.get('net_existing_variable_renames',0)>0 and not row.get('variable_rename_events')) or
                (row.get('net_variable_additions',0)>0 and not row.get('variable_symbol_added_events'))):
                row['artifact_tracking_quality'] = 'category_mismatch'
                row['tracking_quality'] = 'partial'
            elif not diag:
                row['artifact_tracking_quality'] = 'unverified_legacy'
            elif errors or not diag.get('domain_events_enabled') or (diag.get('modification_delta',0)>0 and not diag.get('db_raw_records')):
                row['artifact_tracking_quality'] = 'partial'
                row['tracking_quality'] = 'partial'
            elif change_rows:
                row['artifact_tracking_quality'] = 'events_observed'
            else:
                row['artifact_tracking_quality'] = 'no_tracked_changes_observed'
        # Independent channel validity: category mismatch does not invalidate navigation or snapshots.
        if tracking:
            clean_end=tracking_ended and end.get('status')=='complete'
            channels={r.get('channel','') for r in errors}
            row['navigation_tracking_quality']='ok' if clean_end and not any(c in ('navigation','click','detach_mouse','detach_locations') or not c for c in channels) else 'partial'
            row['net_artifact_quality']='ok' if clean_end and 'before' in snapshots and 'after' in snapshots and not any(c.startswith('snapshot_') or not c for c in channels) else 'partial'
            row['observed_artifact_quality']='ok' if clean_end and 'snapshot_scans' in diag and not any(c in ('artifact_poll','snapshot_before','snapshot_after') or not c for c in channels) else 'partial'
            if row['observed_artifact_quality']=='ok':
                for netkey,obskey in [('net_function_renames','observed_function_rename_changes'),('net_function_comment_changes','observed_function_comment_changes'),('net_existing_variable_renames','observed_variable_rename_changes'),('net_variable_additions','observed_variable_addition_changes')]:
                    if row.get(netkey,0)>row.get(obskey,0):
                        row['observed_artifact_quality']='partial'
        sessions.append(row)
        edits.extend(change_rows)
        for r in requests:
            iid=r.get('interaction_id')
            response=next((v for v in responses if v.get('interaction_id')==iid),{})
            decision=next((v for v in reversed(events) if v.get('interaction_id')==iid and v['event'] in ('applied','declined','no_change')), {})
            outcome=[v['event'] for v in events if v.get('interaction_id')==iid and v['event'] in ('applied','declined','no_change','error','truncated','format_error','no_suggestions','response_format_normalized')]
            interactions.append(dict(r, model=response.get('model',''),response=response.get('response',''),
                 elapsed_seconds=response.get('elapsed_seconds',''),prompt_tokens=response.get('prompt_tokens',''),
                 output_tokens=response.get('output_tokens',''),done_reason=response.get('done_reason',''),outcome=';'.join(outcome),old_name=decision.get('old_name',''),new_name=decision.get('new_name','')))
    return sessions,functions,edits,interactions

SESSION_FIELDS='session_id participant_id experience experience_years condition program prior_exposure started_at ended_at session_seconds status tracking_quality tracking_errors executable_sha256 model_assigned annotation_mode_at_start toolkit_version docker_run_id requests responses checkpoints truncated errors format_errors no_suggestions normalized_responses applied declined no_change prompt_tokens output_tokens total_response_seconds clicks function_transitions distinct_functions visits revisits function_dwell_seconds comment_change_events function_rename_events variable_rename_events variable_symbol_added_events total_program_change_events artifact_tracking_quality navigation_tracking_quality net_artifact_quality observed_artifact_quality db_callback_batches db_raw_records modification_delta domain_events_enabled snapshot_scans snapshot_changes observed_function_rename_changes observed_function_comment_changes observed_variable_rename_changes observed_variable_addition_changes observed_variable_removal_changes net_function_renames net_function_comment_changes net_existing_variable_renames net_variable_additions writeup_file off_assignment_visits unassisted_violation'.split()
def export_all(path=None, output=None):
    path=Path(path or LOG_PATH)
    output=Path(output or path.parent)
    output.mkdir(parents=True,exist_ok=True)
    s,f,e,i=summarize(records(path))
    write_csv(output/'session_results.csv',s,SESSION_FIELDS)
    write_csv(output/'function_results.csv',f,'session_id program function_entry function_name transitions visits revisits dwell_seconds'.split())
    write_csv(output/'observed_artifact_changes.csv',[r for r in records(path) if r.get('event')=='artifact_observed_change'],'session_id participant_id program timestamp artifact_kind function_entry storage first_use old_value new_value method'.split())
    write_csv(output/'edit_events.csv',e,'session_id participant_id program timestamp change_type event_id address symbol_type symbol_id symbol_name symbol_resolution old_value new_value'.split())
    write_csv(output/'llm_interactions.csv',i,'session_id participant_id program timestamp task function address interaction_id chat_id chat_turn annotation_mode model elapsed_seconds prompt_tokens output_tokens done_reason outcome old_name new_name prompt response'.split())
    return output/'session_results.csv'

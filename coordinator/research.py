"""Researcher-only exports and descriptive reports; no LLM grading or network access."""
import argparse
import csv
import html
import json
import math
import os
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from collect import collect
from grade import FIELDS, score
from StudyData import records
from ExcelReview import build_workbook, workbook_reviews, refresh_workbook

RESPONSE_FIELDS = ('session_id participant_id program condition session_status eligible '
                   'interaction_id task function address model timestamp outcome truncated '
                   'elapsed_seconds prompt_tokens output_tokens prompt response writeup_available '
                   'writeup correctness error_in_response matching_writeup_error '
                   'writeup_error_evidence reviewer_notes').split()
SUGGESTION_FIELDS = ('session_id participant_id program eligible interaction_id suggestion_index '
                     'task old_name proposed_value decision applied correctness reviewer_notes').split()
CORRECTNESS = {'correct', 'partly_correct', 'incorrect', 'unsure'}
ERROR_MATCH = {'yes', 'no', 'unclear', 'not_applicable'}

def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def cell(value):
    # Keep CSV text safe to open in a spreadsheet. Raw logs remain unchanged.
    if isinstance(value, str) and (value.startswith(('\t','\r','\n')) or value.lstrip().startswith(('=', '+', '-', '@'))):
        return "'" + value
    return value

def write_csv(path, rows, fields, safe=True):
    with path.open('x', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows({k: cell(r.get(k, '')) if safe else r.get(k, '') for k in fields} for r in rows)

def eligible(row):
    return (row.get('condition') in ('assisted','unassisted')
            and row.get('status') == 'complete'
            and row.get('program') in ('rpc.out','secrets.out')
            and row.get('unassisted_violation','').lower() != 'true'
            and int(row.get('off_assignment_visits') or 0) == 0)

def build_worksheets(folder):
    sessions = {r['session_id']:r for r in read_csv(folder/'session_results.csv')}
    interactions = read_csv(folder/'llm_interactions.csv')
    events = defaultdict(list)
    for event in records(folder/'combined.jsonl'):
        if event.get('interaction_id'):
            events[(event.get('session_id'), event['interaction_id'])].append(event)
    responses, suggestions = [], []
    seen = set()
    for r in interactions:
        sid, iid = r['session_id'], r['interaction_id']
        if not iid or (sid,iid) in seen:
            raise ValueError('Missing or duplicate interaction ID in session ' + sid)
        seen.add((sid,iid))
        history = events[(sid,iid)]
        replies = [e for e in history if e['event']=='response']
        if not replies:
            continue  # failed requests are included separately in feature statistics
        if len(replies) != 1:
            raise ValueError('Multiple response events for interaction ' + iid)
        s = sessions[sid]
        path = folder/'writeups'/(sid+'.txt')
        writeup = path.read_text(encoding='utf-8') if path.is_file() else ''
        base = {**r, 'condition':s['condition'], 'session_status':s['status'],
                'eligible': 'yes' if eligible(s) else 'no',
                'truncated': 'yes' if replies[0].get('done_reason')=='length' or
                any(e['event']=='truncated' for e in history) else 'no',
                'writeup_available':'yes' if writeup.strip() else 'no', 'writeup':writeup}
        responses.append(base)
        def add(old, proposed, decision, applied):
            suggestions.append({**base, 'suggestion_index':len([x for x in suggestions if x['session_id']==sid and x['interaction_id']==iid])+1,
                                'old_name':old, 'proposed_value':proposed, 'decision':decision, 'applied':applied})
        approvals = [e for e in history if e['event']=='approval']
        actions = [e for e in history if e['event'] in ('applied','declined')]
        if r['task']=='rename_variables' and approvals:
            a = approvals[-1]
            chosen = {tuple(v) for v in a.get('approved',[])}
            applied = {(e.get('old_name'),e.get('new_name')) for e in actions if e['event']=='applied'}
            stopped = False
            for old,new in a.get('proposed',[]):
                decision = 'not_offered' if stopped else 'accepted' if (old,new) in chosen else 'rejected'
                add(old,new,decision,'yes' if (old,new) in applied else 'no')
                if (old,new) in chosen: stopped=True
        elif r['task'] in ('rename_function','summary') and actions:
            a=actions[-1]
            add(a.get('old_name',''), a.get('new_name','') if r['task']=='rename_function' else r['response'],
                'accepted' if a['event']=='applied' else 'rejected','yes' if a['event']=='applied' else 'no')
    return responses,suggestions

def prepare(data, root, name):
    target = root/name
    collect(data,target)
    responses,suggestions = build_worksheets(target)
    write_csv(target/'review_responses.csv',responses,RESPONSE_FIELDS)
    write_csv(target/'review_suggestions.csv',suggestions,SUGGESTION_FIELDS)
    sessions=read_csv(target/'session_results.csv')
    for rater in ('R1','R2','adjudicated'):
        rows=[dict(session_id=s['session_id'],rater_id=rater) for s in sessions if s.get('writeup_file') and eligible(s)]
        write_csv(target/(rater+'_rubric.csv'),rows,FIELDS)
    build_workbook(target,target/'review_workbook.xlsx')
    print('Review sheets ready:', target)

def reviewed(path, originals, keys, allowed, rows=None):
    """Only read the editable fields, never trust edited copies of log evidence."""
    index = {tuple(str(r[k]) for k in keys):r for r in originals}
    result = []
    seen = set()
    for row in (read_csv(path) if rows is None else rows):
        key = tuple(row[k] for k in keys)
        if key not in index or key in seen:
            raise ValueError(f'Unknown or duplicate review key in {path.name}: {key}')
        seen.add(key)
        merged = dict(index[key])
        for field, values in allowed.items():
            val = row.get(field,'').strip().lower()
            if val and val not in values:
                raise ValueError(f'{field} for {key}: invalid value {val!r}')
            merged[field]=val
        for field in ('reviewer_notes','error_in_response','writeup_error_evidence'):
            merged[field]=row.get(field,'').strip()
        if merged.get('matching_writeup_error')=='yes':
            if merged.get('correctness') not in ('incorrect','partly_correct') or merged.get('writeup_available')!='yes' or not merged['error_in_response'] or not merged['writeup_error_evidence']:
                raise ValueError(f'Matching error requires an inaccurate response, submitted writeup and evidence: {key}')
        if merged.get('matching_writeup_error') in ('yes','no','unclear') and (merged.get('correctness') not in ('incorrect','partly_correct') or merged.get('writeup_available')!='yes'):
            raise ValueError(f'Only inaccurate responses with a submitted writeup can be checked for matching errors: {key}')
        result.append(merged)
    # Missing rows are unreviewed, not negative results.
    result.extend(dict(r) for k,r in index.items() if k not in seen)
    return result

def number(x):
    if x is None or x=='': return None
    v=float(x)
    if not math.isfinite(v) or v<0: raise ValueError(f'Invalid nonnegative numeric value {x}')
    return v

def mean(vals):
    n=[v for v in vals if v is not None]
    return round(statistics.mean(n),3) if n else ''

def percent(n,d):
    return round(100*n/d,2) if d else ''

def feature_stats(interactions, responses, suggestions, allowed_ids):
    tasks=sorted({r['task'] for r in interactions if r['session_id'] in allowed_ids})
    rows=[]
    for task in tasks:
        req=[r for r in interactions if r['session_id'] in allowed_ids and r['task']==task]
        all_resp=[r for r in responses if r['session_id'] in allowed_ids and r['task']==task]
        grades=[r for r in all_resp if r.get('correctness') in ('correct','incorrect','partly_correct')]
        errors=[r for r in grades if r['correctness']!='correct' and r['writeup_available']=='yes']
        assessed=[r for r in errors if r.get('matching_writeup_error') in ('yes','no')]
        su=[r for r in suggestions if r['session_id'] in allowed_ids and r['task']==task and r['decision'] in ('accepted','rejected')]
        graded_su=[r for r in su if r.get('correctness') in ('correct','incorrect','partly_correct')]
        rows.append(dict(task=task, requests=len(req), responses=len(all_resp),
                         mean_latency_seconds=mean([number(r['elapsed_seconds']) for r in all_resp]),
                         mean_prompt_tokens=mean([number(r['prompt_tokens']) for r in all_resp]),
                         mean_output_tokens=mean([number(r['output_tokens']) for r in all_resp]),
                         truncated=sum(r['truncated']=='yes' for r in all_resp),
                         request_error_events=sum('error' in r['outcome'].split(';') for r in req),
                         format_errors=sum('format_error' in r['outcome'].split(';') for r in req),
                         no_suggestions=sum('no_suggestions' in r['outcome'].split(';') for r in req),
                         normalized_responses=sum('response_format_normalized' in r['outcome'].split(';') for r in req),
                         response_grades=len(grades), correct=sum(r['correctness']=='correct' for r in grades),
                         partly_correct=sum(r['correctness']=='partly_correct' for r in grades),
                         incorrect=sum(r['correctness']=='incorrect' for r in grades),
                         inaccurate_with_writeups=len(errors), matching_error_assessed=len(assessed),
                         matching_error_yes=sum(r['matching_writeup_error']=='yes' for r in assessed),
                         suggestions_offered=len(su), accepted=sum(r['decision']=='accepted' for r in su),
                         suggestions_graded=len(graded_su),
                         incorrect_accepted=sum(r['correctness']=='incorrect' and r['decision']=='accepted' for r in graded_su),
                         incorrect_rejected=sum(r['correctness']=='incorrect' and r['decision']=='rejected' for r in graded_su),
                         correct_accepted=sum(r['correctness']=='correct' and r['decision']=='accepted' for r in graded_su),
                         correct_rejected=sum(r['correctness']=='correct' and r['decision']=='rejected' for r in graded_su),
                         fully_correct_pct=percent(sum(r['correctness']=='correct' for r in grades),len(grades)),
                         error_overlap_pct=percent(sum(r['matching_writeup_error']=='yes' for r in assessed),len(assessed)),
                         acceptance_pct=percent(sum(r['decision']=='accepted' for r in su),len(su))))
    return rows

FEATURE_FIELDS = ('task requests responses mean_latency_seconds mean_prompt_tokens mean_output_tokens '
                  'truncated request_error_events format_errors no_suggestions normalized_responses response_grades correct partly_correct incorrect '
                  'inaccurate_with_writeups matching_error_assessed matching_error_yes suggestions_offered '
                  'accepted suggestions_graded incorrect_accepted incorrect_rejected correct_accepted correct_rejected fully_correct_pct error_overlap_pct acceptance_pct').split()

def load_scores(folder, sessions, review_rows=None):
    valid = {r['session_id'] for r in sessions if eligible(r) and r.get('writeup_file')}
    seen = set()
    rows = []
    for r in (read_csv(folder/'adjudicated_rubric.csv') if review_rows is None else review_rows):
        sid = r['session_id']
        if sid not in valid or sid in seen:
            raise ValueError(f'Unknown or duplicate adjudicated session {sid}')
        seen.add(sid)
        if all(not r.get(k,'').strip() for k in FIELDS[2:10]):
            continue
        r['score'] = score(r)  # partial filled rubric is an error
        rows.append(r)
    return rows

def esc(x):
    return html.escape(str(x), quote=True)

# Convert internal field names to human-facing report labels only.
DISPLAY_LABELS = {
    'n': 'Number of Pairs',
    'task': 'AI Feature',
    'mean_session_seconds': 'Average Analysis Time (s)',
    'mean_clicks': 'Average Clicks',
    'mean_visits': 'Average Function Visits',
    'session_seconds': 'Analysis Time (s)',
    'function_dwell_seconds': 'Function Dwell Time (s)',
    'visits': 'Function Visits',
    'revisits': 'Function Revisits',
    'understanding_score': 'Comprehension Score (0–8)',
    'understanding_per_minute': 'Comprehension Score per Minute',
    'requests': 'AI Requests',
    'responses': 'AI Responses',
    'mean_latency_seconds': 'Average Response Time (s)',
    'mean_prompt_tokens': 'Average Prompt Tokens',
    'mean_output_tokens': 'Average Output Tokens',
    'response_grades': 'Reviewed Responses',
    'request_error_events': 'Request Errors',
    'inaccurate_with_writeups': 'Inaccurate Responses with Writeups',
    'matching_error_assessed': 'Errors Checked for Overlap',
    'matching_error_yes': 'Matching Writeup Errors',
    'fully_correct_pct': 'Fully Correct (%)',
    'error_overlap_pct': 'Error Overlap (%)',
    'acceptance_pct': 'Acceptance Rate (%)',
    'correct_accepted': 'Correct Suggestions Accepted',
    'correct_rejected': 'Correct Suggestions Rejected',
    'incorrect_accepted': 'Incorrect Suggestions Accepted',
    'incorrect_rejected': 'Incorrect Suggestions Rejected',
    'summary': 'Function Summary',
    'rename_function': 'Function Renaming',
    'rename_variables': 'Variable Renaming',
    'identify_source': 'Source Identification',
    'review': 'Vulnerability Review',
    'library_documentation': 'Library Documentation',
    'custom': 'Custom Prompt',
    'chat': 'Function Chat',
    'review_source': 'Review Source',
    'xlsx': 'Excel',
    'csv': 'CSV',
    'understanding_score_assisted': 'Assisted',
    'understanding_score_unassisted': 'Unassisted',
    'session_seconds_assisted': 'Assisted',
    'session_seconds_unassisted': 'Unassisted',
    'visits_assisted': 'Assisted',
    'visits_unassisted': 'Unassisted',
}
DISPLAY_ACRONYMS = {'ai': 'AI', 'llm': 'LLM', 'id': 'ID', 'rpc': 'RPC', 'db': 'DB'}

def display_label(value):
    raw = str(value)
    if raw in DISPLAY_LABELS:
        return DISPLAY_LABELS[raw]
    return ' '.join(DISPLAY_ACRONYMS.get(word, word.capitalize()) for word in raw.replace('_', ' ').split())

def display_cell(field, value):
    # Keep raw numeric values and identifiers intact; only format categories.
    return display_label(value) if field in ('condition', 'metric', 'task') and value != '' else value

def table(rows, fields):
    if not rows: return '<p>No available observations.</p>'
    return ('<div class="scroll"><table><thead><tr>' +
            ''.join('<th>'+esc(display_label(f))+'</th>' for f in fields) + '</tr></thead><tbody>' +
            ''.join('<tr>'+''.join('<td>'+esc(display_cell(f,r.get(f,'')))+'</td>' for f in fields)+'</tr>' for r in rows) +
            '</tbody></table></div>')

def chart(rows, title, label, keys, maximum=None):
    if not rows: return '<p>No available observations for '+esc(title)+'.</p>'
    maximum = maximum or max([number(r.get(k)) or 0 for r in rows for k in keys]+[1])
    if not any(number(row.get(k)) is not None for row in rows for k in keys): return '<p>No available observations for '+esc(title)+'.</p>'
    items=[]
    for row in rows:
        items.append('<strong>'+esc(display_cell(label,row[label]))+'</strong>')
        for j,key in enumerate(keys):
            v=number(row.get(key))
            if v is None: continue
            items.append('<div class="barrow"><span>'+esc(display_label(key))+'</span><div class="track"><div class="bar c'+str(j%3)+'" style="width:'+str(round(100*v/maximum,3))+'%"></div></div><b>'+esc(round(v,3))+'</b></div>')
    return '<h3>'+esc(title)+'</h3><div class="chart">'+''.join(items)+'</div>'

def report(root, name, report_name, xlsx=False):
    folder=root/name
    sessions=read_csv(folder/'session_results.csv')
    interactions=read_csv(folder/'llm_interactions.csv')
    originals,suggestions=build_worksheets(folder)
    input_rows=workbook_reviews(folder/'review_workbook.xlsx') if xlsx else {}
    responses=reviewed(folder/'review_responses.csv', originals,
                       ('session_id','interaction_id'),
                       {'correctness':CORRECTNESS,'matching_writeup_error':ERROR_MATCH},input_rows.get('review_responses'))
    suggestions=reviewed(folder/'review_suggestions.csv',suggestions,
                         ('session_id','interaction_id','suggestion_index'),{'correctness':CORRECTNESS},input_rows.get('review_suggestions'))
    grades=load_scores(folder,sessions,input_rows.get('adjudicated_rubric'))
    ids={s['session_id'] for s in sessions if eligible(s)}
    pilot_ids={s['session_id'] for s in sessions if s['condition']=='pilot'}
    stats=feature_stats(interactions,responses,suggestions,ids)
    pilot_stats=feature_stats(interactions,responses,suggestions,pilot_ids)
    out=folder/report_name
    out.mkdir(exist_ok=False)
    write_csv(out/'adjudicated_scores.csv',grades,FIELDS)
    write_csv(out/'feature_results.csv',stats,FEATURE_FIELDS)
    write_csv(out/'pilot_feature_results.csv',pilot_stats,FEATURE_FIELDS)
    # Retain individualized adjudication, including explicit review coverage.
    write_csv(out/'reviewed_responses.csv',responses,RESPONSE_FIELDS)
    write_csv(out/'reviewed_suggestions.csv',suggestions,SUGGESTION_FIELDS)
    subprocess.run([sys.executable,str(Path(__file__).with_name('analyze.py')),
                    str(folder/'session_results.csv'),str(out/'adjudicated_scores.csv'),
                    str(out/'paired_results.csv')],check=True)
    pairs=read_csv(out/'paired_results.csv')
    summary=[]
    for cond in ('assisted','unassisted')+ (('pilot',) if pilot_ids else ()):
        ss=[s for s in sessions if s['condition']==cond and (cond=='pilot' or s['session_id'] in ids)]
        summary.append(dict(condition=cond,sessions=len(ss),completed=sum(s['status']=='complete' for s in ss),
                            mean_session_seconds=mean([number(s['session_seconds']) for s in ss if s['status']=='complete']),
                            mean_clicks=mean([number(s['clicks']) for s in ss if s.get('navigation_tracking_quality')=='ok']),
                            mean_visits=mean([number(s['visits']) for s in ss if s.get('navigation_tracking_quality')=='ok']),
                            requests=sum(int(s['requests'] or 0) for s in ss)))
    write_csv(out/'condition_summary.csv',summary,list(summary[0]))
    diff=[]
    if pairs:
        for k in pairs[0]:
            if not k.endswith('_difference'):continue
            vals=[float(r[k]) for r in pairs if r.get(k,'')!='']
            diff.append(dict(metric=k[:-11],n=len(vals),mean_difference=round(statistics.mean(vals),3) if vals else '',median_difference=round(statistics.median(vals),3) if vals else ''))
    write_csv(out/'paired_summary.csv',diff,['metric','n','mean_difference','median_difference'])
    eligible_res=[r for r in responses if r['session_id'] in ids]
    eligible_sug=[r for r in suggestions if r['session_id'] in ids and r['decision']!='not_offered']
    reviewed_res=sum(r.get('correctness') in ('correct','partly_correct','incorrect') for r in eligible_res)
    reviewed_sug=sum(r.get('correctness') in ('correct','partly_correct','incorrect') for r in eligible_sug)
    details={'sessions':len(sessions),'eligible_sessions':len(ids),'pilot_sessions':len(pilot_ids),
             'graded_sessions':len(grades),'complete_graded_pairs':len(pairs),
             'eligible_responses':len(eligible_res),'graded_responses':reviewed_res,
             'eligible_offered_suggestions':len(eligible_sug),'graded_suggestions':reviewed_sug, 'review_source':'xlsx' if xlsx else 'csv'}
    (out/'report_manifest.json').write_text(json.dumps(details,indent=2),encoding='utf-8')
    css='''body{font:16px system-ui,sans-serif;background:#f5f7fa;color:#17243a;margin:0}main{max-width:1100px;margin:auto;padding:32px}h1{margin:0}h2{margin-top:32px}.muted{color:#526477}.cards{display:flex;flex-wrap:wrap;gap:12px}.card{padding:16px;background:white;border-radius:12px;min-width:125px;flex:1;border:1px solid #dce4ed}.card b{font-size:26px;display:block}section{background:white;border:1px solid #dce4ed;border-radius:12px;padding:20px;margin:20px 0}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:9px;border-bottom:1px solid #e2e7ed;text-align:left}th{background:#edf2f7}.chart{display:grid;gap:6px}.barrow{display:grid;grid-template-columns:minmax(120px,210px) 1fr 64px;align-items:center;gap:10px;font-size:13px}.track{height:12px;background:#edf2f7;border-radius:4px;overflow:hidden}.bar{height:12px;background:#168b83}.c1{background:#6379ab}.c2{background:#d19c43}a{color:#186484}'''
    cards=''.join('<div class="card"><b>'+esc(display_label(v) if k=='review_source' else v)+'</b>'+esc(display_label(k))+'</div>' for k,v in details.items())
    body='<h1>Analysis Report</h1><p class="muted">Snapshot '+esc(display_label(name))+' · Descriptive Results · Researcher Only</p><div class="cards">'+cards+'</div>'
    body+='<section><h2>Session Overview</h2><p>Session counts, completion status, average analysis time, clicks, function visits, and total AI requests by condition.</p>'+table(summary,list(summary[0]))+'</section>'
    body+='<section><h2>Paired Analysis</h2><p>Compares comprehension scores, analysis time, and function visits for each participant in both conditions. Differences are assisted minus unassisted.</p>'+chart(pairs,'Comprehension (0–8)','participant_id',['understanding_score_assisted','understanding_score_unassisted'],8)+chart(pairs,'Analysis Duration (seconds)','participant_id',['session_seconds_assisted','session_seconds_unassisted'])+chart(pairs,'Function Visits','participant_id',['visits_assisted','visits_unassisted'])+table(diff,['metric','n','mean_difference','median_difference'])+'</section>'
    body+='<section><h2>LLM Feature Performance</h2><p>Shows AI feature usage, response times, token counts, and request outcomes.</p>'+chart(stats,'Mean Response Latency (seconds)','task',['mean_latency_seconds'])+chart(stats,'Feature Usage','task',['requests','responses'])+table(stats,FEATURE_FIELDS[:14])+'</section>'
    body+='<section><h2>AI Errors and Participant Writeups</h2><p>Shows the accuracy of reviewed AI responses and whether identified errors also appear in participant writeups.</p>'+table(stats,['task','response_grades','correct','partly_correct','incorrect','inaccurate_with_writeups','matching_error_assessed','matching_error_yes','fully_correct_pct','error_overlap_pct'])+'<h3>Suggestion Reliance</h3><p>Shows which AI suggestions were accepted or rejected, grouped by reviewed correctness.</p>'+table(stats,['task','suggestions_offered','accepted','suggestions_graded','correct_accepted','correct_rejected','incorrect_accepted','incorrect_rejected','acceptance_pct'])+'</section>'
    if pilot_ids: body+='<section><h2>Pilot diagnostics (excluded from research results)</h2><p>AI feature usage and response outcomes from pilot sessions.</p>'+table(pilot_stats,FEATURE_FIELDS[:14])+'</section>'
    body+='<p>Results are descriptive. Paired comparisons use eligible completed sessions with both grades. Missing reviews are excluded from accuracy rates; matching errors do not establish causation. Prior exposure requires separate review.</p><p>All supporting CSVs and the report manifest are in this report folder. Full raw prompts and writeups are private researcher data. Review before sharing.</p>'
    (out/'summary.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Analysis Report</title><style>'+css+'</style></head><body><main>'+body+'</main></body></html>',encoding='utf-8')
    build_workbook(out,out/'results_workbook.xlsx',review=False)
    print('Report:',out/'summary.html')

def safe_name(value):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}',value):
        raise argparse.ArgumentTypeError('Use letters, digits, underscores or hyphens.')
    return value

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path(os.environ.get('REALLM_DATA','experiment_data')))
    p.add_argument('--results',type=Path,default=Path(os.environ.get('REALLM_RESULTS','analysis_results')))
    sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('prepare');a.add_argument('snapshot',type=safe_name)
    a=sub.add_parser('report');a.add_argument('snapshot',type=safe_name);a.add_argument('report',type=safe_name);a.add_argument('--xlsx',action='store_true',help='Read edits from review_workbook.xlsx instead of CSVs')
    a=sub.add_parser('workbook');a.add_argument('snapshot',type=safe_name);a.add_argument('--refresh',action='store_true',help='Preserve existing Excel reviews and back up before reformatting');a.add_argument('--recover-missing',action='store_true',help='With --refresh, recover absent review tabs using current CSV values; preserve existing workbook as backup')
    args=p.parse_args()
    if args.command=='prepare':prepare(args.data,args.results,args.snapshot)
    elif args.command=='workbook':
        if args.recover_missing and not args.refresh:p.error('--recover-missing requires --refresh')
        folder=args.results/args.snapshot
        destination=folder/'review_workbook.xlsx'
        if args.refresh and destination.exists():
            updated,backup=refresh_workbook(folder,destination,recover_missing=args.recover_missing)
            print('Updated:',updated,'\nBackup:',backup)
        else:print(build_workbook(folder,destination))
    else:report(args.results,args.snapshot,args.report,args.xlsx)

if __name__=='__main__':
    main()

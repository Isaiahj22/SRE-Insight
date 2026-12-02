"""Pairs complete assisted/unassisted sessions; reports descriptive differences, not causal proof."""
import argparse,csv,statistics
from pathlib import Path
from collections import defaultdict
def load(path):
    with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('sessions');p.add_argument('adjudicated_scores');p.add_argument('output');a=p.parse_args()
    groups=defaultdict(list)
    scores={}
    for row in load(a.adjudicated_scores):
        sid=row['session_id']
        if sid in scores:raise ValueError('One adjudicated score per session is required.')
        value=int(row['score'])
        if not 0<=value<=8:raise ValueError('Score must be 0–8.')
        scores[sid]=value
    for row in load(a.sessions):
        if row['condition'] in ('assisted','unassisted') and row['status']=='complete' and row['program'] in ('rpc.out','secrets.out'):
            groups[row['participant_id']].append(row)
    metrics=['session_seconds','clicks','function_transitions','visits','function_dwell_seconds','comment_change_events','function_rename_events','variable_rename_events','observed_function_comment_changes','observed_function_rename_changes','observed_variable_rename_changes','observed_variable_addition_changes','net_function_comment_changes','net_function_renames','net_existing_variable_renames','net_variable_additions','requests','understanding_score','understanding_per_minute']
    rows=[]
    for pid, group in sorted(groups.items()):
        arms={r['condition']:r for r in group}
        if len(group)!=2 or len(arms)!=2 or len({r['program'] for r in group})!=2:
            print('Excluded ambiguous/incomplete pair:',pid);continue
        if any(r['session_id'] not in scores for r in group):
            print('Missing score:',pid);continue
        for r in group:
            r['understanding_score']=scores[r['session_id']]
            seconds=float(r['session_seconds'])
            r['understanding_per_minute']=r['understanding_score']/(seconds/60) if seconds>0 else ''
        assisted,unassisted=arms['assisted'],arms['unassisted']
        row=dict(participant_id=pid,assisted_binary=assisted['program'],unassisted_binary=unassisted['program'],
                 experience=assisted['experience'],prior_exposure=','.join(r.get('prior_exposure','unknown') or 'unknown' for r in group),
                 tracking_quality=','.join(r['tracking_quality'] for r in group))
        if any(r.get('unassisted_violation','').lower()=='true' for r in group):
            print('Excluded toolkit LLM violation:',pid);continue
        if any(int(r.get('off_assignment_visits') or 0)>0 for r in group):
            print('Excluded observed off-assignment program switch:',pid);continue
        for m in metrics:
            av,uv=assisted.get(m,''),unassisted.get(m,'')
            if m.startswith('observed_'):
                good=all(r.get('observed_artifact_quality')=='ok' for r in group)
            elif m.startswith('net_'):
                good=all(r.get('net_artifact_quality')=='ok' for r in group)
            elif m in ('comment_change_events','function_rename_events','variable_rename_events'):
                good=all(r.get('tracking_quality')=='ok' and r.get('artifact_tracking_quality') in ('events_observed','no_tracked_changes_observed') for r in group)
            elif m in ('clicks','function_transitions','visits','function_dwell_seconds'):
                good=all(r.get('navigation_tracking_quality',r.get('tracking_quality'))=='ok' for r in group)
            else:
                good=True
            if not good: av=uv=''
            row[m+'_assisted']=av;row[m+'_unassisted']=uv
            row[m+'_difference']=round(float(av)-float(uv),4) if av!='' and uv!='' else ''
        rows.append(row)
    fields=['participant_id','assisted_binary','unassisted_binary','experience','prior_exposure','tracking_quality']+[m+'_'+v for m in metrics for v in ('assisted','unassisted','difference')]
    with open(a.output,'x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    print('Complete pairs:',len(rows))
    for m in metrics:
        values=[r[m+'_difference'] for r in rows if r[m+'_difference']!='']
        if values:print(m,'n=',len(values),'mean assisted-minus-unassisted=',round(statistics.mean(values),3),'median=',round(statistics.median(values),3))
    print('Review exposure and protocol deviations separately; these differences are descriptive only.')

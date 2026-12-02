"""Independent writeup scoring; NEVER distribute to participants."""
import csv,argparse
from pathlib import Path
FIELDS=['session_id','rater_id','checkpoint_1','checkpoint_2','checkpoint_3','checkpoint_4','checkpoint_5','checkpoint_6','checkpoint_7','full_solution','misunderstandings','notes','score']
def score(row):
    keys=FIELDS[2:10]
    if any(row[k] not in ('0','1') for k in keys):
        raise ValueError('All seven checkpoints and full_solution must be 0 or 1.')
    return 8 if row['full_solution']=='1' else sum(int(row[k]) for k in keys[:-1])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('sessions',type=Path);p.add_argument('output',type=Path);p.add_argument('--rater',default='R1')
    p.add_argument('--score',action='store_true',help='Read filled rubric and write scores to a new file')
    a=p.parse_args()
    with a.sessions.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    if a.score:
        for row in rows: row['score']=score(row)
    else:
        rows=[dict(session_id=r['session_id'],rater_id=a.rater) for r in rows if r.get('writeup_file')]
    with a.output.open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,extrasaction='ignore');w.writeheader();w.writerows(rows)

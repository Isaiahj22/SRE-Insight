"""Generate a reproducible approximately balanced crossover assignment."""
import argparse,csv,random
from pathlib import Path

def assignments(ids,seed):
    if len(set(ids))!=len(ids) or not ids: raise ValueError('Provide unique pseudonymous IDs.')
    seq=[('rpc.out','assisted','secrets.out','unassisted'),
         ('rpc.out','unassisted','secrets.out','assisted'),
         ('secrets.out','assisted','rpc.out','unassisted'),
         ('secrets.out','unassisted','rpc.out','assisted')]
    # Full blocks of four; a remainder of two uses opposite sequences.
    n=len(ids); rng=random.Random(seed); order=[]
    for _ in range(n//4):
        block=list(seq); rng.shuffle(block); order.extend(block)
    if n%4==2:
        order.extend(rng.choice([[seq[0],seq[2]],[seq[1],seq[3]]]))
    else:
        order.extend(rng.sample(seq,n%4))
    rng.shuffle(order)
    return [(pid,*entry) for pid,entry in zip(ids,order)]
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('ids',nargs='+');p.add_argument('--seed',type=int,default=42);p.add_argument('--out',default='assignments.csv');a=p.parse_args()
    with Path(a.out).open('x',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(['participant_id','first_binary','first_condition','second_binary','second_condition']);w.writerows(assignments(a.ids,a.seed))

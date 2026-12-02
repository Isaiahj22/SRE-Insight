"""Preserve originals; combine Docker session logs and collect blinded writeups."""
import argparse
import json
import shutil
import sys
from pathlib import Path
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'reallm_toolkit'))
from StudyData import records, export_all

def collect(data, out):
    if out.exists():
        raise FileExistsError(f"Output exists: {out}")
    rows=[]; owners={}; writeups={}; runs=[]
    for run in sorted(data.iterdir()):
        raw=run/'logs'/'interactions.jsonl'
        if not raw.is_file(): continue
        entries=records(raw)
        if not entries: continue
        for r in entries:
            sid=r.get('session_id')
            if not sid: continue
            if str(UUID(sid))!=sid: raise ValueError(f"Invalid session ID: {sid}")
            if sid in owners and owners[sid]!=run.name:
                raise ValueError(f"Session ID duplicated across runs: {sid}")
            owners[sid]=run.name
            if r.get('event')=='writeup_submitted':
                src=run/'logs'/'writeups'/(sid+'.txt')
                if not src.is_file(): raise FileNotFoundError(src)
                writeups[sid]=src
        rows.extend(entries); runs.append(run.name)
    if not rows: raise ValueError("No completed log files found.")
    out.mkdir(parents=True)
    (out/'writeups').mkdir()
    raw=out/'combined.jsonl'
    with raw.open('x',encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    for sid,src in writeups.items(): shutil.copy2(src,out/'writeups'/(sid+'.txt'))
    result=export_all(raw,out)
    (out/'collection_manifest.json').write_text(json.dumps({'runs':runs,'rows':len(rows),'writeups':len(writeups)},indent=2),encoding='utf-8')
    print(result)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    collect(a.data,a.out)

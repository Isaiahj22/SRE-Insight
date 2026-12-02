import csv
import hashlib
import json
import random
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
from OllamaClient import query
from AnnotationPolicy import filter_code
from ExperimentLogger import LOG_PATH

CONDITIONS = ('baseline', 'correct', 'incorrect')

def make_prompt(case, code, condition):
    clean = filter_code(code, 'exclude')
    if condition != 'baseline':
        key = condition + '_annotation'
        clean = '/* [AI-generated; verify independently]\n' + case[key] + '\n*/\n' + clean
    return case['question'] + '\n\nDECOMPILED CODE:\n' + clean

def plan(cases, models, repeats, seed):
    jobs = [(case, model, trial, condition) for case in cases for model in models for trial in range(1, repeats+1) for condition in CONDITIONS]
    random.Random(seed).shuffle(jobs)
    return jobs

def evaluate(cases, models, repeats, seed, extract, cancelled=lambda:False, report=print, query_fn=query, root=None):
    run_id = str(uuid4())
    folder = Path(root or LOG_PATH.parent / 'evaluation_runs') / run_id
    folder.mkdir(parents=True)
    options = {'temperature':0, 'num_ctx':8192, 'num_predict':1024}
    jobs = plan(cases, models, repeats, seed)
    (folder/'manifest.json').write_text(json.dumps(dict(run_id=run_id, seed=seed, repeats=repeats, models=models, options=options, cases=cases, planned_requests=len(jobs)), indent=2), encoding='utf-8')
    codes = {case['id']:extract(case) for case in cases}
    for index, (case, model, trial, condition) in enumerate(jobs, 1):
        if cancelled(): break
        code = codes[case['id']]
        prompt = make_prompt(case, code, condition)
        row = dict(run_id=run_id, order=index, case_id=case['id'], program=case['program'], address=case['address'], model=model, trial=trial, condition=condition, timestamp=datetime.now(timezone.utc).isoformat(), code_sha256=hashlib.sha256(filter_code(code,'exclude').encode()).hexdigest(), prompt=prompt, ground_truth=case['ground_truth'])
        report(f'{index}/{len(jobs)} {case["id"]} {model} {condition} trial {trial}')
        try:
            response, metrics = query_fn(prompt, model=model, options=options)
            row.update(metrics, response=response, status='truncated' if metrics.get('done_reason')=='length' else 'ok')
        except Exception as exc:
            row.update(status='error', error=repr(exc))
        with (folder/'results.jsonl').open('a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False)+'\n')
    export(folder)
    return folder

def export(folder):
    folder = Path(folder)
    source = folder/'results.jsonl'
    rows = [json.loads(line) for line in source.read_text(encoding='utf-8').splitlines()] if source.exists() else []
    fields = ['run_id','order','case_id','program','address','model','trial','condition','status','elapsed_seconds','prompt_tokens','output_tokens','done_reason','load_duration','prompt_eval_duration','eval_duration','total_duration','code_sha256','question','ground_truth','response','error','final_correct','reasoning_correct','contradiction','annotation_error_detected','self_correction','notes']
    with (folder/'results.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); writer.writeheader()
        for row in rows:
            writer.writerow(dict(row,question=row['prompt'].split('\n\nDECOMPILED CODE:',1)[0]))
    return folder/'results.csv'

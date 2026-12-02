import csv
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
import subprocess
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'reallm_toolkit'))
import SessionTracker as st

class DockerTests(unittest.TestCase):
    def test_assigned_unassisted_and_unsessioned(self):
        with patch.object(st,'active',return_value=None), patch.dict(os.environ,{'REALLM_ASSIGNED_CONDITION':'unassisted','REALLM_RUN_ID':'test'}):
            with self.assertRaisesRegex(RuntimeError,'unassisted'): st.context('warmup')
        with patch.object(st,'active',return_value=None), patch.dict(os.environ,{'REALLM_ASSIGNED_CONDITION':'assisted','REALLM_RUN_ID':'test'}):
            with self.assertRaisesRegex(RuntimeError,'Start the assigned'): st.context('warmup')

    def test_warmup_only(self):
        import shutil
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            shutil.copy2(ROOT/'prepare.py',root/'prepare.py')
            repo=root/'paper'
            source=repo/'infrastructure/reallm-dojo/challenge0/warmup'
            source.parent.mkdir(parents=True)
            source.write_bytes(b'warmup test')
            (source.parent/'DESCRIPTION.md').write_text('practice')
            subprocess.run([sys.executable,str(root/'prepare.py'),'--repo',str(repo),'--run-id','warmup1','--participant','TEST01','--challenge','warmup','--condition','assisted'],check=True,capture_output=True)
            invalid=[sys.executable,str(root/'prepare.py'),'--repo',str(repo),'--run-id','bad','--participant','TEST01','--challenge','warmup','--condition','pilot']
            self.assertNotEqual(subprocess.run(invalid,capture_output=True).returncode,0)
            self.assertFalse((root/'experiment_data/bad').exists())
            run=root/'experiment_data/warmup1'
            self.assertEqual({p.name for p in (run/'challenge').iterdir()},{'warmup','DESCRIPTION.md'})
            manifest=json.loads((run/'manifest.json').read_text())
            self.assertEqual(set(manifest['project_binaries']),{'warmup'})
            self.assertEqual(manifest['COMPANION_BINARY_SHA256'],'')

    def test_prepare_and_collect(self):
        with tempfile.TemporaryDirectory() as temp:
            import shutil
            root=Path(temp)
            shutil.copy2(ROOT/'prepare.py',root/'prepare.py')
            repo=root/'paper'
            source=repo/'challenges/rpc/rpc.out'
            source.parent.mkdir(parents=True)
            source.write_bytes(b'fake binary for setup test')
            companion=repo/'challenges/secrets/secrets.out'
            companion.parent.mkdir(parents=True)
            companion.write_bytes(b'fake secrets binary for setup test')
            desc=repo/'infrastructure/reallm-dojo/challenge2/DESCRIPTION.md'
            desc.parent.mkdir(parents=True)
            desc.write_text('Fake prompt')
            command=[sys.executable,str(root/'prepare.py'),'--repo',str(repo),'--run-id','P001-RPC','--participant','P001','--challenge','rpc','--condition','unassisted']
            subprocess.run(command,check=True,capture_output=True)
            run=root/'experiment_data/p001-rpc'
            self.assertEqual({p.name for p in (run/'challenge').iterdir()},{'rpc.out','secrets.out','DESCRIPTION.md'})
            manifest=json.loads((run/'manifest.json').read_text())
            self.assertNotIn('VNC_PASSWORD',manifest)
            self.assertEqual(set(manifest['project_binaries']), {'rpc.out','secrets.out'})
            self.assertEqual(manifest['COMPANION_BINARY_SHA256'],manifest['project_binaries']['secrets.out'])
            self.assertEqual(manifest['REALLM_OLLAMA_URL'],'http://127.0.0.1:1/api/chat')
            self.assertNotEqual(subprocess.run(command,capture_output=True).returncode,0)
            sid=str(uuid4())
            (run/'logs/writeups').mkdir()
            (run/'logs/writeups'/f'{sid}.txt').write_text('Test writeup')
            common=dict(session_id=sid,participant_id='P001',program='rpc.out',condition='unassisted',started_at='2026-12-01T00:00:00+00:00',docker_run_id='p001-rpc')
            rows=[dict(common,event='session_start'),dict(common,event='session_end',status='complete',ended_at='2026-12-01T00:01:00+00:00',session_seconds=60),dict(common,event='writeup_submitted',file=f'{sid}.txt')]
            (run/'logs/interactions.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            out=root/'combined'
            subprocess.run([sys.executable,str(ROOT/'coordinator/collect.py'),str(root/'experiment_data'),str(out)],check=True,capture_output=True)
            self.assertTrue((out/'writeups'/f'{sid}.txt').is_file())
            with (out/'session_results.csv').open(encoding='utf-8-sig') as f:
                result=list(csv.DictReader(f))
            self.assertEqual(result[0]['docker_run_id'],'p001-rpc')
            self.assertEqual(result[0]['writeup_file'],sid+'.txt')

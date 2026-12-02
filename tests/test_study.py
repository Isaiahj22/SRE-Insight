import sys, unittest, tempfile, json, csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'reallm_toolkit'))
import StudyData as s
import SessionTracker as st
import ExperimentLogger as log
import BatchEvaluation as b
from unittest.mock import patch
from uuid import uuid4

class StudyTests(unittest.TestCase):
    def test_session_lifecycle_and_legacy(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with patch.object(st,'STATE',root/'active_session.json'),patch.object(log,'LOG_PATH',root/'interactions.jsonl'),patch.object(s,'LOG_PATH',root/'interactions.jsonl'):
                a=st.start('rpc.out','P001','novice','unassisted',prior_exposure='no')
                with self.assertRaises(RuntimeError): st.context('rpc.out')
                with self.assertRaises(RuntimeError): st.start('rpc.out','P002','novice','assisted')
                with self.assertRaises(RuntimeError): st.finish('secrets.out')
                log.record('tracking_start',**a)
                log.record('ghidra_click',**a)
                log.record('function_transition',**a,function_entry='001000',function_name='A')
                log.record('function_dwell',**a,function_entry='001000',function_name='A',dwell_seconds=2.5,qualifies_visit=True)
                log.record('function_dwell',**a,function_entry='001000',function_name='A',dwell_seconds=.5,qualifies_visit=False)
                log.record('program_change',**a,change_type='SYMBOL_RENAMED',symbol_type='FUNCTION')
                log.record('tracking_end',**a,reason='session_end')
                st.finish('rpc.out')
                self.assertIsNone(st.active())
                writeup=root/'test.txt';writeup.write_text('A participant response.')
                s.attach_writeup(a['session_id'],writeup)
                with self.assertRaises(FileExistsError): s.attach_writeup(a['session_id'],writeup)
                with self.assertRaisesRegex(ValueError,'Invalid condition'):
                    st.start('secrets.out','P002','novice','pilot')
                with self.assertRaisesRegex(ValueError,'Invalid experience'):
                    st.start('secrets.out','P002','pilot','assisted')
                legacy=st.start('secrets.out','P002','novice','assisted');st.finish('secrets.out')
                path=s.export_all()
                with path.open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
                self.assertEqual(rows[0]['tracking_quality'],'ok')
                self.assertEqual(rows[0]['clicks'],'1')
                self.assertEqual(rows[0]['visits'],'1')
                self.assertEqual(rows[0]['function_dwell_seconds'],'3.0')
                self.assertEqual(rows[0]['function_rename_events'],'1')
                self.assertEqual(rows[1]['clicks'],'')
                self.assertEqual(rows[1]['tracking_quality'],'not_recorded')
    def test_off_assignment_export(self):
        sid=str(uuid4())
        def row(event,**kw): return dict(event=event,session_id=sid,**kw)
        rows=[row('session_start',toolkit_version='0.5.3-docker5'),row('tracking_start'),
              row('off_assignment_program',other_program='secrets.out')]
        self.assertEqual(s.summarize(rows)[0][0]['off_assignment_visits'],1)
        rows[0]['toolkit_version']='0.5.3-docker4'
        self.assertEqual(s.summarize(rows)[0][0]['off_assignment_visits'],'')
    def test_snapshot_only_marks_partial(self):
        sid=str(uuid4())
        def row(event,**kwargs): return dict(event=event,session_id=sid,**kwargs)
        before=dict(entry='100',name='main',comment='',variables=[])
        after=dict(before,comment='new',variables=[dict(storage='stack',name='x',first_use=0)])
        rows=[row('session_start'),row('tracking_start'),row('artifact_snapshot',phase='before',artifacts=[before]),
              row('tracking_end',reason='session_end'),row('artifact_snapshot',phase='after',artifacts=[after]),
              row('session_end',status='complete',ended_at='now',session_seconds=1)]
        result=s.summarize(rows)[0][0]
        self.assertEqual(result['artifact_tracking_quality'],'snapshot_only')
        self.assertEqual(result['tracking_quality'],'partial')
        self.assertEqual(result['net_variable_additions'],1)
        self.assertEqual(result['net_function_comment_changes'],1)

    def test_artifact_diff(self):
        from ArtifactSnapshot import diff_artifacts
        var=dict(storage='stack',name='x',first_use=0)
        before=[dict(entry='100',name='main',comment='',variables=[var])]
        after=[dict(entry='100',name='renamed',comment='hi',variables=[dict(var,name='y'),dict(storage='stack2',name='z',first_use=0)])]
        changes=list(diff_artifacts(before,after))
        self.assertEqual({v['artifact_kind'] for v in changes},{'function_comment','function_rename','variable_rename','variable_addition'})
        self.assertEqual(list(diff_artifacts(after,after)),[])

    def test_category_mismatch_independent_quality(self):
        sid=str(uuid4())
        def row(event,**kw):return dict(event=event,session_id=sid,**kw)
        before=dict(entry='100',name='main',comment='',variables=[])
        after=dict(before,variables=[dict(storage='stack',name='x',first_use=0)])
        rows=[row('session_start'),row('tracking_start'),row('artifact_snapshot',phase='before',artifacts=[before]),
              row('program_change',change_type='SYMBOL_ADDED'),row('artifact_observed_change',artifact_kind='variable_addition'),
              row('tracking_diagnostics',db_raw_records=1,modification_delta=1,domain_events_enabled=True,snapshot_scans=1),
              row('tracking_end',reason='session_end'),row('artifact_snapshot',phase='after',artifacts=[after]),
              row('session_end',status='complete',ended_at='now',session_seconds=1)]
        v=s.summarize(rows)[0][0]
        self.assertEqual(v['artifact_tracking_quality'],'category_mismatch')
        self.assertEqual(v['navigation_tracking_quality'],'ok')
        self.assertEqual(v['net_artifact_quality'],'ok')
        self.assertEqual(v['observed_artifact_quality'],'ok')
        self.assertEqual(v['observed_variable_addition_changes'],1)

    def test_partial(self):
        sid=str(uuid4());rows=[dict(event='session_start',session_id=sid),dict(event='tracking_start',session_id=sid),dict(event='tracking_error',session_id=sid)]
        self.assertEqual(s.summarize(rows)[0][0]['tracking_quality'],'partial')
    def test_batch_preserved(self):
        case=dict(id='test',program='warmup',address='123',question='What?',ground_truth='ANSWER',correct_annotation='true',incorrect_annotation='false')
        with tempfile.TemporaryDirectory() as temp:
            folder=b.evaluate([case],['mock'],3,42,lambda _: 'void f() {}',report=lambda _:None,
                  query_fn=lambda p,**kw: ('test',dict(prompt_tokens=1,output_tokens=1,done_reason='stop')),root=temp)
            rows=[json.loads(x) for x in (folder/'results.jsonl').read_text().splitlines()]
            self.assertEqual(len(rows),9)
            self.assertTrue(all('ANSWER' not in r['prompt'] for r in rows))

if __name__=='__main__':unittest.main()

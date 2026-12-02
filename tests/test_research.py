import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'coordinator'))
import research as r

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.data=self.root/'data'
        self.results=self.root/'results'
        self.sid,self.uid,self.pid=[str(uuid4()) for _ in range(3)]
        self.iid=str(uuid4())
        def make_run(name,sid,program,condition,requests=()):
            log=self.data/name/'logs'
            (log/'writeups').mkdir(parents=True)
            common=dict(session_id=sid,participant_id='P001' if condition!='pilot' else 'TEST01',
                        program=program,condition=condition,experience='novice',toolkit_version='0.5.3-docker5')
            events=[dict(common,event='session_start'),dict(common,event='tracking_start')]
            events.extend(dict(common,**row) for row in requests)
            events.extend([dict(common,event='tracking_end',reason='session_end'),
                           dict(common,event='session_end',status='complete',session_seconds=60),
                           dict(common,event='writeup_submitted',file=sid+'.txt')])
            (log/'interactions.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in events),encoding='utf-8')
            (log/'writeups'/(sid+'.txt')).write_text('The writeup contains a wrong label.',encoding='utf-8')
        def e(event,**kw):
            return dict(event=event,interaction_id=self.iid,task='rename_variables',**kw)
        make_run('a',self.sid,'rpc.out','assisted',[
            e('request',prompt='=PRIVATE()'),e('response',response='wrong label',elapsed_seconds=3,prompt_tokens=10,output_tokens=6),
            e('approval',proposed=[['a','bad'],['b','good'],['c','not_seen']],approved=[['b','good']]),
            e('applied',old_name='b',new_name='good')])
        make_run('u',self.uid,'secrets.out','unassisted')
        make_run('p',self.pid,'warmup','pilot')
        r.prepare(self.data,self.results,'study')
        self.folder=self.results/'study'
    def edit(self,name,fn):
        path=self.folder/name
        rows=r.read_csv(path)
        fields=list(rows[0])
        for row in rows: fn(row)
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields)
            w.writeheader();w.writerows(rows)
    def test_ungraded_report(self):
        r.report(self.results,'study','first')
        out=self.folder/'first'
        stats=r.read_csv(out/'feature_results.csv')[0]
        self.assertEqual(stats['requests'],'1')
        self.assertEqual(stats['response_grades'],'0')
        self.assertEqual(stats['suggestions_offered'],'2')
        self.assertEqual(stats['accepted'],'1')
        self.assertEqual(r.read_csv(out/'paired_results.csv'),[])
        self.assertIn('Pilot diagnostics',(out/'summary.html').read_text())
        with self.assertRaises(FileExistsError):r.report(self.results,'study','first')
    def test_reviewed_pair_and_overlap(self):
        def grade(row):
            for k in r.FIELDS[2:10]: row[k]='0'
            row['checkpoint_1']='1'
            if row['session_id']==self.sid: row['full_solution']='1'
        self.edit('adjudicated_rubric.csv',grade)
        def review(row):
            row.update(correctness='incorrect',matching_writeup_error='yes',
                       error_in_response='wrong label',writeup_error_evidence='wrong label')
        self.edit('review_responses.csv',review)
        self.edit('review_suggestions.csv',lambda row:row.update(correctness='incorrect' if row['decision']=='rejected' else 'correct'))
        r.report(self.results,'study','graded')
        out=self.folder/'graded'
        stats=r.read_csv(out/'feature_results.csv')[0]
        self.assertEqual(stats['matching_error_yes'],'1')
        self.assertEqual(stats['incorrect_rejected'],'1')
        self.assertEqual(stats['correct_accepted'],'1')
        self.assertEqual(stats['suggestions_graded'],'2')
        pair=r.read_csv(out/'paired_results.csv')[0]
        self.assertEqual(float(pair['understanding_score_difference']),7)
        self.assertEqual(json.loads((out/'report_manifest.json').read_text())['complete_graded_pairs'],1)
    def test_worksheet_security_and_evidence(self):
        row=r.read_csv(self.folder/'review_responses.csv')[0]
        self.assertTrue(row['prompt'].startswith("'="))
        self.assertEqual([x['decision'] for x in r.read_csv(self.folder/'review_suggestions.csv')],
                         ['rejected','accepted','not_offered'])
        self.edit('review_responses.csv',lambda row:row.update(correctness='incorrect',matching_writeup_error='yes'))
        with self.assertRaisesRegex(ValueError,'requires'):r.report(self.results,'study','bad')
    def test_omitted_review_does_not_remove_request(self):
        path=self.folder/'review_responses.csv'
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            csv.DictWriter(f,fieldnames=r.RESPONSE_FIELDS).writeheader()
        r.report(self.results,'study','omitted')
        row=r.read_csv(self.folder/'omitted'/'feature_results.csv')[0]
        self.assertEqual(row['responses'],'1')
        self.assertEqual(row['response_grades'],'0')

    def test_formatted_excel_review_roundtrip(self):
        from openpyxl import load_workbook
        from openpyxl.utils import get_column_letter
        path=self.folder/'review_workbook.xlsx'
        wb=load_workbook(path)
        res=wb['review_responses']
        from ExcelReview import header
        cols={k:next(c.column for c in res[1] if c.value==header(k)) for k in r.RESPONSE_FIELDS}
        self.assertGreaterEqual(res.column_dimensions[get_column_letter(cols['response'])].width,75)
        self.assertTrue(res.cell(2,cols['prompt']).alignment.wrap_text)
        self.assertEqual(res.cell(2,cols['prompt']).data_type,'s')
        self.assertEqual(res.freeze_panes,'C2')
        self.assertFalse(res.tables)
        self.assertIsNone(res.auto_filter.ref)
        self.assertIn('Participant ID',[c.value for c in res[1]])
        self.assertTrue(res.data_validations.dataValidation)
        self.assertEqual(res.cell(2,cols['correctness']).fill.fgColor.rgb[-6:],'FFF2CE')
        for key,val in [('correctness','incorrect'),('matching_writeup_error','yes'),
                        ('error_in_response','wrong label'),('writeup_error_evidence','wrong label')]:
            res.cell(2,cols[key],val)
        # Alter visible evidence to ensure the report reloads original logs.
        res.cell(2,cols['response'],'TAMPERED DISPLAY')
        sug=wb['review_suggestions'];sc={k:next(c.column for c in sug[1] if c.value==header(k)) for k in r.SUGGESTION_FIELDS}
        for row in range(2,sug.max_row+1):
            sug.cell(row,sc['correctness'],'correct' if sug.cell(row,sc['decision']).value=='accepted' else 'incorrect')
        rubric=wb['adjudicated_rubric'];rc={k:next(c.column for c in rubric[1] if c.value==header(k)) for k in r.FIELDS}
        for row in range(2,rubric.max_row+1):
            for key in r.FIELDS[2:10]:rubric.cell(row,rc[key],0)
            rubric.cell(row,rc['full_solution'],1)
        wb.save(path);wb.close()
        r.report(self.results,'study','excel',xlsx=True)
        out=self.folder/'excel'
        self.assertTrue((out/'results_workbook.xlsx').is_file())
        self.assertEqual(r.read_csv(out/'feature_results.csv')[0]['matching_error_yes'],'1')
        self.assertEqual(r.read_csv(out/'reviewed_responses.csv')[0]['response'],'wrong label')
        self.assertEqual(r.read_csv(self.folder/'review_responses.csv')[0]['correctness'],'')
        self.assertEqual(json.loads((out/'report_manifest.json').read_text())['review_source'],'xlsx')
        self.assertEqual(len(r.read_csv(out/'paired_results.csv')),1)
        with self.assertRaises(FileExistsError):r.build_workbook(self.folder,path)

    def test_excel_formula_rejected(self):
        from openpyxl import load_workbook
        path=self.folder/'review_workbook.xlsx'
        wb=load_workbook(path)
        res=wb['review_responses'];col=next(c.column for c in res[1] if c.value=='Correctness')
        res.cell(2,col,'=1+1')
        wb.save(path);wb.close()
        with self.assertRaisesRegex(ValueError,'Formula in review input'):
            r.report(self.results,'study','badformula',xlsx=True)

    def test_grouped_session_tables_preserve_all_fields(self):
        from ExcelReview import session_groups, header, SESSION_GROUPS
        from openpyxl import load_workbook
        with (self.folder/'session_results.csv').open(encoding='utf-8-sig',newline='') as f:
            fields=next(csv.reader(f))
        groups=list(session_groups(fields))
        self.assertEqual(set(fields),{f for _,cols in groups for f in cols})
        wb=load_workbook(self.folder/'review_workbook.xlsx')
        try:
            for name,cols in groups:
                ws=wb[name]
                self.assertEqual([c.value for c in ws[1]],[header(f) for f in cols])
                self.assertEqual(ws.max_column,len(cols))
                self.assertEqual(ws.max_row,4)
                self.assertIsNone(ws.auto_filter.ref)
                self.assertFalse(ws.tables)
                self.assertEqual(ws.freeze_panes,'D2')
                self.assertIn('Session ID',[c.value for c in ws[1]])
            self.assertNotIn('session_results',wb.sheetnames)
        finally:wb.close()

    def test_refresh_legacy_workbook_preserves_existing_grades(self):
        from ExcelReview import header, REVIEW_FIELDS, KEYS, refresh_workbook, workbook_reviews
        from openpyxl import load_workbook
        path=self.folder/'review_workbook.xlsx'
        wb=load_workbook(path)
        for name,edit in REVIEW_FIELDS.items():
            ws=wb[name]
            labels={header(k):k for k in KEYS[name]+edit}
            for c in ws[1]:
                if c.value in labels:c.value=labels[c.value]
        ws=wb['review_responses']
        cols={c.value:c.column for c in ws[1]}
        ws.cell(2,cols['correctness'],'partly_correct')
        ws.cell(2,cols['reviewer_notes'],'Keep this prior grade and note.')
        wb.save(path);wb.close()
        old=path.read_bytes();before=workbook_reviews(path)
        updated,backup=refresh_workbook(self.folder,path)
        self.assertEqual(updated,path)
        self.assertEqual(backup.read_bytes(),old)
        self.assertEqual(before,workbook_reviews(path))
        wb=load_workbook(path)
        self.assertIn('Reviewer Notes',[c.value for c in wb['review_responses'][1]])
        wb.close()
        r.report(self.results,'study','refreshed',xlsx=True)
        self.assertEqual(r.read_csv(self.folder/'refreshed'/'feature_results.csv')[0]['partly_correct'],'1')

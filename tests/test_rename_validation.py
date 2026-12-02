import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'reallm_toolkit'))
from RenameValidation import variable_schema,parse_variable_renames
from OllamaClient import query
import StudyData

class RenameValidationTests(unittest.TestCase):
    def test_valid_schema_and_alias(self):
        self.assertEqual(variable_schema(['a'])['required'],['renames'])
        self.assertEqual(parse_variable_renames('{"renames":{"a":"counter"}}',['a','b']),([('a','counter')],False))
        self.assertEqual(parse_variable_renames('{"key_renames":{"a":"counter"}}',['a','b']),([('a','counter')],True))
    def test_empty_and_unchanged(self):
        self.assertEqual(parse_variable_renames('{"renames":{}}',['a']),([],False))
        self.assertEqual(parse_variable_renames('{"renames":{"a":"a"}}',['a']),([],False))
    def test_invalid_cases(self):
        for data in ('{}','[]','{"renames":null}','{"renames":{"x":"counter"}}',
                     '{"renames":{"a":12}}','{"renames":{"a":"bad name"}}','{"renames":{"a":"b"}}',
                     '{"renames":{"a":"x","b":"x"}}','{"renames":{"a":"x","a":"y"}}',
                     '{"renames":{},"key_renames":{}}','not json'):
            with self.subTest(data=data),self.assertRaises(ValueError):
                parse_variable_renames(data,['a','b'])
    def test_ambiguous_existing_name(self):
        with self.assertRaises(ValueError):
            parse_variable_renames('{"renames":{"a":"b"}}',['a'],['a','b'])
    def test_ollama_schema_payload(self):
        schema=variable_schema(['a'])
        stream=io.BytesIO(json.dumps({'message':{'content':'{"renames":{"a":"counter"}}'},'done_reason':'stop'}).encode())
        with patch('OllamaClient.urllib.request.urlopen',return_value=stream) as url:
            _,metrics=query('test',schema)
            self.assertEqual(json.loads(url.call_args.args[0].data)['format'],schema)
            self.assertEqual(metrics['response_schema'],schema)
            self.assertTrue(metrics['structured'])
    def test_export_distinguishes_events(self):
        base={'session_id':'test','toolkit_version':'0.5.4-docker7','condition':'assisted'}
        rows=[dict(base,event='session_start')]
        for iid,event in [('bad','format_error'),('empty','no_suggestions'),('accepted','response_format_normalized'),('rejected','declined')]:
            rows.extend([dict(base,event='request',interaction_id=iid),dict(base,event='response',interaction_id=iid),dict(base,event=event,interaction_id=iid)])
        sessions,_,_,interactions=StudyData.summarize(rows)
        self.assertEqual((sessions[0]['format_errors'],sessions[0]['no_suggestions'],sessions[0]['normalized_responses'],sessions[0]['declined']),(1,1,1,1))
        self.assertEqual([r['outcome'] for r in interactions],['format_error','no_suggestions','response_format_normalized','declined'])

class RenameIntegrationTests(unittest.TestCase):
    def test_actual_toolkit_workflow(self):
        import importlib.util
        from unittest.mock import Mock
        import types
        # Mock Ghidra classes only; run the actual Toolkit.run control flow.
        ghidra=types.ModuleType('GhidraUtils')
        for name in ('selected_function','decompile','transaction','valid_name','SourceType','HighFunctionDBUtil'):
            setattr(ghidra,name,Mock())
        fn=Mock()
        fn.getName.return_value='main'
        fn.getEntryPoint.return_value='101000'
        ghidra.selected_function.return_value=fn
        program=Mock()
        program.getName.return_value='rpc.out'
        symbol=Mock()
        symbol.getName.return_value='local_28'
        result=Mock()
        iterator=result.getHighFunction.return_value.getLocalSymbolMap.return_value.getSymbols.return_value
        ghidra.decompile.return_value=(Mock(),result,'void main(){}')
        ghidra.transaction.side_effect=lambda _p,_desc,action:action()
        spec=importlib.util.spec_from_file_location('toolkit_test',ROOT/'reallm_toolkit'/'Toolkit.py')
        with patch.dict(sys.modules,{'GhidraUtils':ghidra}):
            toolkit=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(toolkit)
        cases=[
            ('{"key_renames":{"local_28":"loop_index"}}',True,['request','response','response_format_normalized','approval','applied'],1),
            ('{"renames":{"local_28":"loop_index"}}',False,['request','response','approval','declined'],1),
            ('{"renames":{}}',False,['request','response','no_suggestions'],0),
            ('{"surprise":{}}',False,['request','response','format_error'],0),
        ]
        for response,answer,expected,prompts in cases:
            with self.subTest(response=response):
                iterator.hasNext.side_effect=[True,False]
                iterator.next.return_value=symbol
                yes=Mock(return_value=answer)
                ghidra.HighFunctionDBUtil.reset_mock()
                with patch.object(toolkit,'session_context',return_value={}),patch.object(toolkit,'get_mode',return_value='include'),patch.object(toolkit,'query',return_value=(response,{'done_reason':'stop'})),patch.object(toolkit,'record') as log:
                    toolkit.run('rename_variables',program,None,None,Mock(),yes,Mock())
                    self.assertEqual([c.args[0] for c in log.call_args_list],expected)
                    self.assertEqual(yes.call_count,prompts)
                    self.assertEqual(ghidra.HighFunctionDBUtil.updateDBVariable.call_count,int('applied' in expected))

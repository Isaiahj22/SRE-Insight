import contextlib
import io
import json
import runpy
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"reallm_toolkit"))
import WriteupTemplate as wt
import SessionTracker as st
import StudyData as sd
import ExperimentLogger as log

class WriteupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.session=dict(session_id=str(uuid4()),participant_id="P001",program="rpc.out",
                          condition="assisted")

    def test_draft_header_and_preservation(self):
        p=wt.create_draft(self.session,self.root)
        text=p.read_text()
        self.assertIn(self.session["session_id"],text)
        self.assertIn("Participant ID: P001",text)
        self.assertIn("Challenge: rpc.out",text)
        self.assertNotIn("assisted",text)
        with self.assertRaisesRegex(ValueError,"empty"): wt.extract_answer(text,self.session)
        p.write_text(text+"My reasoning")
        self.assertEqual(wt.create_draft(self.session,self.root),p)
        self.assertEqual(wt.extract_answer(p.read_text(),self.session),"My reasoning\n")

    def test_bad_header_or_mismatched_session(self):
        text=wt.header(self.session)+"\nAnswer"
        other=dict(self.session,session_id=str(uuid4()))
        with self.assertRaisesRegex(ValueError,"does not match"): wt.extract_answer(text,other)
        with self.assertRaisesRegex(ValueError,"does not match"): wt.extract_answer("Answer",self.session,require_template=True)
        self.assertEqual(wt.extract_answer("Plain legacy answer",self.session),"Plain legacy answer\n")

    def test_submission_and_blinded_answer(self):
        raw=self.root/"interactions.jsonl"
        raw.write_text(json.dumps(dict(self.session,event="session_end",status="complete"))+"\n")
        draft=wt.create_draft(self.session,self.root)
        with patch.object(sd,"LOG_PATH",raw),patch.object(log,"LOG_PATH",raw):
            with self.assertRaisesRegex(ValueError,"empty"): sd.attach_writeup(self.session["session_id"],draft)
            self.assertFalse((self.root/"writeups").exists())
            draft.write_text(draft.read_text()+"My answer\n")
            out=sd.attach_writeup(self.session["session_id"],draft)
            self.assertEqual(out.read_text(),"My answer\n")
            self.assertIn("Participant ID: P001",draft.read_text())
            with self.assertRaises(FileExistsError): sd.attach_writeup(self.session["session_id"],draft)

    def test_end_session_console_and_editor(self):
        program=Mock()
        program.getName.return_value=self.session["program"]
        tracker=types.ModuleType("BehaviorMonitor")
        tracker.stop_tracking=Mock(return_value=True)
        snapshot=types.ModuleType("ArtifactSnapshot")
        snapshot.capture=Mock()
        output=io.StringIO()
        draft=self.root/"test.txt"
        with patch.dict(sys.modules,{"BehaviorMonitor":tracker,"ArtifactSnapshot":snapshot}), \
             patch.object(st,"active",return_value=self.session), \
             patch.object(st,"finish",return_value=12.5) as finish, \
             patch.object(wt,"create_draft",return_value=draft) as create, \
             patch.object(wt,"open_editor",return_value=True) as editor, \
             contextlib.redirect_stdout(output):
            runpy.run_path(str(ROOT/"reallm_toolkit/EndSession.py"),
                           init_globals=dict(currentProgram=program,askYesNo=lambda *args:True,popup=lambda *args:None))
            finish.assert_called_once_with("rpc.out",status="complete")
            create.assert_called_once_with(self.session)
            editor.assert_called_once_with(draft)
        self.assertIn("Session ID: "+self.session["session_id"],output.getvalue())
        self.assertIn(str(draft),output.getvalue())

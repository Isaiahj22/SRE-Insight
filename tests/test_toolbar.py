import sys
from pathlib import Path
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"docker"))
from reallm_toolbar import CONTROLS, available, invoke_script

class ToolbarTests(unittest.TestCase):
    def test_all_participant_scripts_and_no_helpers(self):
        scripts = {p.name for p in (ROOT/"reallm_toolkit").glob("*.py")
                   if "#@category REaLLM Local" in p.read_text(encoding="utf-8")}
        scripts.remove("RunAnnotationExperiment.py")
        self.assertEqual({x.script for x in CONTROLS}, scripts)
        self.assertEqual(len(CONTROLS), len(scripts))
        self.assertEqual(len({x.icon for x in CONTROLS}), len(scripts))
        self.assertEqual(len({x.label for x in CONTROLS}), len(scripts))
    def test_conditions(self):
        for control in CONTROLS:
            self.assertTrue(available(control,"assisted"))
            self.assertFalse(available(control,"pilot"))
            self.assertEqual(available(control,"unassisted"), not control.ai)
    def test_dispatch_preserves_service_and_blocks_ai(self):
        service, listener = Mock(), Mock()
        for control in CONTROLS:
            service.reset_mock()
            self.assertTrue(invoke_script(service,control,"assisted",listener))
            service.runScript.assert_called_once_with(control.script,listener)
            service.reset_mock()
            result=invoke_script(service,control,"unassisted",listener)
            if control.ai:
                self.assertFalse(result)
                service.runScript.assert_not_called()
            else:
                self.assertTrue(result)
                service.runScript.assert_called_once_with(control.script,listener)

import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("launch_experiment", ROOT/"docker/launch_experiment.py")
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)

class StartupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.binary = self.root/"rpc.out"
        self.binary.write_bytes(b"mock challenge binary")
        self.sha = hashlib.sha256(self.binary.read_bytes()).hexdigest()
        self.projects = self.root/"project"
        self.projects.mkdir()
        self.install = self.root/"ghidra"

    def test_fresh_project_with_analysis(self):
        def fake_run(command, check):
            self.assertEqual(command[:5], [str(self.install/"support/analyzeHeadless"),
                              str(self.projects), "Experiment","-import",str(self.binary)])
            self.assertTrue(check)
            self.assertNotIn("-overwrite", command)
            self.assertNotIn("-noanalysis", command)
            (self.projects/"Experiment.gpr").touch()
            (self.projects/"Experiment.rep").mkdir()
        with patch.object(launch.subprocess,"run",side_effect=fake_run) as run:
            result = launch.prepare_project(self.projects,self.binary,self.sha,self.install)
            self.assertEqual(result,self.projects/"Experiment.gpr")
            run.assert_called_once()

    def test_dual_import(self):
        other = self.root/"secrets.out"
        other.write_bytes(b"second binary")
        sha = hashlib.sha256(other.read_bytes()).hexdigest()
        def fake_run(command, check):
            self.assertEqual(command[:6], [str(self.install/"support/analyzeHeadless"),
                             str(self.projects), "Experiment", "-import", str(self.binary), str(other)])
            self.assertTrue(check)
            (self.projects/"Experiment.gpr").touch()
            (self.projects/"Experiment.rep").mkdir()
        with patch.object(launch.subprocess, "run", side_effect=fake_run) as run:
            launch.prepare_project(self.projects,self.binary,self.sha,self.install,(other,sha))
            run.assert_called_once()

    def test_companion_hash_mismatch(self):
        other = self.root/"secrets.out"
        other.write_bytes(b"second binary")
        with patch.object(launch.subprocess,"run") as run:
            with self.assertRaisesRegex(RuntimeError,"Companion binary hash mismatch"):
                launch.prepare_project(self.projects,self.binary,self.sha,self.install,(other,"wrong"))
            run.assert_not_called()

    def test_existing_project_unchanged(self):
        marker=self.projects/"Pilot.gpr"
        marker.write_text("preserve me")
        (self.projects/"Pilot.rep").mkdir()
        with patch.object(launch.subprocess,"run") as run:
            self.assertEqual(launch.prepare_project(self.projects,self.binary,self.sha,self.install),marker)
            run.assert_not_called()
        self.assertEqual(marker.read_text(),"preserve me")

    def test_hash_mismatch(self):
        with patch.object(launch.subprocess,"run") as run:
            with self.assertRaisesRegex(RuntimeError,"hash mismatch"):
                launch.prepare_project(self.projects,self.binary,"wrong",self.install)
            run.assert_not_called()

    def test_partial_or_ambiguous_project(self):
        orphan=self.projects/"Experiment.rep"
        orphan.mkdir()
        with patch.object(launch.subprocess,"run") as run:
            with self.assertRaisesRegex(RuntimeError,"without marker"):
                launch.prepare_project(self.projects,self.binary,self.sha,self.install)
            (self.projects/"Experiment.gpr").touch()
            (self.projects/"Other.gpr").touch()
            with self.assertRaisesRegex(RuntimeError,"Multiple existing projects"):
                launch.prepare_project(self.projects,self.binary,self.sha,self.install)
            run.assert_not_called()

if __name__ == "__main__":
    unittest.main()

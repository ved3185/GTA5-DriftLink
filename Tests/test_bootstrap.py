"""Regression tests for the Tkinter-independent Windows startup paths."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1] / "Windows"
sys.path.insert(0, str(ROOT))
import bootstrap


def info(version=(3, 12, 0), tk=True, bits=64, venv=True):
    return {"version":version, "tk":tk, "bits":bits, "venv":venv,
            "base":sys.executable,"detail":""}


class BootstrapTests(unittest.TestCase):
    def test_prefers_working_tk_over_newer_python(self):
        paths = ["without-tk", "working-tk", "wrong-architecture"]
        options = dict(zip(paths, (info((3,14,0),False),info((3,12,4)),info(bits=32))))
        with patch.object(bootstrap, "probe", side_effect=options.get):
            self.assertEqual(bootstrap.choose_python(paths)[0], "working-tk")

    def test_no_tk_still_allows_browser_environment(self):
        with patch.object(bootstrap,"probe",return_value=info(tk=False)):
            self.assertEqual(bootstrap.choose_python(["python"])[0],"python")

    def test_rejects_missing_venv_or_unsupported_python(self):
        with patch.object(bootstrap,"probe",side_effect=[info(venv=False),info((3,9,0)),None]):
            self.assertIsNone(bootstrap.choose_python(["a","b","c"]))

    def test_start_falls_back_when_tk_not_available(self):
        with patch.object(bootstrap,"probe",return_value=info(tk=False)), \
             patch.object(bootstrap,"browser_mode",return_value=0) as fallback, \
             patch.object(bootstrap.subprocess,"call") as native:
            self.assertEqual(bootstrap.start(),0)
            fallback.assert_called_once()
            native.assert_not_called()

    def test_start_native_when_tk_works(self):
        with patch.object(bootstrap,"probe",return_value=info()), \
             patch.object(bootstrap.subprocess,"call",return_value=0) as native, \
             patch.object(bootstrap,"browser_mode") as fallback:
            self.assertEqual(bootstrap.start(),0)
            native.assert_called_once_with([sys.executable,str(ROOT/"desktop.py")])
            fallback.assert_not_called()

    def test_explicit_browser_does_not_require_tk(self):
        with patch.object(bootstrap,"probe") as probe, \
             patch.object(bootstrap,"browser_mode",return_value=0) as fallback:
            self.assertEqual(bootstrap.start(force_browser=True),0)
            probe.assert_not_called()
            fallback.assert_called_once()

    def test_browser_menu_runs_same_receiver(self):
        with patch("builtins.input",side_effect=["3",""]), \
             patch("companion.main") as receiver, patch.object(sys,"argv",["bootstrap.py"]):
            self.assertEqual(bootstrap.browser_mode(),0)
            receiver.assert_called_once()
            self.assertEqual(sys.argv[1:],["--demo"])


if __name__=="__main__":
    unittest.main()

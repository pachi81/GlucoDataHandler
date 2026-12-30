from types import SimpleNamespace
import unittest
from unittest.mock import Mock
import gui

class Var:
    def __init__(self,value): self.value=value
    def get(self): return self.value
    def set(self,value): self.value=value

class GuiTests(unittest.TestCase):
    def test_provider_change_clears_credentials(self):
        w=gui.Window.__new__(gui.Window)
        w.mode=Var("libre")
        w.last_provider="dexcom"
        w.account=Var("old-account")
        w.password=Var("old-password")
        w.auto=Var(True)
        w.remember=Var(True)
        w.patient_id="old-id"
        w.profile=Var("old")
        w.profile_box=Mock()
        w.update_fields=Mock()
        w.mode_changed()
        self.assertEqual(w.account.get(),"")
        self.assertEqual(w.password.get(),"")
        self.assertEqual(w.last_provider,"libre")
        self.assertFalse(w.auto.get())
        self.assertEqual(w.patient_id,"")
    def test_window_close_hides_only_when_tray_ready(self):
        w=gui.Window.__new__(gui.Window)
        w.closing=False;w.tray_ready=True
        w.hide=Mock();w.quit=Mock()
        w.close()
        w.hide.assert_called_once()
        w.quit.assert_not_called()
        w.tray_ready=False
        w.close()
        w.quit.assert_called_once()

if __name__=="__main__":
    unittest.main()

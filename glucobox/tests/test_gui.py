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
    def test_window_close_never_quits(self):
        w=gui.Window.__new__(gui.Window)
        w.closing=False;w.tray_ready=True
        w.hide=Mock();w.quit=Mock()
        w.close()
        w.tray_ready=False
        w.close()
        self.assertEqual(w.hide.call_count,2)
        w.quit.assert_not_called()

    def test_hide_with_tray_withdraws_instead_of_iconifying(self):
        w=gui.Window.__new__(gui.Window)
        w.closing=False;w.tray_ready=True;w.hide_pending=True
        w.root=Mock()
        w.hide()
        w.root.withdraw.assert_called_once()
        w.root.iconify.assert_not_called()
        self.assertTrue(w.hidden)
        self.assertFalse(w.hide_pending)

    def test_hide_before_tray_ready_keeps_window_and_defers_hide(self):
        w=gui.Window.__new__(gui.Window)
        w.closing=False;w.tray_ready=False;w.tray_failed=False
        w.root=Mock()
        w.hide()
        self.assertTrue(w.hide_pending)
        w.root.withdraw.assert_not_called()
        w.root.iconify.assert_not_called()

    def test_failed_tray_does_not_destroy_window(self):
        w=gui.Window.__new__(gui.Window)
        w.closing=False;w.tray_ready=False;w.tray_failed=True
        w.root=Mock();w.detail=Mock()
        w.close()
        w.root.destroy.assert_not_called()
        w.root.iconify.assert_not_called()
        w.root.withdraw.assert_not_called()

if __name__=="__main__":
    unittest.main()

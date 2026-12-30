import threading
import types
from unittest.mock import patch
import unittest
from tray import Tray, ICON_PATH

class FakeIcon:
    def __init__(self,name,image,title,menu):
        self.menu=menu
        self.visible=False
        self.done=threading.Event()
    def run(self,setup):
        setup(self)
        self.done.wait(2)
    def stop(self):
        self.done.set()

class TrayTests(unittest.TestCase):
    def test_tray_callbacks_and_shutdown(self):
        fake=types.SimpleNamespace(Icon=FakeIcon,Menu=lambda *items:items,MenuItem=lambda name,cb,**kw:(name,cb))
        ready=threading.Event()
        events=[]
        def emit(k,d):
            events.append(k)
            if k=="tray_ready":
                ready.set()
        with patch.dict("sys.modules",{"pystray":fake}):
            tray=Tray(emit)
            tray.start()
            self.assertTrue(ready.wait(1))
            self.assertTrue(tray.icon.visible)
            tray.icon.menu[0][1]()
            tray.icon.menu[1][1]()
            tray.stop()
            tray.thread.join(1)
        self.assertIn("tray_open",events)
        self.assertIn("tray_quit",events)
        self.assertNotIn("tray_error",events)
    def test_existing_icon(self):
        self.assertTrue(ICON_PATH.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

if __name__=="__main__":
    unittest.main()

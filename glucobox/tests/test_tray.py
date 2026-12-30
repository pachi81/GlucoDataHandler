import struct
import threading
import unittest
from unittest.mock import Mock, patch
from tray import Tray, ICON_PATH, ico_bytes, WM_CLOSE

class TrayTests(unittest.TestCase):
    def test_existing_icon_wrapped_without_changes(self):
        png=ICON_PATH.read_bytes()
        ico=ico_bytes(png)
        self.assertEqual(struct.unpack_from("<HHH",ico), (0,1,1))
        self.assertEqual(struct.unpack_from("<BBBBHHII",ico,6),(48,48,0,0,1,32,len(png),22))
        self.assertEqual(ico[22:],png)

    def test_invalid_icon_rejected(self):
        with self.assertRaises(ValueError):
            ico_bytes(b"bad")

    def test_native_error_reported(self):
        emit=Mock()
        t=Tray(emit)
        with patch.object(t,"_windows_loop",side_effect=OSError):
            t._run()
        emit.assert_called_once_with("tray_error","")

    def test_stop_posts_close_to_native_window(self):
        t=Tray(Mock())
        t.hwnd=123
        t.post=Mock()
        t.stop()
        self.assertTrue(t.closing.is_set())
        t.post.assert_called_once_with(123,WM_CLOSE,0,0)

if __name__=="__main__":
    unittest.main()

import threading
import unittest
from unittest.mock import patch
import bridge
from runner import Worker
from settings import Config

class RunnerTests(unittest.TestCase):
    @patch("runner.bridge.push")
    def test_demo_start_stop(self,push):
        events=[]
        sent=threading.Event()
        def emit(k,d):
            events.append(k)
            if k=="ok":sent.set()
        worker=Worker(Config(demo=True),emit,interval=10)
        worker.start()
        self.assertTrue(sent.wait(2))
        worker.stop()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(push.call_args_list[0].args[1]["status"],"ok")
        self.assertEqual(push.call_args_list[-1].args[1]["status"],"stopped")
        self.assertTrue(push.call_args_list[0].args[1]["demo"])
    @patch("runner.bridge.Dexcom")
    @patch("runner.bridge.push")
    def test_local_retry_does_not_poll_source(self,push,dex):
        now=int(bridge.time.time()*1000)
        dex.return_value.readings.return_value=bridge.demo_readings(now)
        push.side_effect=[bridge.SourceError("network_or_response_error"),None,None]
        event=threading.Event()
        events=[]
        def emit(k,d):
            events.append(k)
            if k=="ok":event.set()
        worker=Worker(Config(False,"eu",8765,"a","b"),emit,interval=10,retry=0.01)
        worker.start()
        self.assertTrue(event.wait(2))
        worker.stop();worker.join(2)
        self.assertEqual(dex.return_value.readings.call_count,1)
        self.assertIn("phonebox_error",events)
    @patch("runner.bridge.Dexcom")
    @patch("runner.bridge.push")
    def test_source_error_clears_value(self,push,dex):
        dex.return_value.readings.side_effect=bridge.SourceError("http_401")
        event=threading.Event()
        def emit(k,d):
            if k=="source_error" and d=="Source indisponible":event.set()
        worker=Worker(Config(False,"eu",8765,"a","b"),emit,interval=10)
        worker.start()
        self.assertTrue(event.wait(2))
        worker.stop();worker.join(2)
        sent=push.call_args_list[0].args[1]
        self.assertEqual(sent["status"],"error")
        self.assertIsNone(sent["latest"])
        self.assertEqual(sent["history"],[])

if __name__=="__main__":
    unittest.main()

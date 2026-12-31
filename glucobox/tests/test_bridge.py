import unittest
from unittest.mock import patch
import bridge

NOW=1_800_000_000_000
ID="11111111-2222-4333-8444-555555555555"
def sample(ts, value, trend):
    return {"WT":f"/Date({ts})/","Value":value,"Trend":trend}

class ParseTests(unittest.TestCase):
    def test_sort_dedup_and_numeric_trend(self):
        data=[sample(NOW-300000,140,4),sample(NOW,150,"SingleUp"),sample(NOW,150,"SingleUp")]
        result=bridge.parse_readings(data,NOW)
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]["trend"],"Flat")
        self.assertEqual(bridge.payload(result,now_ms=NOW)["delta"],10)
    def test_invalid_and_future(self):
        data=[sample(NOW+120000,150,4),sample(NOW,True,4),sample(NOW,999,4),sample(NOW,100,"unknown"),{"Value":100}]
        result=bridge.parse_readings(data,NOW)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]["trend"],"None")
    def test_stale_and_gap(self):
        data=bridge.parse_readings([sample(NOW-900000,150,4)],NOW)
        self.assertEqual(bridge.payload(data,now_ms=NOW)["status"],"stale")
        data=bridge.parse_readings([sample(NOW-900000,150,4),sample(NOW,120,4)],NOW)
        self.assertIsNone(bridge.payload(data,now_ms=NOW)["delta"])
    def test_no_data(self):
        self.assertIsNone(bridge.payload([],now_ms=NOW)["latest"])
    def test_demo_distinct(self):
        self.assertTrue(bridge.payload(bridge.demo_readings(NOW),True,NOW)["demo"])

class ClientTests(unittest.TestCase):
    @patch("bridge.send_json")
    def test_auth_and_read(self, send):
        send.side_effect=[ID,ID,[sample(NOW,124,"Flat")]]
        with patch("bridge.time.time",return_value=NOW/1000):
            self.assertEqual(bridge.Dexcom("example","not-a-real-password","eu").readings()[0]["mgdl"],124)
        self.assertIn("shareous1.dexcom.com",send.call_args_list[0].args[0])
        self.assertIn("sessionId=",send.call_args_list[2].args[0])
    @patch("bridge.send_json")
    def test_expired_session(self,send):
        send.side_effect=[ID,ID,bridge.SourceError("session_expired"),ID,ID,[sample(NOW,120,4)]]
        with patch("bridge.time.time",return_value=NOW/1000):
            self.assertEqual(len(bridge.Dexcom("example","test","eu").readings()),1)
        self.assertEqual(send.call_count,6)
    @patch("bridge.send_json")
    def test_demo_push_loopback(self,send):
        bridge.push(8765,{},True)
        self.assertIn("/api/push/glucobox.demo?ttl=",send.call_args.args[0])

if __name__=="__main__":
    unittest.main()

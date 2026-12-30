import unittest
from unittest.mock import patch
from datetime import datetime,timezone
from bridge import SourceError
from libre import LibreLinkUp, parse_graph, response_data, utc_timestamp, VersionRequired

NOW=int(datetime(2026,1,1,12,10,tzinfo=timezone.utc).timestamp()*1000)
PID="synthetic-patient"
def measurement(time="1/1/2026 12:10:00 PM",value=125,trend=3):
    return {"FactoryTimestamp":time,"ValueInMgPerDl":value,"TrendArrow":trend}
def graph(pid=PID,latest=None):
    return {"connection":{"patientId":pid,"glucoseMeasurement":latest or measurement()},
            "graphData":[measurement("1/1/2026 12:00:00 PM",110,4),measurement("1/1/2026 12:05:00 PM",120,4),measurement(value=124)]}
def ok(data): return {"status":0,"data":data}
def login(): return ok({"user":{"id":"synthetic-user"},"authTicket":{"token":"fake-token","expires":NOW/1000+3600}})

class ParseTests(unittest.TestCase):
    def test_graph_sorted_trend_and_latest_precedence(self):
        points=parse_graph(graph(),PID,NOW)
        self.assertEqual(len(points),3)
        self.assertEqual(points[-1],{"timestamp":NOW,"mgdl":125,"trend":"Flat"})
        self.assertEqual(points[0]["trend"],"FortyFiveUp")
    def test_midnight_and_noon(self):
        self.assertEqual(utc_timestamp("1/1/2026 12:00:00 AM"),NOW-12*3600000-600000)
        self.assertEqual(utc_timestamp("1/1/2026 12:00:00 PM"),NOW-600000)
        self.assertIsNone(utc_timestamp("1/1/2026 13:00:00 PM"))
    def test_identity_mismatch(self):
        with self.assertRaisesRegex(SourceError,"libre_patient_mismatch"):
            parse_graph(graph("different"),PID,NOW)
    def test_invalid_latest_does_not_fall_back(self):
        with self.assertRaisesRegex(SourceError,"libre_invalid_latest"):
            parse_graph(graph(latest=measurement(value=999)),PID,NOW)
    def test_terms_not_accepted(self):
        with self.assertRaisesRegex(SourceError,"libre_action_required"):
            response_data({"status":4,"data":{"step":{"type":"tou"}}})

class ClientTests(unittest.TestCase):
    @patch("libre.time.time",return_value=NOW/1000)
    @patch("libre.request_json")
    def test_redirect_login_patients_graph(self,request,_time):
        request.side_effect=[ok({"redirect":True,"region":"de"}),login(),
                             ok([{"patientId":PID,"firstName":"Test"},{"patientId":"other","firstName":"Other"}]),
                             ok(graph())]
        points=LibreLinkUp("sample@example.invalid","test",PID).readings()
        self.assertEqual(points[-1]["mgdl"],125)
        self.assertEqual(request.call_args_list[1].args[0],"https://api-de.libreview.io/llu/auth/login")
        self.assertEqual(request.call_args_list[3].args[0],"https://api-de.libreview.io/llu/connections/"+PID+"/graph")
        self.assertEqual(request.call_args_list[2].args[1]["Authorization"],"Bearer fake-token")
    @patch("libre.time.time",return_value=NOW/1000)
    @patch("libre.request_json")
    def test_unknown_profile_no_graph(self,request,_time):
        request.side_effect=[login(),ok([{"patientId":"different"}])]
        with self.assertRaisesRegex(SourceError,"libre_patient_mismatch"):
            LibreLinkUp("sample","test",PID).readings()
        self.assertEqual(request.call_count,2)
    @patch("libre.time.time",return_value=NOW/1000)
    @patch("libre.request_json")
    def test_redirect_is_restricted(self,request,_time):
        request.side_effect=[ok({"redirect":True,"region":"bad.example.com"})]
        with self.assertRaisesRegex(SourceError,"libre_invalid_redirect"):
            LibreLinkUp("sample","test",PID).readings()
        self.assertEqual(request.call_count,1)
    @patch("libre.time.time",return_value=NOW/1000)
    @patch("libre.request_json")
    def test_profile_discovery_does_not_read_graph(self,request,_time):
        request.side_effect=[login(),ok([{"patientId":PID,"firstName":"Synthetic"}])]
        self.assertEqual(LibreLinkUp("sample","test").patients(),{PID:"Synthetic"})
        self.assertEqual(request.call_count,2)
    @patch("libre.time.time",return_value=NOW/1000)
    @patch("libre.request_json")
    def test_session_retry_uses_same_profile(self,request,_time):
        request.side_effect=[login(),ok([{"patientId":PID}]),SourceError("http_401"),
                             login(),ok([{"patientId":PID}]),ok(graph())]
        self.assertEqual(LibreLinkUp("sample","test",PID).readings()[-1]["mgdl"],125)
        self.assertEqual(request.call_count,6)
    @patch("libre.time.time",return_value=NOW/1000)
    @patch("libre.request_json")
    def test_minimum_version_retry(self,request,_time):
        request.side_effect=[VersionRequired("4.18.0"),login(),ok([{"patientId":PID}]),ok(graph())]
        self.assertEqual(LibreLinkUp("sample","test",PID).readings()[-1]["mgdl"],125)
        self.assertEqual(request.call_args_list[1].args[1]["version"],"4.18.0")

if __name__=="__main__":
    unittest.main()

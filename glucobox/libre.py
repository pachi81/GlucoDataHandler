"""Experimental LibreLinkUp reader, ported from GDH LibreLinkSourceTask (MIT).
Never accepts terms of service or chooses an ambiguous patient automatically.
"""
from datetime import datetime, timezone
import hashlib
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from bridge import OPENER, SourceError, HISTORY_MINUTES

VERSION = "4.17.0"
TREND = {1:"SingleDown", 2:"FortyFiveDown", 3:"Flat", 4:"FortyFiveUp", 5:"SingleUp"}
REGION_RE = re.compile(r"[a-z]{2,5}")
MAX_BODY = 1024 * 1024


def request_json(url, headers, body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode("utf-8"),
                                 headers=headers, method="GET" if body is None else "POST")
    try:
        with OPENER.open(req, timeout=15) as response:
            raw = response.read(MAX_BODY+1)
            if len(raw) > MAX_BODY:
                raise SourceError("response_too_large")
            return json.loads(raw)
    except urllib.error.HTTPError as error:
        if error.code == 403:
            # GDH handles minimum-version requests. Only use a bounded, syntactically valid
            # version from the trusted HTTPS endpoint, without following arbitrary redirects.
            try:
                reply=json.loads(error.read(4096))
                minimum=reply.get("data",{}).get("minimumVersion","")
                if isinstance(minimum,str) and re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,3}",minimum):
                    raise VersionRequired(minimum)
            except (ValueError,TypeError,AttributeError):
                pass
        raise SourceError("http_"+str(error.code)) from None
    except (OSError,ValueError):
        raise SourceError("network_or_response_error") from None


class VersionRequired(SourceError):
    def __init__(self, version):
        super().__init__("libre_version_required")
        self.version = version


def response_data(reply):
    if not isinstance(reply,dict):
        raise SourceError("unexpected_response")
    status=reply.get("status")
    if status==4:
        # Accept terms / re-authenticate in the official app, never on the user's behalf.
        raise SourceError("libre_action_required")
    if status != 0:
        raise SourceError("libre_auth_or_api_error")
    if "data" not in reply:
        raise SourceError("unexpected_response")
    return reply["data"]


def utc_timestamp(value):
    # FactoryTimestamp is UTC, English US format in GDH. Do not guess the local
    # timezone when it is absent: an incorrect time can make stale data look live.
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4}) (\d{1,2}):(\d{1,2}):(\d{1,2}) (AM|PM)", str(value), re.I)
    if not match:
        return None
    month, day, year, hour, minute, second = map(int, match.groups()[:6])
    if not 1 <= hour <= 12:
        return None
    hour = hour % 12 + (12 if match.group(7).upper()=="PM" else 0)
    try:
        return int(datetime(year,month,day,hour,minute,second,tzinfo=timezone.utc).timestamp()*1000)
    except (ValueError,OverflowError,OSError):
        return None


def parse_graph(data, patient_id, now_ms):
    if not isinstance(data,dict):
        raise SourceError("unexpected_response")
    connection=data.get("connection")
    if not isinstance(connection,dict):
        raise SourceError("unexpected_response")
    # Scoped endpoint plus explicit identity check on the response if present.
    if connection.get("patientId") is not None and connection["patientId"] != patient_id:
        raise SourceError("libre_patient_mismatch")
    latest=connection.get("glucoseMeasurement")
    if not isinstance(latest,dict):
        raise SourceError("libre_no_measurement")
    graph=data.get("graphData")
    if not isinstance(graph,list):
        graph=[]
    result={}
    for entry in [*graph,latest]:
        if not isinstance(entry,dict):
            continue
        value=entry.get("ValueInMgPerDl")
        if type(value) not in (int,float) or not 36 <= value <= 600 or not math.isfinite(value) or value!=int(value):
            continue
        stamp=utc_timestamp(entry.get("FactoryTimestamp"))
        if stamp is None or stamp>now_ms+60000 or stamp<now_ms-HISTORY_MINUTES*60000:
            continue
        raw_trend=entry.get("TrendArrow")
        trend=TREND.get(raw_trend,"None") if type(raw_trend) is int else "None"
        result[stamp]={"timestamp":stamp,"mgdl":int(value),"trend":trend}
    # Require the actual latest measurement to be valid; do not silently substitute graph history.
    latest_ts=utc_timestamp(latest.get("FactoryTimestamp"))
    latest_value=latest.get("ValueInMgPerDl")
    if (latest_ts is None or latest_ts not in result or type(latest_value) not in (int,float)
            or not 36<=latest_value<=600 or not math.isfinite(latest_value) or latest_value!=int(latest_value)
            or latest_ts != max(result)):
        raise SourceError("libre_invalid_latest")
    return sorted(result.values(),key=lambda x:x["timestamp"])


class LibreLinkUp:
    def __init__(self, account, password, patient_id=""):
        self.account=account
        self.password=password
        self.patient_id=patient_id
        self.region=""
        self.version=VERSION
        self.token=""
        self.expires=0
        self.user_id=""

    def request(self,path,body=None):
        host="api"+("-"+self.region if self.region else "")+".libreview.io"
        headers={"product":"llu.android","version":self.version,"Accept":"application/json",
                 "Content-Type":"application/json","cache-control":"no-cache",
                 "Account-Id":hashlib.sha256(self.user_id.encode("utf-8")).hexdigest()}
        if self.token:
            headers["Authorization"]="Bearer "+self.token
        try:
            return response_data(request_json("https://"+host+path,headers,body))
        except VersionRequired as exc:
            self.version=exc.version
            headers["version"]=self.version
            return response_data(request_json("https://"+host+path,headers,body))

    def reset(self):
        self.token=""
        self.expires=0
        self.user_id=""

    def authenticate(self):
        if self.token and time.time()<self.expires:
            return
        self.reset()
        visited=set()
        for _ in range(4):
            if self.region in visited:
                raise SourceError("libre_redirect_loop")
            visited.add(self.region)
            data=self.request("/llu/auth/login",{"email":self.account,"password":self.password})
            if not isinstance(data,dict):
                raise SourceError("unexpected_response")
            if data.get("redirect") is True:
                region=data.get("region")
                if not isinstance(region,str) or not REGION_RE.fullmatch(region):
                    raise SourceError("libre_invalid_redirect")
                self.region=region
                continue
            user=data.get("user")
            ticket=data.get("authTicket")
            if not isinstance(user,dict) or not isinstance(ticket,dict):
                raise SourceError("libre_auth_or_api_error")
            token=ticket.get("token")
            user_id=user.get("id")
            expires=ticket.get("expires")
            if (not isinstance(token,str) or not token or not isinstance(user_id,str) or not user_id
                    or type(expires) not in (int,float) or not math.isfinite(expires) or expires<=time.time()):
                raise SourceError("libre_auth_or_api_error")
            self.token,self.user_id,self.expires=token,user_id,expires
            return
        raise SourceError("libre_redirect_loop")

    def patients(self):
        self.authenticate()
        data=self.request("/llu/connections")
        if not isinstance(data,list):
            raise SourceError("unexpected_response")
        patients={}
        for row in data:
            if not isinstance(row,dict):
                continue
            pid=row.get("patientId")
            if not isinstance(pid,str) or not pid or len(pid)>128:
                continue
            first=row.get("firstName")
            last=row.get("lastName")
            name=" ".join(x for x in (first,last) if isinstance(x,str)).strip()
            patients[pid]=name
        if not patients:
            raise SourceError("libre_no_patient")
        return patients

    def read_once(self):
        self.authenticate()
        if not self.patient_id:
            raise SourceError("libre_select_patient")
        # Validate connection each time, never silently switch to another person.
        if self.patient_id not in self.patients():
            raise SourceError("libre_patient_mismatch")
        data=self.request("/llu/connections/"+urllib.parse.quote(self.patient_id,safe="")+"/graph")
        return parse_graph(data,self.patient_id,int(time.time()*1000))

    def readings(self):
        try:
            return self.read_once()
        except SourceError as exc:
            if str(exc) not in ("http_401","http_403"):
                raise
            self.reset()
            return self.read_once()

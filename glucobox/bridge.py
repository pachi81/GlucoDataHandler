"""Experimental, read-only desktop port of GlucoDataHandler's DexcomShareSourceTask.
MIT; upstream copyright (c) 2023 Michael Pach; public application IDs documented
by pydexcom (c) 2023 Gage Benne. See LICENSE and README.
"""
import argparse
import getpass
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = {"eu": "https://shareous1.dexcom.com", "us": "https://share2.dexcom.com",
        "jp": "https://share.dexcom.jp"}
APP_IDS = {"eu": "d89443d2-327c-4a6f-89e5-496bbb0317db",
           "us": "d89443d2-327c-4a6f-89e5-496bbb0317db",
           "jp": "d8665ade-9673-4e27-9ff6-92db4ce13d13"}
TRENDS = ["None","DoubleUp","SingleUp","FortyFiveUp","Flat","FortyFiveDown",
          "SingleDown","DoubleDown","NotComputable","RateOutOfRange"]
TTL = 360  # Push entry expires if this process stops; measurement age checked separately.
HISTORY_MINUTES = 180
STALE_SECONDS = 12 * 60  # Technical freshness indicator, not a medical threshold.

class SourceError(Exception):
    """Sanitized failure; do not log untrusted responses or credentials."""

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

def send_json(url, body, headers=None, decode=True):
    data = b"" if body is None else json.dumps(body, allow_nan=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
            headers={"Content-Type":"application/json","Accept":"application/json", **(headers or {})})
    try:
        with OPENER.open(req, timeout=15) as response:
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise SourceError("response_too_large")
            return json.loads(raw) if decode else None
    except urllib.error.HTTPError as error:
        # Dexcom sometimes reports an invalid session as HTTP 500. Do not retry
        # arbitrary 500s or expose server response bodies in logs.
        if error.code == 500:
            try:
                payload = json.loads(error.read(4096))
                if isinstance(payload, dict) and payload.get("Code") in ("SessionNotValid", "SessionNotFound"):
                    raise SourceError("session_expired") from None
            except (ValueError, UnicodeError):
                pass
        raise SourceError("http_" + str(error.code)) from None
    except (OSError, ValueError):
        raise SourceError("network_or_response_error") from None

def checked_id(value):
    try:
        if not isinstance(value, str) or uuid.UUID(value).int == 0:
            raise ValueError
        return str(uuid.UUID(value))
    except (TypeError, ValueError):
        raise SourceError("invalid_session_or_account") from None

def parse_readings(raw, now_ms):
    if not isinstance(raw, list):
        raise SourceError("unexpected_response")
    result = {}
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        value = entry.get("Value")
        # Range from upstream Constants.kt; no interpretation or dosing.
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if not 36 <= value <= 600 or not math.isfinite(value) or value != int(value):
            continue
        stamp = re.fullmatch(r"/?Date\((\d{13})(?:[+-]\d{4})?\)/?", str(entry.get("WT", "")))
        if not stamp:
            continue
        ts = int(stamp.group(1))
        if ts > now_ms + 60_000 or ts < now_ms - HISTORY_MINUTES * 60_000:
            continue
        trend = entry.get("Trend")
        if isinstance(trend, int) and not isinstance(trend, bool) and 0 <= trend < len(TRENDS):
            trend = TRENDS[trend]
        if not isinstance(trend, str) or trend not in TRENDS:
            trend = "None"
        result[ts] = {"timestamp": ts, "mgdl": int(value), "trend": trend}
    return sorted(result.values(), key=lambda x: x["timestamp"])

class Dexcom:
    def __init__(self, account, password, region):
        self.account, self.password = account, password
        self.base = BASE[region] + "/ShareWebServices/Services/"
        self.app_id = APP_IDS[region]
        self.session = None

    def request(self, path, body=None, query=None):
        url = self.base + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        return send_json(url, body, {"User-Agent":"Dexcom Share/3.0.2.11 CFNetwork/711.2.23 Darwin/14.0.0"})

    def authenticate(self):
        account_id = checked_id(self.request("General/AuthenticatePublisherAccount",
                {"accountName":self.account,"password":self.password,"applicationId":self.app_id}))
        self.session = checked_id(self.request("General/LoginPublisherAccountById",
                {"accountId":account_id,"password":self.password,"applicationId":self.app_id}))

    def readings(self):
        if not self.session:
            self.authenticate()
        try:
            raw = self.request("Publisher/ReadPublisherLatestGlucoseValues",
                query={"sessionId":self.session,"minutes":HISTORY_MINUTES,"maxCount":36})
        except SourceError as e:
            if str(e) not in ("session_expired","http_401"):
                raise
            self.session = None
            self.authenticate()
            raw = self.request("Publisher/ReadPublisherLatestGlucoseValues",
                query={"sessionId":self.session,"minutes":HISTORY_MINUTES,"maxCount":36})
        return parse_readings(raw, int(time.time()*1000))

def payload(readings, demo=False, now_ms=None):
    now = int(time.time()*1000) if now_ms is None else now_ms
    latest = readings[-1] if readings else None
    if not latest or now-latest["timestamp"] > STALE_SECONDS*1000:
        return {"schema":1,"demo":demo,"status":"stale","latest":None,"history":[],"delta":None}
    previous = readings[-2] if len(readings) > 1 else None
    gap = latest["timestamp"] - previous["timestamp"] if previous else 0
    delta = latest["mgdl"]-previous["mgdl"] if 240_000 <= gap <= 360_000 else None
    return {"schema":1,"demo":demo,"status":"ok","latest":latest,"history":readings,"delta":delta}

def demo_readings(now):
    return [{"timestamp": now-(35-i)*300_000,
             "mgdl": 145+round(22*math.sin(i/5)), "trend":"Flat"} for i in range(36)]

def push(port, data, demo=False):
    key = "glucobox.demo" if demo else "glucobox.live"
    send_json(f"http://127.0.0.1:{port}/api/push/{key}?ttl={TTL}", data, decode=False)

def main():
    parser = argparse.ArgumentParser(description="GlucoBox experimental display bridge")
    parser.add_argument("--demo", action="store_true", help="Synthetic measurements, separate demo key")
    parser.add_argument("--region", choices=BASE, default="eu")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("invalid port")
    client = None
    if not args.demo:
        print("Unofficial Dexcom Share interface. Use only an authorized account; not for treatment or alarms.")
        print("Only paired PhoneBox displays receive measurements. PhoneBox may retain pushed values.")
        account = input("Dexcom publisher account: ").strip()
        password = getpass.getpass("Dexcom password (not saved): ")
        if not account or not password:
            parser.error("account and password required")
        client = Dexcom(account, password, args.region)
    try:
        while True:
            try:
                readings = demo_readings(int(time.time()*1000)) if args.demo else client.readings()
                data = payload(readings, args.demo)
            except SourceError as e:
                print("Source unavailable:", str(e), file=sys.stderr)
                data = {"schema":1,"demo":args.demo,"status":"error","latest":None,"history":[],"delta":None}
            try:
                push(args.port, data, args.demo)
                print("PhoneBox:", data["status"], "(demo)" if args.demo else "", flush=True)
            except SourceError as e:
                print("PhoneBox unavailable:", str(e), file=sys.stderr)
                if args.once:
                    return 1
            if args.once:
                return 0 if data["status"] == "ok" else 1
            time.sleep(300)
    except KeyboardInterrupt:
        print("Stopped. The last push expires automatically.")
        return 0

if __name__ == "__main__":
    raise SystemExit(main())

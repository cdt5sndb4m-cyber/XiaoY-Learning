"""Temporary-database test client authentication, never used by app."""
import secrets,urllib.request,json
from urllib.parse import urlsplit
creds={}
cookies={}
def bind(s,db):
    base=f"http://127.0.0.1:{s.server_port}"
    u=creds.setdefault(str(db),{"username":"test-admin","password":secrets.token_urlsafe(24)})
    def post(path,p):
        r=urllib.request.Request(base+path,data=json.dumps(p).encode(),headers={"Content-Type":"application/json","X-Learning-Request":"1","Origin":base})
        return urllib.request.urlopen(r,timeout=8)
    code=s.activation.take_display_code()
    if code:
        with post("/api/account/setup",u|{"activation":code}) as r:assert r.status==200
    with post("/api/login",u) as r:cookies[base]=r.headers["Set-Cookie"].split(";",1)[0]
def headers(base,data=None,extra=None):
    h={"Cookie":cookies[base]}
    if data is not None:h.update({"Content-Type":"application/json","X-Learning-Request":"1","Origin":base})
    h.update(extra or {})
    return h

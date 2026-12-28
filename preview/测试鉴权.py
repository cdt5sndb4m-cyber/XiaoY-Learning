"""Only for synthetic temporary fixtures. Always select the actor explicitly."""
import secrets,urllib.request,json
from pathlib import Path
import 学习系统 as app
creds={}
cookies={}
paths={}
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def headers(base,data=None,extra=None,role="learner"):
    h={"Cookie":cookies[base,role]} if role else {}
    if data is not None:h.update({"Content-Type":"application/json","X-Learning-Request":"1","Origin":base})
    h.update(extra or {})
    return h
def call(base,path,data=None,role="learner"):
    req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=headers(base,data,role=role))
    with opener.open(req,timeout=10) as r:return json.load(r),r.headers
def bind(s,db):
    base=f"http://127.0.0.1:{s.server_port}"
    code=s.activation.take_display_code()
    for role in ("super","learner","content","teacher"):
        u=creds.setdefault((str(db),role),{"username":"test-"+role,"password":secrets.token_urlsafe(24)})
        if code:
            activation=code if role=="super" else call(base,"/api/account/invite",{"role":role},"super")[0]["activation"]
            assert call(base,"/api/account/setup",u|{"activation":activation},None)[0]["role"]==role
        cookies[base,role]=call(base,"/api/login",u,None)[1]["Set-Cookie"].split(";",1)[0]
    me=call(base,"/api/account/me")[0]
    paths[db]=app.private_path(db,me["id"])
    if code:
        members=call(base,"/api/account/list",role="super")[0]["accounts"]
        ids={a["role"]:a["id"] for a in members}
        gid=call(base,"/api/account/assign",{"teacher":ids["teacher"],"learner":ids["learner"]},"super")[0]["id"]
        call(base,"/api/teaching/consent",{"id":gid,"accept":True})
    call(base,"/api/dashboard")
def grade(base,batch):
    gid=call(base,"/api/teaching/links",role="teacher")[0][0]["id"]
    return call(base,"/api/teaching/grade",{"id":gid,"batch":batch},"teacher")[0]

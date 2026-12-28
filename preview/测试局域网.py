"""Role boundaries on loopback only, synthetic DB only."""
import tempfile,threading,urllib.request as u,urllib.error,json,secrets,time,sys,sqlite3
from pathlib import Path
import 学习系统 as app
import 账号 as auth
from 局域网 import verify_wifi,LanAccess,WifiBinding
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import 测试鉴权 as fixture

def main():
    policy=LanAccess(WifiBinding("192.168.10.15",24))
    assert policy.permits_peer("192.168.10.9") and not policy.permits_peer("192.168.1.1")
    for address in ("0.0.0.0","127.0.0.1","8.8.8.8","192.168.1.0","192.168.1.255"):
        try:WifiBinding(address,24)
        except ValueError:pass
        else:raise AssertionError(address)
    with tempfile.TemporaryDirectory(prefix="isolation_") as td:
        db=Path(td)/"test.sqlite3"
        # No actual LAN binding or adapter queries.
        fake=SimpleNamespace(binding=SimpleNamespace(address="127.0.0.1"),permits_peer=lambda ip:ip=="127.0.0.1")
        local,lan=servers=[app.make_server(db,0),app.make_server(db,0,fake)]
        assert lan.activation.take_display_code() is None
        ts=[threading.Thread(target=x.serve_forever,daemon=True) for x in servers]
        for t in ts:t.start()
        local,lan=servers
        opener=u.build_opener(u.ProxyHandler({}))
        def req(s,path,p=None,status=200,cookie=None,origin=True,extra=None):
            base=f"http://{s.server_address[0]}:{s.server_port}";h={}
            if cookie:h["Cookie"]=cookie
            if p is not None:
                h.update({"Content-Type":"application/json","X-Learning-Request":"1"})
                if origin:h["Origin"]=base
            h.update(extra or {})
            q=u.Request(base+path,data=None if p is None else json.dumps(p).encode(),headers=h)
            try:r=opener.open(q,timeout=8)
            except urllib.error.HTTPError as e:r=e
            with r:
                assert r.status in (status if isinstance(status,tuple) else (status,)),(path,r.status,status)
                raw=r.read()
                return (json.loads(raw) if r.headers["Content-Type"].startswith("application/json") else raw.decode()),r.headers
        def login(s,creds):
            _,h=req(s,"/api/login",creds)
            assert "HttpOnly" in h["Set-Cookie"] and "SameSite=Strict" in h["Set-Cookie"]
            return h["Set-Cookie"].split(";",1)[0]
        def creds(name):return {"username":name,"password":secrets.token_urlsafe(24)}
        def call(cookie,path,data=None,status=200,**kwargs):
            return req(local,"/api/"+path,data,status,cookie,**kwargs)[0]
        def invite(role):return call(root,"account/invite",{"role":role})
        try:
            for s in servers:
                for path in app.GET|{"/api/results/attempt"}:req(s,path,status=401)
                for path in app.POST|{"/api/logout"}:req(s,path,{},401)
                req(s,"/api/account/setup",{},403,origin=False)
            fixture.bind(local,db)
            base=f"http://127.0.0.1:{local.server_port}"
            root,student,writer,tutor=[fixture.cookies[base,r] for r in ("super","learner","content","teacher")]
            call(None,"login",fixture.creds[str(db),"learner"]|{"role":"super"},403)
            members=call(root,"account/list")
            assert all(set(x)=={"id","username","role","enabled"} for x in members["accounts"])
            ids={a["role"]:a["id"] for a in members["accounts"]}
            gid=members["links"][0]["id"]
            for role in ("super","teacher","content"):
                req(lan,"/api/login",fixture.creds[str(db),role],401)
            for cookie in (root,tutor,writer):
                for path in ("dashboard","results/unknown","export"):call(cookie,path,status=403)
                for path in ("start","submit","offline/create","rate"):call(cookie,path,{},403)
            for cookie in (tutor,writer,student):
                call(cookie,"account/list",status=403)
                for action in ("invite","change","revoke","assign","unassign"):
                    call(cookie,"account/"+action,{"id":ids["learner"],"role":"super"},403)
            for cookie in (root,tutor,student):
                call(cookie,"course/import",{"course_id":"ai-literacy"},403)
                call(cookie,"import",{"type":"questions"},403)
            for role in ("super","admin","unknown",None):call(root,"account/invite",{"role":role},403)
            for change in ({"id":ids["super"],"enabled":False},{"id":ids["learner"],"role":"teacher"},
                           {"id":ids["teacher"],"role":"learner"},{"id":ids["content"],"role":"super"}):
                call(root,"account/change",change,403)
            for cookie in (root,writer,tutor,student):
                call(cookie,"import",{"type":"reviews"},403)
                call(cookie,"unlisted",{},403)
            exp=invite("learner")
            with app.db_open(db) as c:c.execute("UPDATE invitation SET expires=0 WHERE id=?",(exp["id"],))
            call(None,"account/setup",creds("expired")|{"activation":exp["activation"]},401)
            rev=invite("learner")
            call(root,"account/revoke",{"id":rev["id"]})
            call(None,"account/setup",creds("revoked")|{"activation":rev["activation"]},401)
            staff=invite("teacher")
            teacher=creds("other-teacher")
            setup=teacher|{"activation":staff["activation"]}
            req(lan,"/api/account/setup",setup,401)
            call(None,"account/setup",setup|{"role":"super"},403)
            assert call(None,"account/setup",setup)["role"]=="teacher"
            other_tutor=login(local,teacher)
            inv=invite("learner")
            barrier=threading.Barrier(2)
            def register(s):
                person=creds("race-"+str(s.server_port))
                barrier.wait(timeout=10)
                out,_=req(s,"/api/account/setup",person|{"activation":inv["activation"]},(200,401))
                return person if out.get("role")=="learner" else None
            with ThreadPoolExecutor(2) as pool:
                winners=list(filter(None,pool.map(register,servers)))
            assert len(winners)==1
            B=winners[0]
            call(None,"account/setup",creds("replay")|{"activation":inv["activation"]},401)
            with app.db_open(db) as c:
                assert c.execute("SELECT count(*) FROM account").fetchone()[0]==6
                assert c.execute("SELECT count(*) FROM invitation WHERE used_by IS NOT NULL").fetchone()[0]==5
                assert c.execute("SELECT count(*) FROM account WHERE role='super'").fetchone()[0]==1
                assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='attempt'").fetchone()
            b=login(local,B)
            mobile=login(lan,B)
            bid=call(b,"account/me")["id"]
            assert req(lan,"/api/dashboard",cookie=mobile)[0]["attempt_count"]==0
            # Independent login sessions against the same temporary learner store.
            paper=call(b,"start",{"course":"基础英语","count":2})
            rid={"attempt_id":paper["attempt_id"]}
            edit=rid|{"position":1,"revision":0,"answers":{"eng-001":0}}
            assert call(b,"draft/save",edit)["revision"]==1
            saved=req(lan,"/api/draft/open",rid,cookie=mobile)[0]
            assert saved["position"]==1 and saved["answers"]["eng-001"]==0
            update=edit|{"revision":1,"answers":{"eng-001":0,"eng-002":False}}
            assert req(lan,"/api/draft/save",update,cookie=mobile)[0]["revision"]==2
            call(b,"draft/save",edit|{"revision":1},409)
            call(b,"submit",edit|{"revision":1},409)
            refreshed=call(b,"draft/open",rid)
            assert refreshed["revision"]==2 and refreshed["answers"]["eng-002"] is False
            assert not call(b,"weekly",{"offset":0})["answers"]
            call(b,"draft/discard",rid|{"revision":2})
            req(lan,"/api/backup/list",status=403,cookie=mobile)
            req(lan,"/api/backup/create",{"confirm":True},403,cookie=mobile)
            req(lan,"/api/dashboard",cookie=b,status=401)
            call(student,"dashboard",extra={"X-Learning-Account":bid},status=403)
            req(lan,"/api/start",{},403,cookie=mobile,origin=False)
            req(lan,"/api/start",{},403,cookie=mobile,extra={"X-Learning-Request":"0"})
            req(lan,"/api/dashboard",status=403,cookie=mobile,extra={"Host":"bad.example"})
            call(student,"start",{},403,extra={"Origin":f"http://localhost:{local.server_port}"})
            a=call(student,"start",{"course":"逻辑与表达","count":2})["attempt_id"]
            call(student,"submit",{"attempt_id":a,"answers":{"logic-001":"私密回答","logic-002":2}})
            for cookie in (root,writer,tutor):call(cookie,"results/"+a,status=403)
            call(b,"results/"+a,status=400)
            call(b,"submit",{"attempt_id":a,"answers":{}},400)
            call(b,"rate",{"attempt_id":a,"question_id":"logic-001","version":1,"rating":1},400)
            assert "私密回答" not in app.j(call(root,"account/list"))
            assert not call(b,"export")["results"]
            assert call(student,"export")["account_id"]==ids["learner"]
            for owner,other in ((b,student),(student,b)):
                payload=call(owner,"offline/create",{"course":"基础英语","count":1})["template"]
                payload["answers"]={"eng-001":0}
                call(other,"import",payload,400)
                for staff_cookie in (writer,tutor,root):call(staff_cookie,"import",payload,403)
                assert not call(owner,"import",payload)["duplicate"]
                assert call(owner,"import",payload)["duplicate"]
                if owner==b:
                    assert req(lan,"/api/import",payload,cookie=mobile)[0]["duplicate"]
                    assert req(lan,"/api/weekly",{"offset":0},cookie=mobile)[0]["submitted"]==1
            with app.account_db(db,call(b,"account/me")) as c:
                for table in ("account","invitation","teaching","batch"):
                    try:c.execute("SELECT * FROM common."+table).fetchall()
                    except sqlite3.DatabaseError:pass
                    else:raise AssertionError(table)
            grade={"schema_version":1,"type":"reviews","batch_id":"grade-test","records":[
                {"attempt_id":a,"question_id":"logic-001","question_version":1,"score":5,"feedback":"测试"}]}
            def check_denied(cookie,g):
                call(cookie,"teaching/pending",{"id":g},403)
                call(cookie,"teaching/grade",{"id":g,"batch":grade},403)
            for cookie in (other_tutor,student,b,root,writer):check_denied(cookie,gid)
            rows=call(tutor,"teaching/pending",{"id":gid})
            assert len(rows)==1 and rows[0]["response"]=="私密回答"
            assert set(rows[0])=={"attempt_id","id","version","prompt","points","response","rubric"}
            call(tutor,"teaching/grade",{"id":gid,"batch":grade|{"type":"questions"}},403)
            new=call(root,"account/assign",{"teacher":ids["teacher"],"learner":bid})["id"]
            check_denied(tutor,new)
            call(student,"teaching/consent",{"id":new,"accept":True},403)
            call(b,"teaching/consent",{"id":new,"accept":True})
            assert not call(tutor,"teaching/pending",{"id":new})
            call(tutor,"teaching/grade",{"id":new,"batch":grade},400)
            assert call(student,"results/"+a)["pending"]==1
            call(root,"account/unassign",{"id":new})
            check_denied(tutor,new)
            call(student,"teaching/consent",{"id":gid,"accept":False})
            check_denied(tutor,gid)
            new=call(root,"account/assign",{"teacher":ids["teacher"],"learner":ids["learner"]})["id"]
            assert gid!=new
            check_denied(tutor,new)
            call(student,"teaching/consent",{"id":new,"accept":True})
            assert call(tutor,"teaching/grade",{"id":new,"batch":grade})["count"]==1
            assert call(tutor,"teaching/grade",{"id":new,"batch":grade})["duplicate"]
            assert not call(tutor,"teaching/pending",{"id":new})
            call(root,"account/change",{"id":ids["teacher"],"role":"content"})
            call(tutor,"account/me",status=401)
            call(root,"account/change",{"id":ids["teacher"],"role":"teacher"})
            call(tutor,"account/me",status=401)
            assert not call(login(local,fixture.creds[str(db),"teacher"]),"teaching/links")
            for flag in (False,True):
                call(root,"account/change",{"id":bid,"enabled":flag})
                call(b,"export",status=401)
                req(lan,"/api/dashboard",cookie=mobile,status=401)
                if not flag:call(None,"login",B,401)
            assert len(call(login(local,B),"export")["results"])==1
            call(student,"logout",{})
            call(student,"dashboard",status=401)
            with local.sessions.lock:local.sessions.tokens={k:(v[0],0,v[2]) for k,v in local.sessions.tokens.items()}
            call(root,"account/list",status=401)
            with lan.sessions.lock:lan.sessions.failures=[]
            bad=creds("unknown-user")
            for _ in range(5):req(lan,"/api/login",bad,401)
            req(lan,"/api/login",B,429)
            with lan.sessions.lock:lan.sessions.failures=[time.monotonic()-61]*5
            login(lan,B)
            with local.activation.lock:local.activation.failures=[]
            for _ in range(5):call(None,"account/setup",B,401)
            call(None,"account/setup",B,429)
            fresh=app.make_server(db,0)
            try:assert fresh.activation.take_display_code() is None
            finally:fresh.server_close()
        finally:
            for s,t in zip(servers,ts):s.shutdown();s.server_close();t.join(timeout=3)
        for name in ("local_account","account","attempt"):
            legacy=Path(td)/(name+".sqlite3")
            with app.db_open(legacy) as c:
                c.execute("CREATE TABLE "+name+"(marker TEXT)")
                c.execute("INSERT INTO "+name+" VALUES('synthetic')")
            original=legacy.read_bytes()
            try:app.init_db(legacy)
            except ValueError:pass
            else:raise AssertionError("accepted old DB")
            assert legacy.read_bytes()==original
        print("PASS: role and account isolation, teaching consent, revocation, invitation race, loopback LAN simulation, CSRF, login, throttles and legacy refusal.")
if __name__=="__main__":main()

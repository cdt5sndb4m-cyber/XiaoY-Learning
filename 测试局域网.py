"""v0.5 multi-account isolation regression, synthetic DB only."""
import tempfile,threading,urllib.request as u,urllib.error,json,secrets,time,sys,sqlite3
from pathlib import Path
import 学习系统 as app
import 账号 as auth
from 局域网 import verify_wifi,LanAccess,WifiBinding
def main():
    binding=verify_wifi(sys.argv[1],sys.argv[2])
    with tempfile.TemporaryDirectory(prefix="ylearn_multi_") as td:
        db=Path(td)/"legacy.sqlite3"
        app.init_db(db)
        with app.db_open(db) as c:
            old=app.start(c,{"mode":"practice","course":"基础英语","count":1})
            old_r=app.submit(c,{"attempt_id":old["attempt_id"],"answers":{"eng-001":1}},lock=False)
            old_id=old["attempt_id"]
            raw=c.execute("SELECT result FROM attempt WHERE id=?",(old_id,)).fetchone()[0]
        servers=[app.make_server(db,0),app.make_server(db,0,LanAccess(binding))]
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
                assert r.status==status,(path,r.status,status)
                raw=r.read()
                return (json.loads(raw) if r.headers["Content-Type"].startswith("application/json") else raw.decode()),r.headers
        A={"username":"admin-test","password":secrets.token_urlsafe(24)}
        B={"username":"learner-test","password":secrets.token_urlsafe(24)}
        def login(s,creds):
            _,h=req(s,"/api/login",creds)
            assert "HttpOnly" in h["Set-Cookie"] and "SameSite=Strict" in h["Set-Cookie"]
            return h["Set-Cookie"].split(";",1)[0]
        try:
            for s in servers:
                for path in ("/api/dashboard","/api/export","/api/courses","/api/account/me","/api/results/"+old_id):req(s,path,status=401)
                for path in ("/api/start","/api/submit","/api/import","/api/rate","/api/course/import","/api/offline/create","/api/logout","/api/account/invite"):req(s,path,{},401)
                req(s,"/api/account/setup",A,401)
                req(s,"/api/account/setup",A,403,origin=False)
            code=local.activation.take_display_code()
            assert code and local.activation.take_display_code() is None
            req(local,"/api/account/setup",A|{"activation":code})
            other=lan.activation.take_display_code()
            req(lan,"/api/account/setup",B|{"activation":other},401)
            ac=login(local,A)
            who,_=req(local,"/api/account/me",cookie=ac);assert who["role"]=="admin"
            req(local,"/api/results/"+old_id,cookie=ac)
            inv,_=req(local,"/api/account/invite",{},cookie=ac)
            # Two processes/servers racing a single invitation must create exactly one account.
            outcomes=[]
            barrier=threading.Barrier(2)
            def race_registration(server):
                base=f"http://{server.server_address[0]}:{server.server_port}"
                body=B|{"activation":inv["activation"]}
                r=u.Request(base+"/api/account/setup",data=json.dumps(body).encode(),headers={"Origin":base,"Content-Type":"application/json","X-Learning-Request":"1"})
                barrier.wait()
                try:
                    with opener.open(r,timeout=10) as res:outcomes.append(res.status)
                except urllib.error.HTTPError as e:outcomes.append(e.code)
            threads=[threading.Thread(target=race_registration,args=(server,)) for server in servers]
            for worker in threads:worker.start()
            for worker in threads:worker.join(timeout=12)
            assert sorted(outcomes)==[200,401],outcomes
            req(lan,"/api/account/setup",B|{"activation":inv["activation"]},401)
            with app.db_open(db) as c:
                assert c.execute("SELECT count(*) FROM account").fetchone()[0]==2
                assert c.execute("SELECT count(*) FROM invitation WHERE used_by IS NOT NULL").fetchone()[0]==1
            expired,_=req(local,"/api/account/invite",{},cookie=ac)
            with app.db_open(db) as c:c.execute("UPDATE invitation SET expires=0 WHERE digest=?",(auth.code_digest(expired["activation"]),))
            req(local,"/api/account/setup",B|{"activation":expired["activation"]},401)
            bc=login(lan,B)
            blo=login(local,B)
            bwho,_=req(lan,"/api/account/me",cookie=bc);assert bwho["role"]=="learner" and bwho["id"]!=who["id"]
            assert req(lan,"/api/dashboard",cookie=bc)[0]["attempt_count"]==0
            assert req(local,"/api/dashboard",cookie=blo)[0]["attempt_count"]==0
            req(lan,"/api/results/"+old_id,status=400,cookie=bc)
            req(lan,"/api/submit",{"attempt_id":old_id,"answers":{}},400,cookie=bc)
            req(lan,"/api/rate",{"attempt_id":old_id,"question_id":"eng-001","version":1,"rating":1},400,cookie=bc)
            req(lan,"/api/start",{"mode":"review","count":1},400,cookie=bc)
            req(lan,"/api/account/invite",{},403,cookie=bc)
            req(lan,"/api/course/import",{"course_id":"ai-literacy"},403,cookie=bc)
            q={"id":"multi-test","version":1,"course":"新专业","chapter":"入门","skill":"示例","prompt":"示例题","source":"测试","explanation":"测试","difficulty":"专业","type":"boolean","points":10,"answer":True}
            batch={"schema_version":1,"batch_id":"common-q","type":"questions","records":[q]}
            req(lan,"/api/import",batch,403,cookie=bc)
            req(local,"/api/import",batch,cookie=ac)
            b_exam,_=req(lan,"/api/start",{"mode":"exam","course":"新专业","count":1},cookie=bc)
            assert b_exam["questions"][0]["id"]=="multi-test" and "answer" not in b_exam["questions"][0]
            req(local,"/api/submit",{"attempt_id":b_exam["attempt_id"],"answers":{}},400,cookie=ac)
            result,_=req(lan,"/api/submit",{"attempt_id":b_exam["attempt_id"],"answers":{"multi-test":True}},cookie=bc)
            assert result["score"]==10
            req(local,"/api/results/"+b_exam["attempt_id"],status=400,cookie=ac)
            if app.learning.available():req(lan,"/api/rate",{"attempt_id":b_exam["attempt_id"],"question_id":"multi-test","version":1,"rating":3},cookie=bc)
            short,_=req(lan,"/api/start",{"mode":"practice","course":"逻辑与表达","count":1},cookie=bc)
            req(lan,"/api/submit",{"attempt_id":short["attempt_id"],"answers":{"logic-001":"独立学员答案"}},cookie=bc)
            grade={"schema_version":1,"type":"reviews","batch_id":"multi-review","records":[{"attempt_id":short["attempt_id"],"question_id":"logic-001","question_version":1,"score":5,"feedback":"测试"}]}
            req(local,"/api/import",grade,400,cookie=ac)
            req(lan,"/api/import",grade,cookie=bc)
            pack,_=req(local,"/api/offline/create",{"course":"基础英语","count":1},cookie=ac)
            payload=pack["template"];payload["answers"]={"eng-001":0}
            req(lan,"/api/import",payload,400,cookie=bc)
            req(local,"/api/import",payload,cookie=ac)
            own,_=req(lan,"/api/offline/create",{"course":"基础英语","count":1},cookie=bc)
            op=own["template"];op["answers"]={"eng-001":0}
            req(local,"/api/import",op,400,cookie=ac);req(lan,"/api/import",op,cookie=bc)
            exa,_=req(local,"/api/export",cookie=ac);exb,_=req(lan,"/api/export",cookie=bc)
            assert exa["account_id"]==who["id"] and exb["account_id"]==bwho["id"]
            assert old_id in [x["attempt_id"] for x in exa["results"]] and old_id not in [x["attempt_id"] for x in exb["results"]]
            assert b_exam["attempt_id"] not in [x["attempt_id"] for x in exa["results"]]
            assert "独立学员答案" not in json.dumps(exa,ensure_ascii=False)
            with app.db_open(db) as c:assert c.execute("SELECT result FROM attempt WHERE id=?",(old_id,)).fetchone()[0]==raw
            with app.account_db(db,bwho) as c:
                try:c.execute("SELECT * FROM common.attempt").fetchall()
                except sqlite3.DatabaseError:pass
                else:raise AssertionError("Shared database authorizer failure")
            req(lan,"/api/start",{},403,cookie=bc,origin=False)
            req(lan,"/api/start",{},403,cookie=bc,extra={"Origin":"http://bad.example"})
            req(lan,"/api/dashboard",status=403,cookie=bc,extra={"Host":"bad.example"})
            req(lan,"/api/logout",{},cookie=bc)
            req(lan,"/api/dashboard",status=401,cookie=bc)
            req(local,"/api/dashboard",cookie=blo)
            req(local,"/api/dashboard",cookie=ac)
            with local.sessions.lock:local.sessions.tokens={k:(v[0],0) for k,v in local.sessions.tokens.items()}
            req(local,"/api/dashboard",status=401,cookie=ac)
            # Login throttle is account service-wide; unknown usernames use same KDF.
            bad={"username":"unknown-user","password":secrets.token_urlsafe(24)}
            for _ in range(5):req(lan,"/api/login",bad,401)
            req(lan,"/api/login",B,429)
            with lan.sessions.lock:lan.sessions.failures=[time.monotonic()-61]*5
            login(lan,B)
            # Activation throttling and explicit expiry.
            with local.activation.lock:local.activation.failures=[]
            for _ in range(5):req(local,"/api/account/setup",B,401)
            req(local,"/api/account/setup",B,429)
            fresh=app.make_server(db,0)
            try:assert fresh.activation.take_display_code() is None
            finally:fresh.server_close()
            print("PASS two accounts; legacy owner; local/LAN authentication; shared questions; cross-ID/result/submit/rate/grade/offline/export isolation; role and origin; independent sessions")
        finally:
            for s,t in zip(servers,ts):s.shutdown();s.server_close();t.join(timeout=3)
        # Migration of an already registered v0.4.1 account preserves verifier and takes sole admin role.
        legacy=Path(td)/"v041.sqlite3"
        with app.db_open(legacy) as c:
            c.executescript("CREATE TABLE local_account(singleton INTEGER PRIMARY KEY,username TEXT,salt BLOB,verifier BLOB,iterations INTEGER);")
            salt=secrets.token_bytes(32);v=auth.derive(A["password"],salt)
            c.execute("INSERT INTO local_account VALUES(1,?,?,?,?)",(A["username"],salt,v,auth.ITERATIONS))
        app.init_db(legacy);app.init_db(legacy)
        with app.db_open(legacy) as c:
            row=c.execute("SELECT username,salt,verifier,role FROM account").fetchone()
            assert tuple(row)==(A["username"],salt,v,"admin")
            assert c.execute("SELECT count(*) FROM account").fetchone()[0]==1
        print("PASS legacy account migration is additive and idempotent")
if __name__=="__main__":main()

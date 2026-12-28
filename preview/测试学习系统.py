"""HTTP integration tests. Uses temporary SQLite database only."""
import importlib.util, json, tempfile, threading, urllib.request, urllib.error
from pathlib import Path
import 测试鉴权 as test_auth
p=Path(__file__).resolve().parent/"学习系统.py"
spec=importlib.util.spec_from_file_location("learning_app",p)
app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app)
def run(db):
    s=app.make_server(db,0)
    # Join request workers before the synthetic SQLite files are removed on Windows.
    s.daemon_threads=False
    s.block_on_close=True
    t=threading.Thread(target=s.serve_forever,daemon=True)
    t.start()
    try:test_auth.bind(s,db)
    except BaseException:
        stop(s,t)
        raise
    return s,t,f"http://127.0.0.1:{s.server_port}"
def stop(s,t):
    s.shutdown()
    s.server_close()
    t.join()
def req(base,path,data=None,headers=None,expected=200,role="learner"):
    hs=test_auth.headers(base,data,headers,role)
    request=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=hs)
    # The import route may try two local PDF runtimes, each with a 12 s worker limit.
    timeout=30 if path=="/api/studio/inspect" else 5
    try:
        with test_auth.opener.open(request,timeout=timeout) as r:
            assert r.status==expected,(r.status,expected)
            if r.headers["Content-Type"].startswith("application/json"):return json.load(r)
            return r.read().decode("utf-8-sig")
    except urllib.error.HTTPError as e:
        if e.code!=expected:raise
        with e:return json.load(e)
def main():
    with tempfile.TemporaryDirectory(prefix="learning_test_") as tmp:
        db=Path(tmp)/"test.sqlite3";s,t,base=run(db)
        try:
            assert "学习训练营" in req(base,"/"); assert "showQuiz" in req(base,"/app.js")
            assert req(base,"/api/dashboard")["questions"]==30
            # Security: reject hostile Host / cross-origin mutation.
            req(base,"/api/dashboard",headers={"Host":"bad.example"},expected=403)
            req(base,"/api/start",{"course":"全部","mode":"practice"},headers={"Origin":"http://bad.example"},expected=403)
            d=req(base,"/api/start",{"course":"基础英语","mode":"exam","count":3,"minutes":2})
            assert d["deadline"] and all("answer" not in q and "explanation" not in q and "rubric" not in q for q in d["questions"])
            req(base,"/api/results/"+d["attempt_id"],expected=400)
            assert not req(base,"/api/export")["results"]
            ans={"eng-001":0,"eng-002":False,"eng-003":[1,0]}
            result=req(base,"/api/submit",{"attempt_id":d["attempt_id"],"answers":ans})
            assert result["score"]==20 and result["graded_points"]==30
            retry=req(base,"/api/submit",{"attempt_id":d["attempt_id"],"answers":{}})
            assert retry["duplicate"] and retry["score"]==20
            assert req(base,"/api/dashboard")["wrong"]==1
            review=req(base,"/api/start",{"course":"基础英语","mode":"review","count":3})
            assert [q["id"] for q in review["questions"]]==["eng-002"]
            short=req(base,"/api/start",{"course":"逻辑与表达","mode":"practice","count":2})
            shortres=req(base,"/api/submit",{"attempt_id":short["attempt_id"],"answers":{"logic-001":"我会复述并隔天复习。","logic-002":2}})
            assert shortres["pending"]==1 and shortres["score"]==10
            pending=req(base,"/api/export")["pending"];assert len(pending)==1 and pending[0]["response"]=="我会复述并隔天复习。"
            pkg={"schema_version":1,"batch_id":"test-grade","type":"reviews","records":[{"attempt_id":short["attempt_id"],"question_id":"logic-001","question_version":1,"score":9,"feedback":"表达清楚、方法明确。"}]}
            assert test_auth.grade(base,pkg)["count"]==1
            assert test_auth.grade(base,pkg)["duplicate"]
            assert req(base,"/api/results/"+short["attempt_id"])["score"]==19
            assert not req(base,"/api/export")["pending"]
            # New course, versioned immutable question, atomic rejection.
            q={"id":"test-new","version":1,"course":"新专业","chapter":"入门","skill":"示例","prompt":"示例题","source":"测试","explanation":"测试","difficulty":"专业","type":"boolean","points":10,"answer":True}
            batch={"schema_version":1,"batch_id":"test-newcourse","type":"questions","records":[q]}
            assert req(base,"/api/import",batch,role="content")["count"]==1
            assert req(base,"/api/import",batch,role="content")["duplicate"]
            assert any(x["name"]=="新专业" for x in req(base,"/api/dashboard")["courses"])
            malformed={"schema_version":1,"batch_id":"bad","type":"questions","records":[dict(q,id="new-partial"),dict(q,id="bad",answer="not bool")]}
            err=req(base,"/api/import",malformed,expected=400,role="content");assert err["status"]=="error" and err["count"]==0
            assert req(base,"/api/dashboard")["questions"]==31
            conflict={"schema_version":1,"batch_id":"test-conflict","type":"questions","records":[dict(q,prompt="不允许改写")]}
            req(base,"/api/import",conflict,expected=400,role="content")
            newv={"schema_version":1,"batch_id":"test-v2","type":"questions","records":[dict(q,version=2,prompt="新版本")]}
            assert req(base,"/api/import",newv,role="content")["count"]==1
            # Expired exams reject; adjust only the test DB clock.
            exam=req(base,"/api/start",{"course":"新专业","mode":"exam","count":1,"minutes":1})
            with app.db_open(test_auth.paths[db]) as c:c.execute("UPDATE attempt SET deadline=0 WHERE id=?",(exam["attempt_id"],))
            req(base,"/api/submit",{"attempt_id":exam["attempt_id"],"answers":{}},expected=400)
            assert len(req(base,"/api/export")["results"])==2
        finally:stop(s,t)
        s,t,base=run(db)
        try:
            d=req(base,"/api/dashboard");assert d["questions"]==31 and len(d["history"])==2
            assert req(base,"/api/results/"+short["attempt_id"])["score"]==19
            next_exam=req(base,"/api/start",{"course":"新专业","mode":"practice","count":1})
            assert next_exam["questions"][0]["version"]==2
        finally:stop(s,t)
    print("PASS: HTTP入口、内容无泄露、判分、批改、错题、导入回执、幂等、事务回滚、超时、重启持久化。")
if __name__=="__main__":main()

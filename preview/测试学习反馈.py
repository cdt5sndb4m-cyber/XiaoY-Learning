"""v0.2 migration, evidence, real FSRS and fallback; temporary DB only."""
import importlib.util,json,tempfile,threading,time,urllib.request,urllib.error
from pathlib import Path
import 测试鉴权 as test_auth
p=Path(__file__).resolve().parent/"学习系统.py"
spec=importlib.util.spec_from_file_location("learning_v02",p)
app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app)
def run(db):
    s=app.make_server(db,0);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    test_auth.bind(s,db)
    return s,t,f"http://127.0.0.1:{s.server_port}"
def stop(s,t):s.shutdown();s.server_close();t.join(timeout=2)
def req(base,path,data=None,status=200,role="learner"):
    r=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=test_auth.headers(base,data,role=role))
    try:
        with test_auth.opener.open(r,timeout=5) as res:
            assert res.status==status
            return json.load(res) if res.headers["Content-Type"].startswith("application/json") else res.read().decode("utf-8-sig")
    except urllib.error.HTTPError as e:
        if e.code!=status:raise
        return json.load(e)
def main():
    with tempfile.TemporaryDirectory(prefix="ylearn_v02_") as tmp:
        db=Path(tmp)/"legacy.sqlite3"
        # Construct v0.1 database before adding new tables. Preserve exact historical JSON.
        seed=json.loads((p.parent/"内容"/"示例题库.json").read_text(encoding="utf-8-sig"))
        q=app.validate_question(next(z for z in seed["records"] if z["id"]=="eng-001"))
        olditem=app.public_question(q)|{"response":1,"score":0,"status":"graded","feedback":q["explanation"],"expected":0,"source":q["source"],"review_date":"2026-12-27"}
        old=app.j(app.summarize({"attempt_id":"legacy-001","mode":"practice","course":"基础英语","submitted":1,"items":[olditem]}))
        # Rehearse a verified import into the designated private learner DB only.
        s,t,base=run(db)
        stop(s,t)
        with app.db_open(test_auth.paths[db]) as c:
            c.execute("INSERT INTO question VALUES(?,?,?)",(q["id"],q["version"],app.j(q)))
            c.execute("INSERT INTO attempt VALUES(?,?,?,?,?,?,?,?)",("legacy-001","practice","基础英语",1,None,app.j([q]),app.j({"eng-001":1}),old))
        s,t,base=run(db)
        try:
            home=req(base,"/")
            assert all(tag in home for tag in ('<h2>学习进展</h2>','id="progressSummary"','id="retentionView"','id="guideDesk"'))
            assert "ratingControls" in req(base,"/app.js")
            d=req(base,"/api/dashboard")["learning"]
            assert d["answered"]==1 and d["graded"]==1 and d["correct"]==0 and d["current_wrong"]==1 and d["unrated_wrong"]==1
            assert d["recovered"]==0 and d["due"]==0
            assert "完成首次真实作答" in d["milestones"]
            with app.db_open(test_auth.paths[db]) as c:assert c.execute("SELECT result FROM attempt WHERE id='legacy-001'").fetchone()[0]==old
            adaptive=req(base,"/api/start",{"course":"基础英语","mode":"adaptive","count":5})
            assert [x["id"] for x in adaptive["questions"]]==["eng-001"] and "answer" not in adaptive["questions"][0]
            a=req(base,"/api/start",{"course":"基础英语","mode":"exam","count":1,"minutes":2})
            assert "rubric" not in a["questions"][0] and "answer" not in a["questions"][0]
            p1={"attempt_id":a["attempt_id"],"answers":{"eng-001":0}}
            r=req(base,"/api/submit",p1)
            assert r["score"]==10 and r["items"][0]["recovered"]
            assert req(base,"/api/submit",p1)["duplicate"]
            d=req(base,"/api/dashboard")["learning"]
            assert d["answered"]==1 and d["correct"]==1 and d["recovered"]==1 and d["current_wrong"]==0
            assert d["unrated_wrong"]==0 and "已经把曾经的错题重新答对" in d["milestones"]
            assert any(c["name"]=="基础英语" and c["correct"]==1 for c in d["courses"])
            good={"attempt_id":a["attempt_id"],"question_id":"eng-001","version":1,"rating":3}
            if app.learning.available():
                assert r["scheduler"]=="fsrs-6.3.4" and r["items"][0]["rating_choices"]==[1,2,3,4]
                rate=req(base,"/api/rate",good);assert rate["due_at"]>time.time() and not rate["duplicate"]
                assert req(base,"/api/rate",good)["duplicate"]
                req(base,"/api/rate",dict(good,rating=4),status=400)
                req(base,"/api/rate",dict(good,attempt_id="legacy-001",rating=1),status=400)
                assert req(base,"/api/results/"+a["attempt_id"])["items"][0]["rating"]==3
                assert req(base,"/api/dashboard")["learning"]["next_due"]==rate["due_at"]
                # New incorrect response overrides positive latest evidence, but not old result or schedule until rated.
                wrong_attempt=req(base,"/api/start",{"course":"基础英语","mode":"practice","count":1})
                wrong=req(base,"/api/submit",{"attempt_id":wrong_attempt["attempt_id"],"answers":{"eng-001":2}})
                assert wrong["items"][0]["rating_choices"]==[1]
                d=req(base,"/api/dashboard")["learning"];assert d["correct"]==0 and d["recovered"]==0 and d["unrated_wrong"]==1
                urgent=req(base,"/api/start",{"mode":"adaptive","course":"基础英语","count":1})
                assert urgent["questions"][0]["id"]=="eng-001"
                req(base,"/api/rate",dict(good,attempt_id=wrong_attempt["attempt_id"],rating=3),status=400)
                again=req(base,"/api/rate",dict(good,attempt_id=wrong_attempt["attempt_id"],rating=1))
                assert again["due_at"]>time.time()
                # Simulate a due card in TEST DB only; no wait.
                with app.db_open(test_auth.paths[db]) as c:c.execute("UPDATE review_card SET due_at=0 WHERE question_id='eng-001' AND version=1")
                assert req(base,"/api/dashboard")["learning"]["due"]==1
                assert req(base,"/api/start",{"mode":"adaptive","count":1})["questions"][0]["id"]=="eng-001"
                assert len(req(base,"/api/export")["review_ratings"])==2
            else:
                assert r["scheduler"]=="unavailable" and not r["items"][0]["rating_choices"]
                req(base,"/api/rate",good,status=400)
            # Empty answer is not learning evidence or eligible for FSRS, even if exam counts it in the grade.
            before=req(base,"/api/dashboard")["learning"]
            empty=req(base,"/api/start",{"course":"基础数学","mode":"practice","count":1})
            er=req(base,"/api/submit",{"attempt_id":empty["attempt_id"],"answers":{}})
            assert not er["items"][0]["rating_choices"]
            after=req(base,"/api/dashboard")["learning"];assert before["answered"]==after["answered"] and before["current_wrong"]==after["current_wrong"]
            pending=req(base,"/api/start",{"course":"逻辑与表达","mode":"practice","count":1})
            pr=req(base,"/api/submit",{"attempt_id":pending["attempt_id"],"answers":{"logic-001":"我会复述。"}})
            assert pr["pending"]==1 and not pr["items"][0]["rating_choices"]
            req(base,"/api/rate",{"attempt_id":pending["attempt_id"],"question_id":"logic-001","version":1,"rating":3},status=400)
            # Verify fallback without changing project dependencies.
            scheduler=app.learning.SCHEDULER;app.learning.SCHEDULER=None
            try:
                assert req(base,"/api/dashboard")["learning"]["scheduler"]=="unavailable"
                req(base,"/api/rate",good,status=400)
            finally:app.learning.SCHEDULER=scheduler
        finally:stop(s,t)
        s,t,base=run(db)
        try:
            with app.db_open(test_auth.paths[db]) as c:
                assert c.execute("SELECT result FROM attempt WHERE id='legacy-001'").fetchone()[0]==old
            assert req(base,"/api/results/"+a["attempt_id"])["score"]==10
            assert req(base,"/api/dashboard")["learning"]["answered"]==2
            if app.learning.available():assert len(req(base,"/api/export")["review_ratings"])==2
            # A new question version has no inherited mastery/rating. Historical scores remain unchanged.
            recent=req(base,"/api/start",{"course":"基础英语","mode":"practice","count":1})
            req(base,"/api/submit",{"attempt_id":recent["attempt_id"],"answers":{"eng-001":0}})
            updated=dict(q,version=2,prompt="新版本测试题")
            req(base,"/api/import",{"schema_version":1,"batch_id":"v2-test","type":"questions","records":[updated]},role="content")
            req(base,"/api/rate",{"attempt_id":recent["attempt_id"],"question_id":"eng-001","version":1,"rating":3},status=400)
            d=req(base,"/api/dashboard")["learning"]
            assert d["answered"]==1 and d["correct"]==0
            assert req(base,"/api/results/"+a["attempt_id"])["score"]==10
        finally:stop(s,t)
    print("PASS: 合成旧记录归入独立学员库、旧记录逐字节保留、真实答题证据、纠错进步、答题重试和重启、空答/待批改无虚构进度、禁用依赖时明确降级。")
    print("FSRS 6.3.4 评价与到期队列", "PASS" if app.learning.available() else "SKIP 缺少锁定依赖，仅验证降级")
if __name__=="__main__":main()

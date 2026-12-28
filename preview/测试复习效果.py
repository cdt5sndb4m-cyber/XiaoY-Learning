"""Use real private accounts and synthetic dates. No changes to the user's study data."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import tempfile,json,time,secrets
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop
from 测试知识点 import practice
from 测试换题 import correct


def move(db,paper,when,started=None):
    with app.db_open(actors.paths[db]) as c:
        aid=paper["attempt_id"]
        stored=json.loads(c.execute("SELECT result FROM attempt WHERE id=?",(aid,)).fetchone()[0])
        stored.update(submitted=int(when),submitted_at_ns=int(when)*10**9)
        c.execute("UPDATE attempt SET result=?,started=? WHERE id=?",
                  (app.j(stored),int(when)-1 if started is None else started,aid))


def rate(db,b,r,at,due):
    q=r["items"][0]
    req(b,"/api/rate",dict(attempt_id=r["attempt_id"],question_id=q["id"],version=q["version"],rating=3))
    with app.db_open(actors.paths[db]) as c:
        c.execute("UPDATE review_event SET rated_at=?,due_at=? WHERE attempt_id=?",(at,due,r["attempt_id"]))
        c.execute("UPDATE review_card SET last_rated_at=?,due_at=? WHERE question_id=?",(at,due,q["id"]))


def seed(db,b):
    now=int(time.time())
    card=correct(b,"方格实验")
    source=card["source"]
    with app.db_open(actors.paths[db]) as c:
        papers=app.learning.all_results(c)
    for i,p in enumerate(papers):move(db,p,now-(9-i)*86400)
    a=req(b,"/api/skills/apply",app.application.command(card))
    check=req(b,"/api/submit",dict(attempt_id=a["attempt_id"],answers={a["questions"][0]["id"]:1}))
    move(db,check,now-7*86400)
    rate(db,b,papers[1],now-8*86400+10,now-6*86400)
    rate(db,b,check,now-7*86400+10,now-3*86400)
    result=practice(b,"方格实验",[0])
    move(db,result,now-5*86400)
    rate(db,b,result,now-5*86400+20,now+2*86400)
    past=practice(b,"基础数学",[1])
    move(db,past,now-6*86400)
    rate(db,b,past,now-6*86400+5,now-2*86400)
    miss=practice(b,"基础数学",[0])
    move(db,miss,now-86400)
    return source,check


def pure():
    anchor=dict(id="x",version=1,points=2,status="graded",response=False,score=2)
    def event(t,aid,**values):
        return dict(attempt_id=aid,submitted=t,mode="practice"),anchor|values
    events=[dict(attempt_id="a",rated_at=101,due_at=200,rating=4)]
    def run_seq(items,start=200):
        return app.retention.cycles([event(100,"a")]+items,events,{"b":start,"c":205},400)[-1]
    assert run_seq([event(200,"b")])["status"]=="correct"
    assert run_seq([event(199,"b")])["status"]=="due"
    assert run_seq([event(201,"b")],199)["status"]=="early"
    assert run_seq([event(205,"b",response=[]),event(210,"c",score=0)])["status"]=="wrong"
    assert run_seq([event(201,"b",score=None,status="pending"),event(210,"c")])["status"]=="pending"
    assert run_seq([event(201,"b"),event(201,"c")])["status"]=="tied"
    a,q=event(201,"b")
    assert run_seq([(a|{"mode":"offline"},q)])["status"]=="offline"
    events.append(dict(attempt_id="b",rated_at=180,due_at=300,rating=3))
    assert run_seq([event(175,"b"),event(250,"c")])["status"]=="replaced"


def main():
    pure()
    with tempfile.TemporaryDirectory(prefix="xiaoy-retention-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3";s,t,b=run(db)
        def report():return req(b,"/api/retention")
        def items():return report()["rows"]
        def options():return req(b,"/api/guide/options")
        def begin(command,expected=200):return req(b,"/api/guide/start",command,expected=expected)
        try:
            assert not items()
            for role in ("content","teacher","super"):
                req(b,"/api/retention",expected=403,role=role)
                req(b,"/api/guide/options",expected=403,role=role)
                for path in ("guide/start","guide/reflect","retention/start"):req(b,"/api/"+path,{},expected=403,role=role)
            if app.learning.available():
                src,check=seed(db,b)
                rows=items()
                assert len(rows)==3
                due=rows[0];assert due["status"]=="due" and due["plan_id"]==check["attempt_id"]
                assert due["timeline"]["correction"]["attempt_id"]==src["attempt_id"]
                assert due["timeline"]["application"]["status"]=="passed"
                assert next(x for x in rows if x["status"]=="waiting")["periods"][1]["status"]=="correct"
                math=next(x for x in rows if x["course"]=="基础数学")
                assert math["periods"][0]["status"]=="wrong" and math["periods"][0]["gap"]>=86400
                practice(b,"基础数学",[1])
                assert next(x for x in items() if x["course"]=="基础数学")["periods"][0]["status"]=="wrong"
                action={k:due[k] for k in ("plan_id","version","question_id","due_at")}|{"attempt_id":due["latest"]["attempt_id"]}
                path="/api/retention/start"
                req(b,path,action|{"version":True},expected=400)
                req(b,path,action|{"due_at":action["due_at"]+5},expected=409)
                with ThreadPoolExecutor(2) as pool:
                    duo=list(pool.map(lambda _:req(b,path,action),range(2)))
                assert duo[0]["attempt_id"]==duo[1]["attempt_id"] and duo[0]["reused"]!=duo[1]["reused"]
                assert duo[0]["questions"][0]["id"]==due["question_id"] and "answer" not in duo[0]["questions"][0]
                assert items()[0]["resume"]
                done=req(b,"/api/submit",dict(attempt_id=duo[0]["attempt_id"],answers={due["question_id"]:1}))
                assert done["reviews"][0]["gap"]>=86400 and done["reviews"][0]["status"]=="correct"
                req(b,path,action,expected=409)
                assert all(row["status"]!="due" for row in items())
            else:print("未安装调度器，跳过实卡。")
            # A real graded answer changes the next step. A self-report never does.
            def essay_action():
                return next(x["action"] for x in options() if x["action"]["question_id"]=="logic-001")
            essay=dict(action=essay_action(),mentor="指导老师",task="列出依据",criterion="区分理由和结论")
            essay_id=begin(essay)["attempt_id"]
            self_rating=dict(attempt_id=essay_id,revision=0,support="看过提示",focus="能独立讲清",detail="我用自己的话说了一遍")
            req(b,"/api/guide/reflect",self_rating,expected=400)
            pending=req(b,"/api/submit",dict(attempt_id=essay_id,answers={"logic-001":"合成简答"}))
            assert pending["pending"]==1
            req(b,"/api/guide/reflect",self_rating|{"support":"不明"},expected=400)
            assert req(b,"/api/guide/reflect",self_rating)["support"]=="看过提示"
            assert essay_action()["step"]=="wait"
            begin(essay|{"action":essay_action()},409)
            actors.grade(b,{"schema_version":1,"batch_id":secrets.token_hex(12),"type":"reviews","records":[{
                "attempt_id":essay_id,"question_id":"logic-001","question_version":1,"score":3,"feedback":"再举一个反例"}]})
            graded=req(b,"/api/results/"+essay_id)
            assert graded["items"][0]["feedback"]=="再举一个反例" and graded["score"]==3
            assert essay_action()["step"]=="correct" and graded["guide"]["reflection"]["focus"]=="能独立讲清"
            start=next(x for x in options() if x["action"]["question_id"]=="eng-001")
            assert "prompt" not in start
            command=dict(action=start["action"],mentor="Dot",task="先口述再写下理由",criterion="能说清字母大小写对应关系")
            begin(command|{"mentor":"other"},400)
            begin(command|{"action":start["action"]|{"target_id":"eng-002"}},409)
            a=begin(command)
            assert begin(command)["attempt_id"]==a["attempt_id"]
            begin(command|{"task":"覆盖旧任务"},409)
            save=dict(attempt_id=a["attempt_id"],revision=0,position=0,answers={"eng-001":1},reasoning="我把顺序和大小写混了")
            assert req(b,"/api/draft/save",save)["revision"]==1
            req(b,"/api/draft/save",save|{"reasoning":"过期冲突"},expected=409)
            assert req(b,"/api/draft/open",dict(attempt_id=a["attempt_id"]))["guide"]["reasoning"]==save["reasoning"]
            r=req(b,"/api/submit",dict(attempt_id=a["attempt_id"],revision=1,answers=save["answers"]))
            assert r["guide"]["reasoning"]==save["reasoning"]
            note=dict(attempt_id=a["attempt_id"],revision=0,focus="概念没分清",detail="小写和大写的对应")
            assert req(b,"/api/guide/reflect",note)["revision"]==1
            assert req(b,"/api/guide/reflect",note)["support"]=="未记录"
            req(b,"/api/guide/reflect",note|{"detail":"冲突"},expected=409)
            req(b,"/api/guide/reflect",note|{"support":"独立完成"},expected=409)
            assert req(b,"/api/guide/reflect",note|{"revision":1,"support":"独立完成"})["revision"]==2
            r=req(b,"/api/results/"+a["attempt_id"])
            assert r["guide"]["reflection"]["detail"]==note["detail"] and r["score"]==0
            begin(command,409)
            action=next(x["action"] for x in options() if x["action"]["question_id"]=="eng-001")
            assert action["step"]=="correct"
            guided=begin(command|{"mentor":"指导老师","action":action})
            fixed=req(b,"/api/submit",dict(attempt_id=guided["attempt_id"],answers={"eng-001":0}))
            assert fixed["origin"]["response"]==1 and fixed["guide"]["mentor"]=="指导老师"
            assert report()["dashboard"]["guide"]["outcome"]["status"]=="correct"
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer=dict(username="mentor_peer",password=secrets.token_urlsafe(20))
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            req(b,"/api/guide/reflect",note,expected=400,role="peer")
            assert not req(b,"/api/retention",role="peer")["rows"]
            assert req(b,"/api/dashboard",role="peer")["guide"] is None
            req(b,"/api/guide/start",command|{"action":action},expected=409,role="peer")
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:stop(s,t)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        s,t,b=run(copy)
        try:
            assert req(b,"/api/results/"+r["attempt_id"])["guide"]==r["guide"]
            assert report()["dashboard"]["guide"]["outcome"]["status"]=="correct"
        finally:stop(s,t)
    print("PASS 到期边界、首答、重排、离线、空答待批、跨日、指导任务与思路、自评、老师实批、并发、权限和恢复。")


if __name__=="__main__":main()

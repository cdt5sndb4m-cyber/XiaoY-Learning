"""Single-question retries from actual weekly evidence. Only synthetic local learners."""
import json
import secrets
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop


def select(sheet,qid,version=1):
    row=next(x for x in sheet["evidence"] if (x["question_id"],x["version"])==(qid,version))
    return dict(offset=sheet["offset"],start=sheet["start"],attempt_id=row["attempt_id"],
                question_id=qid,version=version,target_version=row["target"]["version"],latest=row["target"]["latest"])


def earlier_week():
    # Historical results do not change merely because a later week has an answer.
    monday=int(app.weekly.datetime(2026,12,21,tzinfo=app.weekly.ZONE).timestamp())
    def result(qid,when,score,aid,version=1):
        return dict(attempt_id=aid,submitted=when,items=[dict(id=qid,version=version,course="模拟",
            skill="复练",prompt=qid,points=1,score=score,status="pending" if score is None else "graded",response=False)])
    ids=("correct","pending","tied","wrong","retired","changed")
    results=[result(k,monday-1,0,"old-"+k) for k in ids]
    results+=[result("correct",monday,1,"a"),result("pending",monday,None,"b"),
              result("tied",monday,1,"c"),result("tied",monday,0,"d"),result("wrong",monday,0,"e")]
    qs=[dict(id=k,version=2 if k=="changed" else 1) for k in ids if k!="retired"]
    sheet=app.weekly.targets(app.weekly.report(results,qs,1,monday+1),results,qs,{})
    assert sheet["counts"]["wrong"]==len(ids)
    states={x["question_id"]:x["target"]["state"] for x in sheet["evidence"]}
    assert states==dict(correct="correct",pending="pending",tied="tied",wrong="wrong",retired="retired",changed="fresh")


def main():
    earlier_week()
    with tempfile.TemporaryDirectory(prefix="xiaoy-retry-") as tmp:
        db=Path(tmp)/"preview.sqlite3"
        server,thread,b=run(db)
        def week():return req(b,"/api/weekly",{"offset":0})
        def retry(p,status=200,role="learner"):return req(b,"/api/weekly/retry",p,expected=status,role=role)
        def start(course,n=1,mode="practice"):return req(b,"/api/start",{"course":course,"count":n,"mode":mode})
        def submit(p,answers):
            return req(b,"/api/submit",{"attempt_id":p["attempt_id"],"revision":p.get("revision",0),"answers":answers})
        def grade(r,n):
            actors.grade(b,{"schema_version":1,"batch_id":secrets.token_hex(12),"type":"reviews","records":[{
                "attempt_id":r["attempt_id"],"question_id":"logic-001","question_version":1,"score":n,"feedback":"合成批改"}]})
        try:
            source=submit(start("基础英语",3),{"eng-001":1,"eng-002":False,"eng-003":[0]})
            multi=start("基础英语",2)
            req(b,"/api/draft/save",dict(attempt_id=multi["attempt_id"],revision=0,position=1,answers={"eng-001":0}))
            exam=start("基础英语",1,"exam")
            sheet=week()
            chosen=select(sheet,"eng-002")
            for role in ("teacher","content","super"):retry(chosen,403,role)
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer={"username":"new_peer","password":secrets.token_urlsafe(20)}
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            retry(chosen,409,"peer")
            for bad in ({"version":True},{"target_version":True},{"offset":False},{"hint":"伪造题目"}):
                retry(chosen|bad,400)
            for bad in ({"latest":"stale"},{"target_version":2},{"version":2},{"start":"2000-01-01"},{"question_id":"math-001"}):
                retry(chosen|bad,409)
            assert len(req(b,"/api/dashboard")["drafts"])==1
            with ThreadPoolExecutor(2) as pool:
                pair=list(pool.map(retry,[chosen,chosen]))
            paper=pair[0]
            assert {p["reused"] for p in pair}=={True,False} and paper["attempt_id"]==pair[1]["attempt_id"]
            assert paper["attempt_id"] not in (exam["attempt_id"],multi["attempt_id"])
            assert [q["id"] for q in paper["questions"]]==["eng-002"] and paper["mode"]=="review"
            assert not set(paper["questions"][0])&{"rubric","explanation","expected","answer","response"}
            assert "origin" not in paper and "answers" not in next(x for x in pair if not x["reused"])
            assert req(b,"/api/dashboard")["attempt_count"]==1
            rid={"attempt_id":paper["attempt_id"]}
            req(b,"/api/draft/save",rid|{"revision":0,"position":0,"answers":{"eng-002":False}})
            assert next(x for x in week()["evidence"] if x["question_id"]=="eng-002")["target"]["resume"]
            assert retry(chosen)["answers"]=={"eng-002":False}
            opened=req(b,"/api/draft/open",{"attempt_id":multi["attempt_id"]})
            assert opened["position"]==1 and opened["answers"]["eng-001"]==0
            resume=retry(chosen)
            fixed=submit(resume,{"eng-002":True})
            assert fixed["origin"]["attempt_id"]==source["attempt_id"] and fixed["origin"]["response"] is False
            assert fixed["items"][0]["recovered"] and submit(resume,{"eng-002":True})["duplicate"]
            assert week()["counts"]["recovered"]==1 and week()["submitted"]==2
            retry(chosen,409)
            # A direct single-question draft is reusable. Discarding one never deletes its source.
            existing=start("基础英语")
            reused=retry(select(week(),"eng-001"))
            assert reused["attempt_id"]==existing["attempt_id"] and reused["reused"]
            req(b,"/api/draft/discard",dict(attempt_id=reused["attempt_id"],revision=0))
            assert req(b,"/api/results/"+source["attempt_id"])["score"]==0
            # A stale selection cannot silently start the changed edition.
            stale=select(week(),"eng-003")
            with app.db_open(db) as c:old=next(q for q in app.latest(c) if q["id"]=="eng-003")
            req(b,"/api/import",{"schema_version":1,"type":"questions","batch_id":"new-item",
              "records":[dict(old,version=2,prompt="合成新版多选题")]},role="content")
            retry(stale,409)
            newer=select(week(),"eng-003")
            assert newer["target_version"]==2
            edited=retry(newer)
            assert edited["mode"]=="practice" and edited["questions"][0]["version"]==2
            new_result=submit(edited,{"eng-003":[0,1]})
            assert "response" not in new_result["origin"] and not new_result["items"][0]["recovered"]
            assert week()["counts"]["recovered"]==1
            retry(newer,409)
            # A later valid pending answer blocks the prior low mark until graded.
            essay=submit(start("逻辑与表达"),{"logic-001":"第一次简答"})
            assert "target" not in next(x for x in week()["evidence"] if x["question_id"]=="logic-001")
            grade(essay,3)
            action=select(week(),"logic-001")
            pending=submit(retry(action),{"logic-001":"第二次简答"})
            assert pending["pending"]==1 and pending["origin"]["score"]==3
            retry(action,409)
            grade(pending,10)
            graded=req(b,"/api/results/"+pending["attempt_id"])
            assert graded["pending"]==0 and graded["items"][0]["recovered"]
            empty=submit(retry(select(week(),"eng-001")),{})
            assert not empty["items"][0]["recovered"]
            assert week()["counts"]["recovered"]==2 and select(week(),"eng-001")["attempt_id"]==source["attempt_id"]
            # Earlier weeks keep their historical counts while the new week records recovery.
            original=submit(start("基础数学"),{"math-001":0})
            with app.db_open(actors.paths[db]) as c:
                row=c.execute("SELECT result FROM attempt WHERE id=?",(original["attempt_id"],)).fetchone()
                old=json.loads(row[0]);old["submitted"]-=7*86400;old["submitted_at_ns"]-=7*86400*10**9
                c.execute("UPDATE attempt SET result=? WHERE id=?",(app.j(old),original["attempt_id"]))
            last=req(b,"/api/weekly",{"offset":1})
            previous=select(last,"math-001")
            submit(retry(previous),{"math-001":1})
            retry(previous,409)
            last=req(b,"/api/weekly",{"offset":1})
            assert last["counts"]["wrong"]==1 and last["evidence"][0]["target"]["state"]=="correct"
            assert week()["counts"]["recovered"]==3
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:stop(server,thread)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        server,thread,b=run(copy)
        try:
            assert req(b,"/api/results/"+fixed["attempt_id"])["origin"]==fixed["origin"]
            assert req(b,"/api/results/"+graded["attempt_id"])["origin"]["response"]=="第一次简答"
            assert req(b,"/api/results/"+new_result["attempt_id"])["origin"]["version"]==1
        finally:stop(server,thread)
    print("PASS 选题定位、跨周与跨版、双端共用草稿、隔离、空答与待批、重复交卷和恢复后的订正对照。")


if __name__=="__main__":main()

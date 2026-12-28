"""Weekly focus against isolated accounts, live HTTP and scored attempts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
from datetime import datetime
import secrets
import 测试鉴权 as actors
from 测试隔天再讲 import SAVE,ANSWER
from 测试复习效果 import move
from 测试学习系统 import app,req,run,stop
from 测试再讲验证 import seed_trial,load,START,command,topic,fixtures,DAY,CHECK
from 测试分步提示 import save,finish,reveal

WRITE="/api/weekly/focus"
BEGIN=WRITE+"/start"
TASK="先圈出要数的对象，再逐格判断。"
RULE="写出为什么两个半格不能直接合并。"


def seed(db,b):
    aid=seed_trial(b)
    with app.db_open(actors.paths[db]) as c:
        c.execute("UPDATE guide_recall SET outcome=?,detail=?,correction=? WHERE attempt_id=?",
                  ("条件和理由都讲清了","能复述两种不同的数法。","下次换个场景再试。",aid))
    p=req(b,START,command(load(b,aid)))
    save(b,p,0,0,"我把两个半格加成了一个整格。")
    assert finish(b,p,1,0)["score"]==0
    return p["attempt_id"]


def week(b,n=0):
    return req(b,"/api/weekly",dict(offset=n))


def choose(w,index=0):
    data=w["priority"]
    item=data["items"][index]
    return dict(source_id=item["source_id"],kind=item["kind"],offset=w["offset"],start=w["start"],
                due=data["due"],mentor="Dot",task=TASK,criterion=RULE)


def example(b,course,value,hint=False):
    aid=topic(b,course)
    p=req(b,START,command(load(b,aid)))
    if hint:
        save(b,p,0,1,"我先试试乙。")
        reveal(b,p,1)
        save(b,p,2,value,"")
    finish(b,p,3 if hint else 0,value)
    return p


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-focus-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        real=app.now
        try:
            assert not week(b)["priority"]["items"]
            tid=seed(db,b)
            qs=fixtures(b)
            hinted=example(b,"独立",0,True)["attempt_id"]
            reason=example(b,"旧版",0)
            example(b,"先练",1)
            example(b,"空答",None)
            essay=example(b,"简答","我的说明")
            w=week(b)
            d=w["priority"]
            assert d["graded"]==4 and d["excluded"]=={"blank":1,"pending":1},d
            assert [x["kind"] for x in d["items"]]==["gap","wrong","help","reason"]
            assert d["items"][2]["reasons"]==["help","reason"] and d["items"][2]["before"]["hinted"]
            assert CHECK["correction"] not in app.j(d) and "半格加成" not in app.j(d)
            p=choose(w)
            assert p["source_id"]==tid
            for role in ("content","teacher","super"):
                for api,fields in ((WRITE,p),(BEGIN,{"id":"fake"}),("/api/weekly",{"offset":0})):
                    req(b,api,fields,role=role,expected=403)
            for bad in (dict(score=1),dict(mentor="教师"),dict(criterion=" "),dict(task=[]),dict(offset=False)):
                req(b,WRITE,p|bad,expected=400)
            for bad in (dict(source_id="fake"),dict(start="yesterday"),dict(due="never"),dict(kind="reason")):
                req(b,WRITE,p|bad,expected=409)
            req(b,"/api/guide/reflect",dict(attempt_id=reason["attempt_id"],revision=0,focus="步骤卡住",
                                            support="看过提示",detail=""))
            req(b,WRITE,choose(w,3),expected=409)
            assert next(x for x in week(b)["priority"]["items"] if x["source_id"]==reason["attempt_id"])["kind"]=="help"
            old=req(b,WRITE,p)
            req(b,WRITE,p,expected=409)
            req(b,WRITE,dict(cancel=old["id"]))
            key=req(b,WRITE,p)
            req(b,BEGIN,old,expected=409)
            req(b,WRITE,dict(cancel=old["id"]),expected=409)
            assert req(b,"/api/dashboard")["focus"]["task"]==TASK
            before=req(b,"/api/dashboard")["attempt_count"]
            app.now=lambda:real()+8*DAY
            later=week(b)
            assert not later["distinct"] and later["priority"]["active"]["state"]=="retell"
            assert TASK not in app.j(later["priority"])
            req(b,BEGIN,key,expected=409)
            app.now=real
            invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
            peer=dict(username="focus_peer",password=secrets.token_urlsafe(18))
            req(b,"/api/account/setup",peer|dict(activation=invite["activation"]),role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            req(b,BEGIN,key,role="peer",expected=409)
            req(b,WRITE,p,role="peer",expected=409)
            assert req(b,"/api/dashboard",role="peer")["focus"] is None
            a=req(b,BEGIN,key)
            req(b,WRITE,dict(cancel=key["id"]),expected=409)
            req(b,"/api/draft/discard",dict(attempt_id=a["attempt_id"],revision=0))
            assert req(b,"/api/dashboard")["focus"]["state"]=="planned"
            with ThreadPoolExecutor(max_workers=2) as pool:
                a,z=pool.map(lambda _:req(b,BEGIN,key),range(2))
            rid=a["attempt_id"]
            assert rid==z["attempt_id"] and a["reused"]!=z["reused"]
            assert a["guide"]["step"]=="focus" and a["guide"]["source_id"]==tid
            assert not {"answer","rubric","explanation"}&set(a["questions"][0])
            save(b,a,0,1,"按整格逐个判断。")
            assert req(b,BEGIN,key)["guide"]["reasoning"]=="按整格逐个判断。"
            assert req(b,"/api/dashboard")["attempt_count"]==before
            r=finish(b,a,1,1)
            assert r["score"]==1 and finish(b,a,1,1)["duplicate"]
            req(b,BEGIN,key,expected=409)
            req(b,WRITE,p,expected=409)
            assert req(b,"/api/dashboard")["focus"] is None
            req(b,"/api/guide/check",dict(attempt_id=rid,revision=0,reviewer="指导老师",verdict="能独立做到",
                                          note="能解释数格子的规则。",next_task="下次换种形状。"))
            sheet=week(b)["priority"]
            pair=sheet["plans"][0]
            assert pair["before"]["score"]==0 and pair["after"]["score"]==1 and pair["ordered"]
            assert pair["after"]["reason"] and pair["after"]["reviewer"]=="指导老师"
            assert sheet["graded"]==4 and all(x["source_id"]!=tid for x in sheet["items"])
            proof=req(b,"/api/guide/compare",dict(attempt_id=rid))
            assert proof["before"]["attempt_id"]==tid and proof["practice"]["attempt_id"]==rid
            assert TASK not in app.j(req(b,"/api/export"))
            w=week(b)
            plan=req(b,WRITE,choose(w,next(i for i,x in enumerate(w["priority"]["items"]) if x["source_id"]==reason["attempt_id"])))
            original=next(q for q in qs if q["id"]==reason["questions"][0]["id"])
            req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="focus-new",
                                     records=[original|dict(version=2,prompt="新版题目")]),role="content")
            req(b,BEGIN,plan,expected=409)
            assert week(b)["priority"]["active"]["state"]=="archived"
            req(b,WRITE,dict(cancel=plan["id"]))
            actors.grade(b,dict(schema_version=1,type="reviews",batch_id="focus-graded",records=[dict(
                attempt_id=essay["attempt_id"],question_id=essay["questions"][0]["id"],question_version=1,
                score=2,feedback="说出了依据。")]))
            w=week(b)
            assert "pending" not in w["priority"]["excluded"]
            assert any(x["source_id"]==essay["attempt_id"] for x in w["priority"]["items"])
            key=req(b,WRITE,choose(w,next(i for i,x in enumerate(w["priority"]["items"]) if x["source_id"]==hinted)))
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:
            app.now=real
            stop(s,t)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        s,t,b=run(copy)
        try:
            d=week(b)["priority"]
            assert d["plans"]==[pair] and d["active"]["id"]==key["id"]
            # Next week, the retell comes first. No current-week data is needed to resume.
            monday=int(datetime.fromisoformat(d["due"]).replace(tzinfo=app.weekly.ZONE).timestamp())
            moment=monday+DAY+1800
            app.now=lambda:moment
            old=week(b,1)["priority"]
            assert old["active"]["state"]=="retell" and "before" not in old["active"]
            origin=old["active"]["origin"]
            req(b,SAVE,dict(attempt_id=origin,round=2,revision=1,action="submit")|ANSWER)
            active=week(b)["priority"]["active"]
            assert active["scheduled"] and active["state"]=="planned" and active["source_id"]==hinted
            paper=req(b,BEGIN,key)
            assert paper["guide"]["source_id"]==hinted
            finish(b,paper,0,None)
            move(copy,paper,moment+1,started=moment)
            w=week(b,1)
            assert w["priority"]["plans"][0]["after"]["status"]=="blank"
            pos=next(i for i,x in enumerate(w["priority"]["items"]) if x["source_id"]==hinted)
            replacement=req(b,WRITE,choose(w,pos))
            paper=req(b,BEGIN,replacement)
            save(b,paper,0,0,"先判断给出的条件。")
            finish(b,paper,1,0)
            move(copy,paper,moment+2,started=moment)
            for offset in (0,1):
                d=week(b,offset)["priority"]
                latest=d["plans"][0]
                assert latest["source_id"]==hinted and latest["ordered"] and latest["before"]["hinted"]
                assert latest["after"]["status"]=="correct" and latest["after"]["reason"] and not latest["after"]["hinted"]
                assert not any(x["source_id"]==hinted for x in d["items"])
        finally:
            app.now=real
            stop(s,t)
    print("PASS 周报首答分流、证据去重、跨周再讲、复练对照、并发与恢复。")


if __name__=="__main__":main()

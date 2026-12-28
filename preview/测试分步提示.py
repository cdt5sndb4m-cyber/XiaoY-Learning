"""Synthetic, loopback-only tests of optional one-step cues and the original attempt."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import tempfile
import time
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop
from 测试指导对照 import start,report
from 测试复习效果 import move,rate

HINT="/api/guide/hint"
FIRST="我先把纸片碰到的格子都算上。"
FINAL="我改成逐格判断，露出一角的格子还没有被完全覆盖。"


def save(b,p,rev,answer,thought,expected=200):
    return req(b,"/api/draft/save",dict(attempt_id=p["attempt_id"],revision=rev,position=0,
        answers={p["questions"][0]["id"]:answer},reasoning=thought),expected=expected)


def finish(b,p,rev,answer,expected=200):
    return req(b,"/api/submit",dict(attempt_id=p["attempt_id"],revision=rev,
        answers={p["questions"][0]["id"]:answer}),expected=expected)


def reveal(b,p,rev,expected=200,role="learner"):
    return req(b,HINT,dict(attempt_id=p["attempt_id"],revision=rev),expected=expected,role=role)


def seed(b):
    p=start(b,"方格实验","diagnose")
    fixed=finish(b,p,0,1)
    assert fixed["score"]==0
    return start(b,"方格实验","correct","指导老师","先说你用哪个条件判断，再做选择。")


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-cue-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:
            p=seed(b)
            aid=p["attempt_id"]
            assert not p["guide"]["hint"] and "纸片的边缘" not in app.j(p)
            reveal(b,p,0,400)
            reveal(b,p,False,400)
            req(b,HINT,dict(attempt_id=aid,revision=0,answers={}),expected=400)
            for role in ("teacher","content","super"):reveal(b,p,0,403,role)
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer=dict(username="cue_peer",password=secrets.token_urlsafe(18))
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            reveal(b,p,0,400,"peer")
            for mode in ("practice","exam"):
                ordinary=req(b,"/api/start",dict(mode=mode,count=1,course="方格实验",minutes=10))
                reveal(b,ordinary,0,400)
            assert save(b,p,0,1,FIRST)["revision"]==1
            reveal(b,p,0,409)
            with ThreadPoolExecutor(max_workers=2) as pool:
                left,right=pool.map(lambda _:reveal(b,p,1),range(2))
            assert left==right and left["revision"]==2
            hint=left["hint"]
            assert hint["response"]==1 and hint["reasoning"]==FIRST and hint["level"]=="step"
            assert not set(hint)&{"score","expected","correct","answer","explanation","rubric"}
            assert reveal(b,p,2)==left
            save(b,p,1,1,FIRST,409)
            finish(b,p,1,0,409)
            req(b,"/api/draft/discard",dict(attempt_id=aid,revision=1),expected=409)
            assert save(b,p,2,0,FINAL)["revision"]==3
            reveal(b,p,1,409)
            opened=req(b,"/api/draft/open",{"attempt_id":aid})
            assert opened["guide"]["hint"]==hint and opened["guide"]["reasoning"]==FINAL
            assert opened["answers"][p["questions"][0]["id"]]==0 and opened["revision"]==3
            assert req(b,"/api/dashboard")["attempt_count"]==1
            r=finish(b,p,3,0)
            assert r["score"]==1 and r["guide"]["hint"]==hint and r["guide"]["reasoning"]==FINAL
            assert finish(b,p,3,0)["duplicate"]
            assert req(b,"/api/dashboard")["attempt_count"]==2
            reveal(b,p,3,400)
            assert report(b,aid)["practice"]["hint"]==hint
            assert FIRST not in app.j(req(b,"/api/export")) and FIRST not in app.j(req(b,"/api/dashboard"))
            transfer=start(b,"方格实验","apply")
            assert transfer["questions"][0]["id"]!=p["questions"][0]["id"] and not transfer["guide"]["hint"]
            save(b,transfer,0,0,"")
            light=reveal(b,transfer,1)
            assert light["hint"]["response"]==0 and light["hint"]["level"]=="light" and light["hint"]["cue"]!=hint["cue"]
            applied=finish(b,transfer,2,1)
            assert applied["application"]["hinted"]
            assert next(x for x in req(b,"/api/retention")["rows"] if x["question_id"]==p["questions"][0]["id"])["timeline"]["application"]["hinted"]
            assert applied["score"]==1 and report(b,aid)["transfer"]["state"]=="passed"
            assert report(b,aid)["transfer"]["answer"]["hint"]["level"]=="light"
            if app.learning.available():
                now=int(time.time())
                for i,row in enumerate([r["origin"],r,applied]):
                    move(db,row,now-(6-i)*86400)
                rate(db,b,r,now-5*86400+60,now-2*86400)
                due=start(b,"方格实验","due","自主练习")
                save(b,due,0,None,"我不知道从哪里开始。")
                assert reveal(b,due,1)["hint"]["response"] is None
                finish(b,due,2,0)
                req(b,"/api/guide/reflect",dict(attempt_id=due["attempt_id"],revision=0,focus="能独立讲清",
                                               support="独立完成",detail=""))
                row=next(x for x in req(b,"/api/retention")["rows"] if x["question_id"]==p["questions"][0]["id"])
                assert row["periods"][0]["hinted"] and row["periods"][0]["support"]=="独立完成"
                assert report(b,aid)["reviews"][0]["hinted"]
            boolean=start(b,"基础英语","diagnose",qid="eng-002")
            save(b,boolean,0,False,"")
            assert reveal(b,boolean,1)["hint"]["response"] is False
            req(b,"/api/draft/discard",dict(attempt_id=boolean["attempt_id"],revision=2))
            with app.db_open(actors.paths[db]) as c:assert not app.hints.requested(c,boolean["attempt_id"])
            essay=start(b,"逻辑与表达","diagnose",qid="logic-001")
            save(b,essay,0,"原先想法","")
            reveal(b,essay,1)
            assert finish(b,essay,2,"最终简答")["pending"]==1
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:stop(s,t)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        s,t,b=run(copy)
        try:assert req(b,"/api/results/"+aid)["guide"]["hint"]==hint
        finally:stop(s,t)
    print("PASS 单步提示、首次快照、并发重试、版本冲突、逐步撤提示、到期复习、权限及恢复。")


if __name__=="__main__":main()

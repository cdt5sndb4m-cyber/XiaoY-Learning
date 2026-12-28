"""Retell -> unseen problem -> compare first response. Temporary accounts only."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import secrets
import tempfile
from 测试学习系统 import app,req,run,stop
from 测试隔天再讲 import fixture,DAY,ANSWER,CHECK,OPEN,SAVE,ASK,REVIEW
from 测试追问 import WRITE,EXAMPLE,EXPLAIN
from 测试指导对照 import start
from 测试分步提示 import save,reveal,finish
from 测试换题 import fixtures
import 测试鉴权 as actors

VIEW="/api/guide/trial/open"
START="/api/guide/trial/start"
RULE="写出题目要数的对象，说明你排除了哪种情况。"


def complete(b,aid):
    req(b,SAVE,dict(attempt_id=aid,round=1,revision=1,action="submit")|ANSWER)
    return req(b,SAVE,dict(attempt_id=aid,round=1,revision=2,action="check")|CHECK)


def seed_trial(b):
    real=app.now
    try:
        app.now=lambda:real()-2*DAY-3*3600
        aid=fixture(b)
    finally:app.now=real
    complete(b,aid)
    return aid


def load(b,aid,role="learner",expected=200,n=1):
    return req(b,VIEW,dict(attempt_id=aid,round=n),role=role,expected=expected)


def command(item):
    return {k:item[k] for k in ("attempt_id","round","target_id","target_version")}|dict(mentor="指导老师",criterion=RULE)


def topic(b,course):
    # These source papers are correct on their first attempt, with no correction event.
    real=app.now
    try:
        app.now=lambda:real()-2*DAY
        paper=start(b,course,"diagnose")
        aid=paper["attempt_id"]
        assert finish(b,paper,0,0)["score"]==2
        for rev,(action,fields) in enumerate((("ask",ASK),("example",EXAMPLE|dict(scenario=course+" 的另一个例子")),
                                               ("explain",EXPLAIN),("review",REVIEW))):
            req(b,WRITE,dict(action=action,attempt_id=aid,revision=rev)|fields)
    finally:app.now=real
    complete(b,aid)
    return aid


def check_pack(b,db):
    pack=json.loads((Path(__file__).parent/"内容"/"再讲验证补充题.json").read_text(encoding="utf-8"))
    with app.db_open(db) as c:base=app.latest(c)
    pairs=pack["records"]
    assert len(pairs)==len(set(map(app.application.group,base)))==21
    assert set(map(app.application.group,pairs))==set(map(app.application.group,base))
    assert len(set(map(app.application.stem,pairs+base)))==len(pairs+base)
    assert all(q["points"]==10 for q in pairs if q["type"]=="short")
    req(b,"/api/import",pack,expected=403)
    course={"course_id":"retell_trials"}
    for role in ("learner","teacher","super"):req(b,"/api/course/import",course,role=role,expected=403)
    assert req(b,"/api/course/import",course,role="content")["count"]==21
    assert req(b,"/api/course/import",course,role="content")["duplicate"]
    assert req(b,"/api/import",pack,role="content")["duplicate"]
    expected={"case":1,"order":0,"hello":[1,3],"minus":2,"compare":1,"plus":0,"classify":2,
              "retrieve":[0,2],"quality":1,"mean":2,"speaker":0,"pair":2,"dialog":1,"bundle":2,
              "fill":0,"bridge":1,"handoff":2,"summary":[0,2],"tile":0,
              "explain":"把求面积改成数整格，请同桌先预测再说明为什么不能合并两个半格，听他是否提到完全覆盖。",
              "reflect":"我在第三步停住。单练第三步后合上示范，检查能否独立完成这一步并折完纸盒。"}
    seen=set()
    for course in sorted({q["course"] for q in pairs}):
        p=req(b,"/api/start",dict(course=course,count=30,mode="practice"))
        answers={q["id"]:None for q in p["questions"]}
        for q in p["questions"]:
            assert not {"answer","explanation","rubric"}&set(q)
            if q["id"].startswith("yxverify."):
                k=q["id"].split(".")[1]
                seen.add(k)
                answers[q["id"]]=expected[k]
        scored=req(b,"/api/submit",dict(attempt_id=p["attempt_id"],revision=0,answers=answers))
        for q in scored["items"]:
            if not q["id"].startswith("yxverify."):continue
            if q["type"]=="short":
                assert q["status"]=="pending"
                actors.grade(b,dict(schema_version=1,type="reviews",batch_id=secrets.token_hex(12),records=[dict(
                    attempt_id=p["attempt_id"],question_id=q["id"],question_version=q["version"],
                    score=q["points"],feedback="能指出具体做法和验收依据。")]))
            else:assert q["score"]==q["points"]
        verified=req(b,"/api/results/"+p["attempt_id"])
        assert all(q["score"]==q["points"] for q in verified["items"] if q["id"].startswith("yxverify."))
    assert seen==set(expected)


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-trial-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        real=app.now
        try:
            aid=seed_trial(b)
            info=load(b,aid)
            assert info["state"]=="ready" and "practice" not in info and "prompt" not in info
            cmd=command(info)
            load(b,aid,n=2,expected=400)
            for role in ("teacher","super","content"):
                load(b,aid,role,403)
                req(b,START,cmd,role=role,expected=403)
            invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
            peer=dict(username="trial_peer",password=secrets.token_urlsafe(18))
            req(b,"/api/account/setup",peer|dict(activation=invite["activation"]),role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            load(b,aid,"peer",400)
            req(b,START,cmd,role="peer",expected=400)
            for bad in (dict(score=1),dict(mentor="管理员"),dict(round=True),dict(criterion="  "),dict(target_version=False)):
                req(b,START,cmd|bad,expected=400)
            req(b,START,cmd|dict(target_id="fake"),expected=409)
            with ThreadPoolExecutor(max_workers=2) as pool:
                a,z=pool.map(lambda _:req(b,START,cmd),range(2))
            tid=a["attempt_id"]
            assert tid==z["attempt_id"] and a["reused"]!=z["reused"]
            assert not {"answer","rubric","explanation","feedback"}&set(a["questions"][0])
            assert a["guide"]["step"]=="verify" and a["guide"]["criterion"]==RULE and a["application"]
            assert CHECK["correction"] not in app.j(a)
            assert load(b,aid)["state"]=="draft"
            req(b,START,cmd|dict(mentor="Dot"),expected=409)
            save(b,a,0,0,"先看整格。")
            reveal(b,a,1)
            resume=req(b,START,cmd)
            assert resume["revision"]==2 and resume["guide"]["hint"]["response"]==0
            save(b,a,2,1,"两个半格的面积可以相加，但没有完全盖住，所以都不计入。")
            r=finish(b,a,3,1)
            assert r["score"]==1 and r["application"]["state"]=="passed"
            assert r["trial"]==dict(attempt_id=aid,round=1)
            assert finish(b,a,3,1)["duplicate"]
            req(b,START,cmd,expected=409)
            req(b,"/api/guide/reflect",dict(attempt_id=tid,revision=0,focus="能独立讲清",support="独立完成",detail=""))
            req(b,"/api/guide/check",dict(attempt_id=tid,revision=0,reviewer="Dot",verdict="提示后做到",
                                          note="解释了两个半格不应计入的理由。",next_task="合上提示再试。"))
            proof=load(b,aid)
            assert proof["state"]=="correct" and proof["practice"]["hint"] and proof["check"]["reviewer"]=="Dot"
            assert proof["practice"]["reflection"]["support"]=="独立完成"
            assert req(b,OPEN,dict(attempt_id=aid))["history"][0]["trial"]=="submitted"
            assert CHECK["correction"] not in app.j(req(b,"/api/export"))
            app.now=lambda:real()+2*DAY
            assert load(b,aid)==dict(attempt_id=aid,round=1,state="retell")
            app.now=real
            check_pack(b,db)
            qs=fixtures(b)
            assert load(b,topic(b,"同题"))["state"]=="missing"
            unseen=topic(b,"离线")
            stale=command(load(b,unseen))
            req(b,"/api/offline/create",dict(course="离线",count=2))
            assert load(b,unseen)["state"]=="used"
            req(b,START,stale,expected=409)
            essay=topic(b,"简答")
            paper=req(b,START,command(load(b,essay)))
            assert not paper["application"]
            result=finish(b,paper,0,"说明理由")
            assert load(b,essay)["state"]=="pending"
            actors.grade(b,dict(schema_version=1,type="reviews",batch_id="trial-graded",records=[dict(
                attempt_id=paper["attempt_id"],question_id=paper["questions"][0]["id"],question_version=1,
                score=2,feedback="说出了依据。")]))
            assert load(b,essay)["state"]=="correct" and load(b,essay)["practice"]["feedback"]=="说出了依据。"
            for course,value,expected in (("空答",None,"blank"),("独立",1,"wrong")):
                anchor=topic(b,course)
                test=req(b,START,command(load(b,anchor)))
                finish(b,test,0,value)
                assert load(b,anchor)["state"]==expected
                retry=req(b,"/api/start",dict(mode="practice",count=2,course=course))
                req(b,"/api/submit",dict(attempt_id=retry["attempt_id"],revision=0,answers={q["id"]:0 for q in retry["questions"]}))
                assert load(b,anchor)["state"]==expected and load(b,anchor)["target_attempt"]==test["attempt_id"]
            dropped=topic(b,"草稿")
            test=req(b,START,command(load(b,dropped)))
            req(b,"/api/draft/discard",dict(attempt_id=test["attempt_id"],revision=0))
            assert load(b,dropped)["state"]=="used"
            concurrent=topic(b,"先交")
            test=req(b,START,command(load(b,concurrent)))
            other=req(b,"/api/start",dict(mode="practice",count=2,course="先交"))
            req(b,"/api/submit",dict(attempt_id=other["attempt_id"],answers={q["id"]:0 for q in other["questions"]}))
            finish(b,test,0,0)
            assert load(b,concurrent)["state"]=="changed"
            archive=topic(b,"旧版")
            test=req(b,START,command(load(b,archive)))
            finish(b,test,0,0)
            old=next(q for q in qs if q["id"]==test["questions"][0]["id"])
            req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="trial-update",
                                     records=[old|dict(version=2,prompt="替换旧版")]),role="content")
            assert load(b,archive)["state"]=="archived"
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
            assert load(b,aid)==proof and load(b,dropped)["state"]=="used"
            assert req(b,"/api/results/"+tid)["trial"]==dict(attempt_id=aid,round=1)
        finally:stop(s,t)
    print("PASS 再讲与新题首答、21 个知识点补充包、草稿与排重、并发、提示、空答、实批、版次、隔离及恢复。")


if __name__=="__main__":main()

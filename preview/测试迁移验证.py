"""Synthetic HTTP scenarios for delayed transfer, receipts and real teacher marks."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import tempfile
import secrets
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop
from 测试周报重点 import seed as base,WRITE,BEGIN,week,choose
from 测试隔天再讲 import ANSWER,SAVE,DAY
from 测试分步提示 import save,reveal,finish
from 测试复习效果 import move

OPEN="/api/transfer/open"
PLAN="/api/transfer/plan"
START="/api/transfer/start"
CANCEL="/api/transfer/cancel"
IMPORT={"course_id":"delayed_transfer"}
RULE="能判断每一格是否完整落在界内，不把面积和完整网格的数量混淆。"
THOUGHT="戊和己都跨过边界，只有四格完整落在湿地内。"


def seed(db,b,pack=True):
    base(db,b)
    job=req(b,WRITE,choose(week(b)))
    paper=req(b,BEGIN,job)
    save(b,paper,0,1,"数完整的格子，要先逐格看有没有露出来。")
    assert finish(b,paper,1,1)["score"]==1
    if pack:assert req(b,"/api/course/import",IMPORT,role="content")["count"]==21
    return paper["attempt_id"]


def retell(b,aid):
    info=req(b,OPEN,{"practice_id":aid})
    assert info["state"]=="retell" and "samples" not in info and "criterion" not in info
    req(b,SAVE,dict(attempt_id=info["origin"],round=2,revision=1,action="submit")|ANSWER)


def plan(b,aid):
    d=req(b,PLAN,dict(practice_id=aid,days=1,mentor="Dot",criterion=RULE))
    return dict(practice_id=aid,token=d["token"]),d["due"]


def pack_test(db,b):
    f=Path(__file__).parent/"内容"
    pack=json.loads((f/"隔天换题补充题.json").read_text(encoding="utf8"))
    others=json.loads((f/"再讲验证补充题.json").read_text(encoding="utf8"))["records"]
    with app.db_open(db) as c:qs=app.latest(c)
    assert set(map(app.application.group,qs))==set(map(app.application.group,pack["records"]))
    rows=qs+others+pack["records"]
    assert len(set(map(app.application.stem,rows)))==len(rows)
    for role in ("learner","super","teacher"):
        req(b,"/api/course/import",IMPORT,role=role,expected=403)
    assert req(b,"/api/course/import",IMPORT,role="content")["count"]==21
    assert req(b,"/api/course/import",IMPORT,role="content")["duplicate"]
    answers={"case":1,"order":0,"hello":[0,2],"minus":2,"compare":1,"plus":0,"classify":3,"retrieve":[1,3],
             "quality":1,"mean":2,"speaker":0,"pair":1,"dialog":2,"bundle":0,"fill":1,"bridge":2,"handoff":0,
             "summary":[1,2],"tile":1,"explain":"两次都数到了小禾，所以共 8 人。画 8 个点，从两边分别数到第 5 和第 4 个点核对。",
             "reflect":"中间两件事顺序说反，单练它们的因果关系。明天不用关键词讲一遍，检查顺序。"}
    seen=set()
    for course in sorted({q["course"] for q in pack["records"]}):
        p=req(b,"/api/start",dict(course=course,mode="practice",count=30))
        work={}
        for q in p["questions"]:
            assert not {"answer","rubric","explanation"}&set(q)
            key=q["id"].removeprefix("yxwide.")
            work[q["id"]]=answers.get(key)
            if q["id"].startswith("yxwide."):seen.add(key)
        r=req(b,"/api/submit",dict(attempt_id=p["attempt_id"],revision=0,answers=work))
        for q in r["items"]:
            if not q["id"].startswith("yxwide."):continue
            if q["type"]=="short":
                assert q["status"]=="pending" and q["score"] is None
                grade(b,p,10,q["id"])
            else:assert q["score"]==q["points"],q["id"]
        final=req(b,"/api/results/"+p["attempt_id"])
        assert all(q["score"]==q["points"] for q in final["items"] if q["id"].startswith("yxwide."))
    assert seen==set(answers)


def grade(b,p,score,qid):
    actors.grade(b,dict(schema_version=1,type="reviews",batch_id=secrets.token_hex(8),records=[dict(
        attempt_id=p["attempt_id"],question_id=qid,question_version=1,score=score,feedback="明确说出了条件。")]))


def probe(db,b,clock):
    aid=seed(db,b,False)
    key=dict(practice_id=aid)
    offer=req(b,OPEN,key)
    assert offer["state"]=="offer" and offer["supply"]=="used"
    data=key|dict(days=1,mentor="指导老师",criterion=RULE)
    for role in ("super","content","teacher"):
        for path,d in ((OPEN,key),(PLAN,data),(START,key),(CANCEL,key)):
            req(b,path,d,role=role,expected=403)
    for bad in (dict(days=True),dict(days=0),dict(criterion=" "),dict(mentor="同学"),dict(score=10)):
        req(b,PLAN,data|bad,expected=400)
    req(b,OPEN,dict(practice_id="other"),expected=400)
    old,due=plan(b,aid)
    req(b,PLAN,data,expected=409)
    req(b,CANCEL,old)
    cmd,due=plan(b,aid)
    req(b,CANCEL,old,expected=409)
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    peer=dict(username="transfer_peer",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",peer|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
    for path,d in ((OPEN,key),(PLAN,data),(START,cmd),(CANCEL,cmd)):
        req(b,path,d,role="peer",expected=400)
    app.now=lambda:due-1
    req(b,START,cmd,expected=409)
    app.now=lambda:due
    req(b,START,cmd,expected=409)
    retell(b,aid)
    assert req(b,OPEN,key)["state"]=="used"
    req(b,"/api/course/import",IMPORT,role="content")
    fresh=req(b,OPEN,key)
    assert fresh["state"]=="ready" and RULE not in app.j(fresh) and "prompt" not in fresh
    assert RULE not in app.j(req(b,"/api/dashboard")["transfers"])
    req(b,START,old,expected=409)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a,z=pool.map(lambda _:req(b,START,cmd),range(2))
    tid=a["attempt_id"]
    assert z["attempt_id"]==tid and a["reused"]!=z["reused"]
    assert a["questions"][0]["id"]=="yxwide.tile" and a["guide"]["step"]=="transfer"
    assert RULE not in app.j(a) and "explanation" not in a["questions"][0]
    req(b,CANCEL,cmd,expected=409)
    save(b,a,0,0,"两块面积合起来是一格。")
    reveal(b,a,1)
    assert req(b,START,cmd)["revision"]==2
    save(b,a,2,1,THOUGHT)
    r=finish(b,a,3,1)
    assert r["score"]==1 and r["guide"]["criterion"]==RULE and r["transfer"]==aid
    assert finish(b,a,3,1)["duplicate"]
    move(db,a,due+10,started=due)
    app.now=lambda:due+11
    req(b,START,cmd,expected=409)
    req(b,"/api/guide/check",dict(attempt_id=tid,revision=0,reviewer="Dot",verdict="提示后做到",
                                 note="说明了两格都跨过了湿地边界。",next_task="再试一次不看提示。"))
    proof=req(b,OPEN,key)
    assert [x["score"] for x in proof["samples"]]==[0,1,1]
    assert proof["state"]=="correct" and proof["gap"]==DAY and proof["check"]["reviewer"]=="Dot"
    assert proof["samples"][2]["hint"]["response"]==0 and proof["samples"][2]["reasoning"]==THOUGHT
    assert req(b,"/api/guide/compare",dict(attempt_id=tid))["transfer_source"]==aid
    assert RULE not in app.j(req(b,"/api/export"))
    w=week(b)
    assert w["transfers"] or w["priority"]["plans"][0]["transfer"]["state"]=="correct"
    other=req(b,"/api/start",dict(course="方格实验",mode="practice",count=3))
    req(b,"/api/submit",dict(attempt_id=other["attempt_id"],answers={q["id"]:0 for q in other["questions"]}))
    move(db,other,due+11,started=due+10)
    assert req(b,OPEN,key)==proof
    move(db,other,due+10,started=due+9)
    assert req(b,OPEN,key)["state"]=="changed"
    move(db,other,due+11,started=due+10)
    snap=req(b,"/api/backup/create",{"confirm":True},role="super")
    restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
    with app.db_open(db) as c:old=next(x for x in app.latest(c) if x["id"]=="yxwide.tile")
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="xfer-new",records=[old|dict(version=2)]),role="content")
    assert req(b,OPEN,key)["state"]=="archived"
    return key,proof,restored["copy"]


def extras(db,b,clock):
    aid=seed(db,b)
    cmd,due=plan(b,aid)
    key={"practice_id":aid}
    app.now=lambda:due
    retell(b,aid)
    a=req(b,START,cmd)
    req(b,"/api/draft/discard",dict(attempt_id=a["attempt_id"],revision=0))
    assert req(b,OPEN,key)["state"]=="used"
    with app.db_open(db) as c:q=next(x for x in app.latest(c) if x["id"]=="yxwide.tile")
    essay=q|dict(id="transfer.short",prompt="如果把纸片挪到左边，该怎样重新计算？",type="short",points=10,rubric="讲清条件",answer=None,options=[])
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="xfer-extra",records=[essay]),role="content")
    a=req(b,START,cmd)
    finish(b,a,0,"逐格检查是否完全盖住。")
    move(db,a,due+1,started=due)
    app.now=lambda:due+2
    assert req(b,OPEN,key)["state"]=="pending"
    grade(b,a,7,essay["id"])
    result=req(b,OPEN,key)
    assert result["state"]=="wrong" and result["samples"][2]["score"]==7


def offline_and_blank(db,b):
    aid=seed(db,b)
    key=dict(practice_id=aid)
    cmd,due=plan(b,aid)
    req(b,"/api/offline/create",dict(course="方格实验",count=3))
    app.now=lambda:due
    retell(b,aid)
    assert req(b,OPEN,key)["state"]=="used"
    req(b,START,cmd,expected=409)
    with app.db_open(db) as c:q=next(x for x in app.latest(c) if x["id"]=="yxwide.tile")
    same=q|dict(id="duplicate.tile",prompt="　"+q["prompt"].replace("，","， ")+" ")
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="xfer-same",records=[same]),role="content")
    assert req(b,OPEN,key)["state"]=="used"
    new=q|dict(id="another.tile",prompt="只有三格完全在界内，两个角上的格子只露出一半。该登记几格？",
               options=["1 格","3 格","5 格"],explanation="三格完整。")
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="xfer-last",records=[new]),role="content")
    a=req(b,START,cmd)
    assert a["questions"][0]["id"]=="another.tile"
    finish(b,a,0,None)
    move(db,a,due+1,started=due)
    app.now=lambda:due+2
    assert req(b,OPEN,key)["state"]=="blank"
    req(b,START,cmd,expected=409)
    req(b,PLAN,key|dict(days=3,criterion=RULE,mentor="Dot"),expected=409)


def main():
    clock=app.now
    with tempfile.TemporaryDirectory(prefix="xiaoy-transfer-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:key,proof,copy=probe(db,b,clock)
        finally:stop(s,t)
        restored=db.parent/"恢复副本"/copy/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:assert req(b,OPEN,key)==proof
        finally:stop(s,t)
        for task in ("pack","extras","offline"):
            app.now=clock
            db=Path(tmp)/task/"synthetic.sqlite3"
            db.parent.mkdir()
            s,t,b=run(db)
            try:
                if task=="pack":pack_test(db,b)
                elif task=="extras":extras(db,b,clock)
                else:offline_and_blank(db,b)
            finally:
                stop(s,t)
                app.now=clock
    print("PASS 隔天换题、时序、三次答卷、空答、离线排重、提示、题版、批改、21 道题、并发、权限与恢复。")


if __name__=="__main__":main()

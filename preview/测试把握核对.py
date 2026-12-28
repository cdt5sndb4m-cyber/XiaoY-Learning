"""Disposable learners, real drafts, grading, weekly counts and one linked self-check."""
import secrets
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from 测试学习系统 import app,req,run,stop
from 测试分步提示 import reveal,finish
from 测试指导对照 import start
from 测试复习效果 import move
import 测试鉴权 as actors

OPEN="/api/confidence/open"
START="/api/confidence/start"
SAVE="/api/draft/save"
SUBMIT="/api/submit"
RULE="先分清字母本身和它的大小写，再用小写字母反过来核对。"
RISK="我很容易把字母表的下一位当成大写。"


def predict(n,risk=""):
    return {"level":n,"risk":risk}


def details(p,index=0):
    q=p["questions"][index]
    return dict(attempt_id=p["attempt_id"],question_id=q["id"],version=q["version"])


def weekly(b,offset=0):
    return req(b,"/api/weekly",dict(offset=offset))["confidence"]


def practice(b,course,n=1):
    return req(b,"/api/start",dict(course=course,count=n,mode="practice"))


def choice(p,value,level,rev=0,risk=RISK):
    k=p["questions"][0]["id"]
    return dict(attempt_id=p["attempt_id"],revision=rev,position=0,answers={k:value},predictions={k:predict(level,risk)})


def primary(db,b):
    p=practice(b,"基础英语",3)
    aid=p["attempt_id"]
    first=details(p)
    assert first["question_id"]=="eng-001"
    work={"eng-001":1,"eng-002":True,"eng-003":[1,0]}
    estimates={"eng-001":predict(3,RISK),"eng-002":predict(1),"eng-003":predict(2)}
    data=dict(attempt_id=aid,revision=0,position=1,answers=work,predictions=estimates)
    for bad in (None,[],{"other":predict(1)},{"eng-001":predict(True)},{"eng-002":predict(4)},
                {"eng-003":predict(2,"字"*181)},{"eng-001":dict(level=1,risk="",score=10)}):
        req(b,SAVE,data|dict(predictions=bad),expected=400)
    req(b,SAVE,data|dict(answers={}),expected=400)
    assert req(b,SAVE,data)["revision"]==1
    assert req(b,SAVE,data)["revision"]==1
    req(b,SAVE,data|dict(predictions={}),expected=409)
    req(b,OPEN,first,expected=400)
    assert req(b,"/api/draft/open",dict(attempt_id=aid))["predictions"]==estimates
    assert not weekly(b)["records"] and RISK not in app.j(req(b,"/api/dashboard"))
    send=dict(attempt_id=aid,answers=work,revision=1)
    req(b,SUBMIT,send|dict(predictions=estimates),expected=400)
    req(b,SUBMIT,send|dict(answers=work|{"eng-001":0}),expected=409)
    result=req(b,SUBMIT,send)
    assert req(b,SUBMIT,send)["duplicate"]
    assert [q["prediction"]["kind"] for q in result["items"]]==["miss","unsure","other"]
    assert result["score"]==sum(q["points"] for q in result["items"][1:])
    assert result["items"][0]["prediction"]["risk"]==RISK
    req(b,SAVE,data|dict(revision=1),expected=400)
    counts=weekly(b)
    assert counts["cells"]==[dict(correct=1,total=1),dict(correct=1,total=1),dict(correct=0,total=1)]
    assert counts["records"][0]["question_id"]=="eng-001" and RISK not in app.j(counts)
    assert RISK not in app.j(req(b,"/api/export"))
    req(b,OPEN,first|dict(version=2),expected=400)
    req(b,OPEN,first|dict(version=True),expected=400)
    cmd=first|dict(mentor="指导老师",criterion=RULE)
    for role in ("teacher","content","super"):
        req(b,OPEN,first,role=role,expected=403)
        req(b,START,cmd,role=role,expected=403)
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    peer=dict(username="confidence_peer",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",peer|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
    req(b,OPEN,first,role="peer",expected=400)
    req(b,START,cmd,role="peer",expected=400)
    for bad in ({"score":1},{"criterion":" "},{"mentor":"系统"}):
        req(b,START,cmd|bad,expected=400)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a,z=pool.map(lambda _:req(b,START,cmd),range(2))
    assert a["attempt_id"]==z["attempt_id"] and a["reused"]!=z["reused"]
    assert a["guide"]["step"]=="calibrate" and a["guide"]["criterion"]==RULE and RISK not in app.j(a)
    req(b,START,cmd|dict(mentor="Dot"),expected=409)
    req(b,"/api/draft/discard",dict(attempt_id=a["attempt_id"],revision=0))
    assert not req(b,OPEN,first)["before"]["prediction"]["follow_id"]
    retry=req(b,START,cmd)
    req(b,SAVE,choice(retry,0,2,risk="核对方向。")|dict(reasoning="a 和 A 表示同一个字母。"))
    finish(b,retry,1,0)
    req(b,START,cmd,expected=409)
    req(b,"/api/guide/check",dict(attempt_id=retry["attempt_id"],revision=0,reviewer="指导老师",
        verdict="能独立做到",note="能主动反过来核对。",next_task="换一个字母再试。"))
    proof=req(b,OPEN,first)
    assert proof["ordered"] and proof["check"]["reviewer"]=="指导老师"
    assert proof["before"]["prediction"]["kind"]=="miss" and proof["after"]["prediction"]["level"]==2
    assert proof["before"]["score"]==0 and proof["after"]["status"]=="correct"
    follow=req(b,"/api/guide/compare",{"attempt_id":retry["attempt_id"]})
    assert follow["practice"]["confidence_level"]==2 and follow["before"]["confidence_level"]==3
    another=practice(b,"基础英语")
    finish(b,another,0,1)
    assert req(b,OPEN,first)==proof
    return first,proof


def support(db,b):
    a=start(b,"方格实验","diagnose")
    key=details(a)
    data=choice(a,1,3)|dict(reasoning="把碰到的都数进去。")
    req(b,SAVE,data)
    reveal(b,a,1)
    req(b,SAVE,data|dict(revision=2,predictions={}),expected=400)
    req(b,SAVE,choice(a,0,1,2),expected=400)
    req(b,SAVE,choice(a,0,3,2))
    r=finish(b,a,3,0)
    assert r["items"][0]["prediction"]["kind"]=="help"
    x=req(b,OPEN,key)["before"]
    assert x["hint"]["response"]==1 and x["response"]==0 and x["prediction"]["hinted"]
    assert x["hint_match"] is False and "hint_match" not in app.j(req(b,"/api/export"))
    assert weekly(b)["counts"]["help"]==1
    g=start(b,"基础数学","diagnose")
    req(b,SAVE,choice(g,1,1))
    finish(b,g,1,1)
    assert req(b,OPEN,details(g))["before"]["prediction"]["kind"]=="unsure"
    req(b,"/api/guide/reflect",dict(attempt_id=g["attempt_id"],revision=0,focus="步骤卡住",detail="",support="对照示范"))
    assert weekly(b)["counts"]["help"]==2
    a=start(b,"数据分析入门","diagnose")
    req(b,SAVE,choice(a,False,2))
    reveal(b,a,1)
    assert finish(b,a,2,None)["items"][0]["prediction"]["kind"]=="blank"
    assert weekly(b)["counts"]["blank"]==1
    assert req(b,OPEN,details(a))["before"]["hint_match"] is True
    test=practice(b,"数据分析入门")
    req(b,SAVE,choice(test,False,3))
    result=finish(b,test,1,False)
    assert result["items"][0]["prediction"]["status"]=="correct"
    move(db,test,app.now()-7*86400)
    assert weekly(b,1)["cells"][2]=={"total":1,"correct":1}
    with app.db_open(db) as c:old=next(q for q in app.latest(c) if q["id"]==details(test)["question_id"])
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="calibrate-revision",
                             records=[old|dict(version=2,prompt="更换题目版本。")]),role="content")
    assert weekly(b,1)["counts"]["archived"]==1
    req(b,START,details(test)|dict(mentor="Dot",criterion=RULE),expected=409)


def grading(b):
    p=practice(b,"逻辑与表达")
    req(b,SAVE,choice(p,"先把条件说清楚，再用例子解释。",3))
    finish(b,p,1,"先把条件说清楚，再用例子解释。")
    assert req(b,OPEN,details(p))["before"]["prediction"]["kind"]=="pending"
    req(b,START,details(p)|dict(mentor="Dot",criterion=RULE),expected=409)
    assert RISK not in app.j(req(b,"/api/teaching/pending",{"id":req(b,"/api/teaching/links",role="teacher")[0]["id"]},role="teacher"))
    actors.grade(b,dict(schema_version=1,type="reviews",batch_id="prediction-mark",records=[dict(
        attempt_id=p["attempt_id"],question_id="logic-001",question_version=1,score=1,feedback="请补充一个具体例子。")]))
    assert req(b,OPEN,details(p))["before"]["prediction"]["kind"]=="miss"
    exam=req(b,"/api/start",dict(course="基础英语",mode="exam",minutes=5,count=1))
    req(b,SAVE,choice(exam,1,1),expected=400)
    assert "prediction" not in finish(b,exam,0,1)["items"][0]
    p=practice(b,"学习方法")
    req(b,SAVE,choice(p,[0],2))
    # A legacy client changes the answer but cannot attach the old estimate.
    req(b,SAVE,dict(attempt_id=p["attempt_id"],position=0,revision=1,answers={details(p)["question_id"]:[1]}))
    assert not req(b,"/api/draft/open",dict(attempt_id=p["attempt_id"]))["predictions"]


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-confidence-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:
            first,proof=primary(db,b)
            support(db,b)
            grading(b)
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            copy=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")["copy"]
        finally:stop(s,t)
        restored=db.parent/"恢复副本"/copy/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:
            assert req(b,OPEN,first)==proof and weekly(b)["counts"]["miss"]==2
        finally:stop(s,t)
    print("PASS 把握记录、多题恢复、提示前锁定、评分隔离、实批、同题自查、跨周、权限及备份。")


if __name__=="__main__":main()

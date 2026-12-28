"""Day boundaries, private notes, real answer evidence and stale tabs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime
import tempfile,secrets,urllib.error
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop
from 测试把握核对 import practice
from 测试分步提示 import finish
from 测试复习效果 import move
from 测试隔天再讲 import fixture,ANSWER,SAVE

OPEN,CLOSE,RESUME=["/api/day/"+x for x in ("open","close","resume")]
LEARNED="我现在能把一整包和零散的几个分开数。"
ASK="想问老师怎样用图解释这一步。"


def day(b):return req(b,"/api/dashboard")["today"]


def key(d):return {k:d[k] for k in ("day","revision","answers","retells")}


def check(db,b,clock):
    now=clock()
    app.now=lambda:now
    d=day(b)
    assert not d["paused"] and d["answers"]==d["retells"]==0
    orig={"day":d["day"]}
    action=key(d)|dict(learned=LEARNED,question=ASK)
    req(b,CLOSE,action,expected=400)
    for role in ("teacher","super","content"):
        for path,body in ((OPEN,orig),(CLOSE,action),(RESUME,key(d))):
            req(b,path,body,role=role,expected=403)
    for invalid in ("bad","2026-01-32",True,[],{}):
        req(b,OPEN,{"day":invalid},expected=400)
    p=practice(b,"基础英语",2)
    req(b,"/api/submit",dict(attempt_id=p["attempt_id"],revision=0,answers={}))
    assert not day(b)["answers"]
    q=practice(b,"基础英语",2)
    req(b,"/api/submit",dict(attempt_id=q["attempt_id"],revision=0,answers={"eng-001":0,"eng-002":False}))
    move(db,q,now)
    now+=1
    essay=practice(b,"逻辑与表达")
    finish(b,essay,0,"我先列出了条件。")
    move(db,essay,now)
    d=day(b)
    assert d["answers"]==3 and d["pending"]==1
    req(b,CLOSE,action,expected=409)
    action.update(key(d))
    for bad in (dict(learned=True),dict(question="字"*301),dict(answers=True),dict(score=4)):
        req(b,CLOSE,action|bad,expected=400)
    req(b,CLOSE,action)
    req(b,CLOSE,action,expected=409)
    assert day(b)["paused"] and req(b,OPEN,orig)["learned"]==LEARNED
    assert LEARNED not in app.j(req(b,"/api/export"))
    report=req(b,"/api/weekly",{"offset":0})
    assert report["reflections"]==[d["day"]] and ASK not in app.j(report)
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    peer=dict(username="today_peer",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",peer|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
    assert not req(b,OPEN,orig,role="peer")["learned"]
    req(b,CLOSE,action,role="peer",expected=409)
    old=key(day(b))
    req(b,RESUME,old)
    req(b,RESUME,old,expected=409)
    assert not day(b)["paused"] and req(b,OPEN,orig)["question"]==ASK
    action.update(key(day(b)))
    def save(_):
        try:return req(b,CLOSE,action)["saved"]
        except urllib.error.HTTPError as e:
            assert e.code==409
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:assert sum(pool.map(save,range(2)))==1
    now+=3
    extra=practice(b,"基础英语")
    finish(b,extra,0,1)
    move(db,extra,now)
    assert not day(b)["paused"] and day(b)["answers"]==4 and not day(b)["gain"]
    now+=2
    corrected=practice(b,"基础英语")
    finish(b,corrected,0,0)
    move(db,corrected,now)
    gain=day(b)["gain"]
    assert gain["before"]==0 and gain["after"]==gain["points"] and gain["skill"]=="大小写"
    action.update(key(day(b)))
    req(b,CLOSE,action)
    midnight=int(datetime.fromtimestamp(now,app.weekly.ZONE).replace(hour=0,minute=0,second=0,microsecond=0).timestamp())
    now=midnight+86400
    assert not day(b)["answers"] and not day(b)["gain"] and day(b)["previous"]==orig["day"]
    assert req(b,OPEN,orig)["readonly"]
    req(b,CLOSE,action,expected=409)
    aid=fixture(b)
    now+=86400
    req(b,SAVE,dict(attempt_id=aid,action="submit",round=1,revision=1)|ANSWER)
    assert day(b)["retells"]==1 and day(b)["answers"]==0
    req(b,CLOSE,key(day(b))|dict(learned="",question=""))
    assert day(b)["paused"]
    snap=req(b,"/api/backup/create",{"confirm":True},role="super")
    copy=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")["copy"]
    return orig,db.parent/"恢复副本"/copy/app.backup.BASE


def main():
    clock=app.now
    with tempfile.TemporaryDirectory(prefix="xiaoy-today-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:orig,restored=check(db,b,clock)
        finally:stop(s,t)
        for role in ("super","learner","teacher","content"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:assert day(b)["paused"] and req(b,OPEN,orig)["learned"]==LEARNED
        finally:
            stop(s,t)
            app.now=clock
    print("PASS 今日作答、空答、布尔值、待批、再讲、收尾与继续、并发、换日、权限和备份恢复。")


if __name__=="__main__":main()

"""Optional first-state comparison for the 21 visual activities."""
import json,secrets,tempfile
from pathlib import Path
from 测试图解回忆 import app,req,run,stop,actors,both,DAY
import 动手实验 as labs

OPEN="/api/picture/lab-open"
SAVE="/api/picture/lab-save"


def first(e):
    if e["kind"]=="balance":return e["start"]
    if e["kind"]=="order":return list(reversed(e["goal"]))
    if e.get("limit"):return [e["goal"][0]-1]
    return [0 if n else 1 for n in e["goal"]]


def catalogue():
    data=labs.catalogue()
    records=data["list"]
    lessons=json.loads(Path("图解索引.json").read_text(encoding="utf-8"))["lessons"]
    assert len(records)==len(lessons)==21 and [e["lesson"] for e in records]==list(lessons)
    assert len(data["variants"])==21 and [e["lesson"] for e in data["variants"]]==list(lessons)
    for base,alt in zip(records,data["variants"],strict=True):
        assert alt["kind"]==base["kind"] and alt["prompt"]!=base["prompt"] and alt["praise"]!=base["praise"]
    for e in records+data["variants"]:
        assert all(e[k].strip() for k in ("prompt","praise","ask","hint","title"))
        assert labs.valid(e,e["goal"]) and labs.valid(e,first(e)) and first(e)!=e["goal"]
        for invalid in ([False]*len(e["goal"]),None,[],["x"]*len(e["goal"]),[100]*len(e["goal"]),[-1]*len(e["goal"])):
            assert not labs.valid(e,invalid)
    assert not labs.valid(records[13],[3,4,9])
    assert not labs.valid(records[8],[1,1,2])
    return records,data["edition"]


def check(b):
    items,edition=catalogue()
    when=app.now()
    app.now=lambda:when
    records=[]
    for i,s in enumerate(items):
        key=dict(lesson=s["lesson"],edition=edition)
        values=key|dict(initial=first(s),final=s["goal"],hint="after")
        req(b,OPEN,key,expected=400)
        if i==0:
            alt=labs.catalogue()["variants"][0]
            next_try=key|dict(variant=True,initial=[2],final=alt["goal"],hint="after")
            req(b,SAVE,next_try,expected=400)
            req(b,SAVE,values|dict(variant=1),expected=400)
            req(b,OPEN,key|dict(variant=1),expected=400)
            for role in ("teacher","content","super"):
                req(b,OPEN,key,role=role,expected=403)
                req(b,SAVE,values,role=role,expected=403)
            for patch in [dict(initial=None),dict(initial=[False]),dict(final=first(s)),dict(final=["3"]),dict(score=100),
                          dict(hint=""),dict(initial=s["goal"]),dict(lesson=[]),dict(edition=True)]:
                req(b,SAVE,values|patch,expected=400)
            req(b,SAVE,values|dict(edition=2),expected=409)
            original=values|dict(initial=s["goal"],hint="none")
            a,z=both(lambda index:req(b,SAVE,original if index else values))
            assert a["created"]!=z["created"] and a["record"]==z["record"]
            values=values if a["record"]["adjusted"] else original
        else:
            if i%3==1:values.update(initial=s["goal"],hint="before")
            if i%3==2:values["hint"]="none"
            assert req(b,SAVE,values)["created"]
        result=req(b,OPEN,key)
        assert result["snapshot"]==s and result["initial"]==values["initial"] and result["hint"]==values["hint"]
        assert result["final"]==s["goal"] and result["adjusted"]==(values["initial"]!=s["goal"])
        records.append(result)
        if i==0:
            today=req(b,"/api/dashboard")["today"]
            assert today["practice"]==dict(picture=0,scene=0,retry=0,checked=0,lab=1,shelf=0)
            action={k:today[k] for k in ("day","revision","answers","retells","practice")}
            action.update(learned="我会数空位了。",question="为什么右边也少了？")
            req(b,"/api/day/close",action|dict(practice=today["practice"]|dict(lab=True)),expected=400)
            req(b,"/api/day/close",{k:v for k,v in action.items() if k!="practice"},expected=409)
            req(b,"/api/day/close",action)
            closed=req(b,"/api/dashboard")["today"]
            assert closed["paused"] and not closed["answers"] and not closed["retells"]
        if i==1:
            today=req(b,"/api/dashboard")["today"]
            assert not today["paused"] and today["practice"]["lab"]==2
            req(b,"/api/day/close",action|dict(revision=closed["revision"]),expected=409)
        assert not req(b,SAVE,values|dict(initial=first(s),hint="none"))["created"]
        assert req(b,OPEN,key)==result
    d=req(b,"/api/dashboard")
    assert not d["attempt_count"] and not d["today"]["answers"] and len(d["labs"])==21
    assert all("snapshot" not in row and "initial" not in row and "final" not in row for row in d["labs"])
    assert req(b,"/api/weekly",dict(offset=0))["labs"]==d["labs"]
    app.now=lambda:when+7*DAY
    history=req(b,"/api/day/open",dict(day=action["day"]))
    assert history["readonly"] and history["practice"]["lab"]==1 and history["learned"]==action["learned"]
    assert not any(req(b,"/api/dashboard")["today"]["practice"].values())
    assert req(b,"/api/weekly",dict(offset=1))["labs"]==d["labs"]
    assert req(b,"/api/weekly",dict(offset=0))["labs"]==[]
    app.now=lambda:when-1
    req(b,SAVE,next_try,expected=409)
    app.now=lambda:when+7*DAY
    for i,v in enumerate(labs.catalogue()["variants"]):
        vkey=dict(lesson=v["lesson"],edition=edition,variant=True)
        updated=vkey|dict(initial=v["goal"],final=v["goal"],hint="none")
        req(b,OPEN,vkey,expected=400)
        req(b,SAVE,updated|dict(final=first(v)),expected=400)
        if i==0:
            a,z=both(lambda _:req(b,SAVE,updated))
            assert a["created"]!=z["created"] and a["record"]==z["record"]
        else:assert req(b,SAVE,updated)["created"]
        result=req(b,OPEN,vkey)
        assert result["previous"]==records[i] and result["snapshot"]==v and result["variant"]
        assert not req(b,SAVE,updated|dict(initial=first(v),hint="before"))["created"]
        assert req(b,OPEN,vkey)==result
        records.append(result)
    report=req(b,"/api/weekly",dict(offset=0))
    assert len(report["labs"])==21 and all(item["variant"] for item in report["labs"])
    assert len(report["dashboard"]["labs"])==42 and report["dashboard"]["today"]["practice"]["lab"]==21
    assert req(b,"/api/weekly",dict(offset=1))["labs"]==d["labs"]
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    user=dict(username="lab_peer",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",user|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",user,None)[1]["Set-Cookie"].split(";",1)[0]
    req(b,OPEN,key,role="peer",expected=400)
    req(b,OPEN,vkey,role="peer",expected=400)
    req(b,SAVE,updated,role="peer",expected=400)
    assert not req(b,"/api/dashboard",role="peer")["labs"]
    assert req(b,SAVE,values,role="peer")["created"]
    assert req(b,OPEN,key)["finished"]==when
    snap=req(b,"/api/backup/create",dict(confirm=True),role="super")
    copy=req(b,"/api/backup/restore",dict(id=snap["id"],confirm=True),role="super")["copy"]
    return copy,records


def main():
    old=app.now
    with tempfile.TemporaryDirectory(prefix="xy-labs-") as folder:
        db=Path(folder)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:copy,records=check(b)
        finally:stop(s,t);app.now=old
        restored=db.parent/"恢复副本"/copy/app.backup.BASE
        for role in ("super","content","learner","teacher"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:
            for r in records:
                assert req(b,OPEN,dict(lesson=r["lesson"],edition=r["edition"],variant=r["variant"]))==r
        finally:stop(s,t)
    print("PASS 21 个动手实验和 21 个换条件任务、合法状态、操作前后、提示情况、保存竞争、仅图解收尾与跨天快照、账号隔离、跨周和恢复。")


if __name__=="__main__":main()

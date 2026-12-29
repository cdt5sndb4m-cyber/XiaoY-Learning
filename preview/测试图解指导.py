"""Synthetic accounts only. Coach notes do not belong to the graded history."""
import json,secrets,tempfile,urllib.error
from pathlib import Path

from 测试图解情境 import START,SEND,REVIEW
from 测试图解回忆 import app,req,run,stop,actors,PLAN,OPEN,SUBMIT,DAY,SAMPLE,key,both
import 图解指导 as coach
import 图解情境 as scenes

READ,SAVE,COMMIT,PAUSE=["/api/picture/coach-"+x for x in ("open","save","commit","pause")]
NOTE=dict(mentor="teacher",goal="检查容量，再看有没有多移。",keep="你先找到了空位。",prompt="",delay=1)
ANSWER=dict(judgment="第一盒装不下。",reason="第一盒最多十支笔，九加二已经是十一支了。",support="memory")
EVIDENCE=dict(result="found",quote="最多十支笔",note="下次画一排格子。")


def content():
    cases=scenes.catalogue()
    refs=coach.catalogue()
    assert {q["id"] for q in cases}==set(refs) and len(refs)==23
    for q in cases:
        proof=coach.reference(q)
        assert proof["goal"] and proof["reason"] and len(proof["items"])==3
        assert all(t["label"] and t["value"] for t in proof["items"])
        assert coach.reference(q|dict(ask="变动题面")) is None


def seed_scene(b,lesson=SAMPLE["lesson"],choice="ask"):
    # Mock the first wait only on the isolated server.
    initial=app.now()
    card=req(b,PLAN,SAMPLE|dict(lesson=lesson))
    app.now=lambda:initial+DAY
    ref=dict(id=card["id"])
    row=req(b,OPEN,ref)
    values=["1"]*len(row["labels"])
    for v in (values,values,["先看需要满足的条件。"]):
        row=req(b,SUBMIT,key(row)|dict(values=v,unsure=False))
    assert row["stage"]=="done"
    req(b,READ,ref,expected=400)
    scenario=req(b,START,ref)
    req(b,READ,ref,expected=400)
    values=["移一支笔。","我先找空位置。"] if "画室" in scenario["prompt"] else ["右缸还剩五条。","我先看左缸缺几条。"]
    solution=req(b,SEND,key(scenario)|dict(support="help",values=values))
    if choice:
        solution=req(b,REVIEW,ref|dict(revision=solution["revision"],reflection=choice))
    return ref,solution


def race(b,payload):
    def send(_):
        try:return req(b,COMMIT,payload)
        except urllib.error.HTTPError as e:
            assert e.code==409
    a,z=both(send)
    assert bool(a)!=bool(z)
    return a or z


def check(b):
    dashboard=lambda:req(b,"/api/dashboard")["picture_coach"]
    report=lambda offset:req(b,"/api/weekly",dict(offset=offset))["picture_coach"]
    ref,scene=seed_scene(b)
    moment=app.now()
    view=lambda:req(b,READ,ref)
    assert len(dashboard()["items"])==1 and not dashboard()["win"]
    assert req(b,"/api/dashboard")["today"]["practice"]==dict(picture=1,scene=1,retry=0,checked=0,lab=0,shelf=0)
    start=view()
    assert start["stage"]=="prepare" and start["choice"]=="ask" and start["suggestion"]
    assert start["original"]["support"]=="help" and "example" not in start
    for role in ("teacher","content","super"):
        for url in (READ,SAVE,COMMIT,PAUSE):req(b,url,ref,role=role,expected=403)
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    user=dict(username="other_coach",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",user|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",user,None)[1]["Set-Cookie"].split(";",1)[0]
    for url in (READ,SAVE,COMMIT,PAUSE):req(b,url,key(start) if url!=READ else ref,role="peer",expected=400)
    assert not req(b,"/api/dashboard",role="peer")["picture_coach"]["items"]
    req(b,READ,ref|dict(extra=1),expected=400)
    changed=req(b,REVIEW,ref|dict(revision=start["revision"],reflection="explain"))
    assert not dashboard()["items"]
    req(b,SAVE,key(start)|dict(values=NOTE),expected=409)
    req(b,REVIEW,ref|dict(revision=changed["revision"],reflection="ask"))
    start=view()
    for invalid in (dict(goal=" "),dict(mentor=""),dict(delay=True),dict(delay=7),dict(goal="字"*401),
                    dict(prompt="题"*1001),dict(goal="a\x00"),dict(keep=1),dict(extra=[]),dict(mentor=False)):
        req(b,COMMIT,key(start)|dict(values=NOTE|invalid),expected=400)
    req(b,PAUSE,key(start)|dict(paused=1),expected=400)
    draft=req(b,SAVE,key(start)|dict(values=NOTE))
    assert view()==draft and draft["draft"]==NOTE
    req(b,REVIEW,ref|dict(revision=start["revision"],reflection="practice"),expected=409)
    paused=req(b,PAUSE,key(draft)|dict(paused=True))
    assert paused["paused"] and dashboard()["items"][0]["paused"]
    plan=race(b,key(paused)|dict(values=NOTE))
    assert not plan["paused"] and plan["stage"]=="wait" and plan["due"]==moment+DAY
    def blind(row):
        assert not {"original","example","suggestion","plan","ask","attempt"}&row.keys()
        assert not any(t in app.j(row) for t in (NOTE["goal"],NOTE["keep"],scene["draft"][1]))
    blind(plan)
    req(b,COMMIT,key(plan)|dict(values=ANSWER),expected=409)
    app.now=lambda:moment-1
    assert view()["stage"]=="clock"
    req(b,SAVE,key(plan)|dict(values=ANSWER),expected=409)
    app.now=lambda:moment+DAY-1
    assert view()==plan
    app.now=lambda:moment+DAY
    due=view()
    assert due["stage"]=="try" and due["prompt"]==scene["solution"]["ask"] and due["context"]==scene["prompt"]
    blind(due)
    for invalid in (dict(judgment=" "),dict(reason=True),dict(reason="字"*601),dict(support="independent")):
        req(b,COMMIT,key(due)|dict(values=ANSWER|invalid),expected=400)
    saved=req(b,SAVE,key(due)|dict(values=ANSWER))
    assert saved==view() and saved["draft"]==ANSWER
    blind(saved)
    assert not any(req(b,"/api/dashboard")["today"]["practice"].values())
    req(b,COMMIT,key(due)|dict(values=ANSWER),expected=409)
    # The original week and the new practice week can be different.
    app.now=lambda:moment+8*DAY
    verify=race(b,key(saved)|dict(values=ANSWER))
    assert verify["stage"]=="check" and verify["attempt"]==ANSWER and verify["plan"]==NOTE
    assert verify["example"]==coach.catalogue()["scene.ten"] and verify["original"]==start["original"]
    assert report(0)[0]["stage"]=="check" and not report(1)
    assert req(b,"/api/dashboard")["today"]["practice"]==dict(picture=0,scene=0,retry=1,checked=0,lab=0,shelf=0)
    for invalid in (dict(result=True),dict(result=""),dict(quote=""),dict(quote="我先找空位置。"),
                    dict(quote=NOTE["goal"]),dict(note="一"*401),dict(result="unclear")):
        req(b,COMMIT,key(verify)|dict(values=EVIDENCE|invalid),expected=400)
    checking=req(b,SAVE,key(verify)|dict(values=EVIDENCE))
    assert view()==checking and checking["draft"]==EVIDENCE
    done=race(b,key(checking)|dict(values=EVIDENCE))
    assert done["stage"]=="done" and done==view()
    assert req(b,"/api/dashboard")["today"]["practice"]["checked"]==1
    assert report(0)[0]["marked"] and not dashboard()["items"] and dashboard()["win"]["marked"]
    for url in (COMMIT,SAVE,PAUSE):
        req(b,url,key(done)|dict(values=EVIDENCE),expected=409)
    for info in (req(b,"/api/dashboard"),req(b,"/api/weekly",dict(offset=0)),req(b,"/api/export")):
        for secret in (NOTE["goal"],NOTE["keep"],ANSWER["reason"],EVIDENCE["note"]):
            assert secret not in app.j(info)
    assert req(b,START,ref)["draft"]==scene["draft"]
    other,previous=seed_scene(b,choice="practice")
    second=req(b,READ,other)
    assert second["draft"]["mentor"]=="self" and not dashboard()["win"]
    custom=scenes.catalogue()[2]["prompt"]
    retry=req(b,COMMIT,key(second)|dict(values=NOTE|dict(delay=0,mentor="Dot",prompt=custom)))
    blind(retry)
    assert retry["stage"]=="try" and retry["prompt"]==custom and not retry["context"]
    check=req(b,COMMIT,key(retry)|dict(values=ANSWER|dict(support="seen")))
    assert not check["example"] and check["plan"]["mentor"]=="Dot"
    closed=req(b,COMMIT,key(check)|dict(values=dict(result="unclear",quote="",note="还想问一下。")))
    assert closed["stage"]=="done" and not dashboard()["win"]["marked"]
    assert not req(b,"/api/dashboard")["attempt_count"] and not req(b,"/api/dashboard")["today"]["answers"]
    # A mentor-supplied prompt must no longer be advertised as unseen.
    record=req(b,PLAN,SAMPLE|dict(lesson=scenes.catalogue()[2]["lesson"]))
    app.now=lambda:moment+10*DAY
    row=req(b,OPEN,dict(id=record["id"]))
    vals=["2"]*len(row["labels"])
    for v in (vals,vals,["逐项核对。"]):
        row=req(b,SUBMIT,key(row)|dict(values=v,unsure=False))
    assert req(b,START,dict(id=row["id"]))["stage"]=="empty"
    snap=req(b,"/api/backup/create",dict(confirm=True),role="super")
    copy=req(b,"/api/backup/restore",dict(id=snap["id"],confirm=True),role="super")["copy"]
    return copy,[(ref,done),(other,closed)]


def main():
    content()
    old=app.now
    with tempfile.TemporaryDirectory(prefix="xy-coach-") as folder:
        db=Path(folder)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:copy,entries=check(b)
        finally:stop(s,t);app.now=old
        restored=db.parent/"恢复副本"/copy/app.backup.BASE
        for role in ("super","content","learner","teacher"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:
            for ref,done in entries:assert req(b,READ,ref)==done
        finally:stop(s,t)
    print("PASS 图解指导、23 个追问图解、授权隔离、反馈草稿、定时隐藏、并发首答、摘录依据、换周回看、私库恢复。")


if __name__=="__main__":main()

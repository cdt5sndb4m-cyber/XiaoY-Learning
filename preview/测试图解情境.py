"""Isolated transfer exercises after a picture reconstruction."""
from pathlib import Path
import json,secrets,sqlite3,tempfile,urllib.error
import 图解情境 as scene
import 再讲验证 as trial
from 测试图解回忆 import app,req,run,stop,actors,PLAN,OPEN,SUBMIT,DAY,SAMPLE,key,both

START,SAVE,SEND,REVIEW=["/api/picture/scene"+x for x in ("","-save","-submit","-review")]


def content():
    cases=scene.catalogue()
    lessons=json.loads(Path("图解索引.json").read_text(encoding="utf-8"))["lessons"]
    assert len(cases)==len({x["id"] for x in cases})==len({trial.fingerprint(x) for x in cases})==23
    assert {x["lesson"] for x in cases}==set(lessons)
    sources={trial.fingerprint(dict(prompt=e["cue"])) for k in lessons.values() for e in k["examples"]}
    for path in Path("内容").glob("*.json"):
        obj=json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(obj,dict):
            sources.update(trial.fingerprint(q) for q in obj.get("records",[]) if "prompt" in q)
    for x in cases:
        assert trial.fingerprint(x) not in sources and x["ask"] and x["reason"] and len(x["items"]) in (2,3)
        assert all(part["value"] and part["label"] for part in x["items"])
        assert all(0<=x["step"]<len(e["questions"]) for e in lessons[x["lesson"]]["examples"])
    # Previously seen prompts from papers, unfinished work, offline packs, discards and submitted examples.
    c=sqlite3.connect(":memory:")
    try:
        c.executescript("""CREATE TABLE attempt(snapshot TEXT);CREATE TABLE offline_pack(snapshot TEXT);
            CREATE TABLE guide_inquiry(scenario TEXT);CREATE TABLE discarded_prompt(question_id TEXT,fingerprint TEXT);
            CREATE TABLE picture_case(case_id TEXT,fingerprint TEXT);""")
        name=cases[0]["lesson"]
        def choice():return scene.candidate(c,name,lessons[name])
        assert choice()==cases[0]
        q=dict(id="different",prompt="  "+cases[0]["prompt"].replace("9","９")+"  ")
        for table in ("attempt","offline_pack"):
            c.execute("INSERT INTO "+table+" VALUES(?)",(json.dumps([q]),))
            assert choice()==cases[1]
            c.execute("DELETE FROM "+table)
        c.execute("INSERT INTO guide_inquiry VALUES(?)",(q["prompt"],))
        assert choice()==cases[1]
        trial.remember(c,[cases[1]])
        assert choice() is None
    finally:c.close()


def check(b):
    moment=app.now()
    app.now=lambda:moment
    def complete():
        nonlocal moment
        row=req(b,PLAN,SAMPLE)
        ref=dict(id=row["id"])
        req(b,START,ref,expected=400)
        moment+=DAY
        row=req(b,OPEN,ref)
        for values in (["1","4","13"],["2","3","13"],["另一盒要减少四枚。"]):
            row=req(b,SUBMIT,key(row)|dict(values=values,unsure=False))
        return ref
    ref=complete()
    for role in ("super","content","teacher"):
        for route in (START,SAVE,SEND,REVIEW):req(b,route,ref,role=role,expected=403)
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    user=dict(username="scene_peer",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",user|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",user,None)[1]["Set-Cookie"].split(";",1)[0]
    a,z=both(lambda _:req(b,START,ref))
    assert a==z and a["stage"]=="scene" and "画室" in a["prompt"]
    assert not {"solution","anchor","reason","ask","graphic","previous"}&set(a)
    req(b,START,ref,role="peer",expected=400)
    assert req(b,"/api/dashboard",role="peer")["picture_cases"]==[]
    second=complete()
    req(b,START,second,expected=409)
    req(b,REVIEW,ref|dict(revision=0,reflection="ask"),expected=400)
    base=key(a)|dict(support="memory",values=["移一支，还剩五支。","第一盒只空一个位置。"])
    for bad in (dict(values=["","有理由"]),dict(values=["答案","  "]),dict(values=[False,"x"]),dict(values=["y","z"*601]),dict(support="ok"),dict(revision=False)):
        req(b,SEND,base|bad,expected=400)
    draft=req(b,SAVE,base)
    assert draft["draft"]==base["values"] and req(b,START,ref)==draft
    req(b,SEND,base,expected=409)
    dash=req(b,"/api/dashboard")
    assert dash["picture_cases"]==[ref|dict(skill="凑十加法")] and base["values"][1] not in app.j(dash)
    def race(_):
        try:return req(b,SEND,base|key(draft))
        except urllib.error.HTTPError as exc:
            assert exc.code==409
            return None
    assert sum(bool(x) for x in both(race))==1
    done=req(b,START,ref)
    assert done["stage"]=="solution" and done["solution"]["graphic"]["a"]==9
    assert done["anchor"]["first"]=="1" and done["anchor"]["revised"]=="2"
    req(b,SAVE,base|dict(revision=done["revision"]),expected=409)
    reviewed=req(b,REVIEW,ref|dict(revision=done["revision"],reflection="ask"))
    assert reviewed["reflection"]=="ask" and reviewed["draft"]==base["values"]
    req(b,REVIEW,ref|dict(revision=done["revision"],reflection="practice"),expected=409)
    assert req(b,OPEN,ref)["scene"]=="solution"
    dash=req(b,"/api/dashboard")
    assert not dash["picture_cases"] and not dash["attempt_count"] and not dash["today"]["answers"]
    assert base["values"][1] not in app.j(req(b,"/api/export"))
    weekly=req(b,"/api/weekly",dict(offset=0))
    assert base["values"][1] not in app.j(weekly)
    other=req(b,START,second)
    assert other["prompt"]!=a["prompt"] and "水族馆" in other["prompt"]
    req(b,SEND,key(other)|dict(values=["五条","左边移入三条"],support="seen"))
    third=complete()
    assert req(b,START,third)["stage"]=="empty"
    assert req(b,START,ref)==reviewed
    snap=req(b,"/api/backup/create",{"confirm":True},role="super")
    copy=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")["copy"]
    return ref,reviewed,copy


def refresh_race(b):
    # Closing a result refreshes the dashboard while a second tab can start the next round.
    from concurrent.futures import ThreadPoolExecutor
    import threading
    requests=0
    with ThreadPoolExecutor(max_workers=2) as pool:
        for _ in range(16):
            gate=threading.Barrier(2)
            def run_task(i):
                gate.wait(timeout=5)
                return req(b,PLAN,SAMPLE) if i else req(b,"/api/dashboard")
            dashboard,card=list(pool.map(run_task,range(2)))
            assert len(dashboard["pictures"])<=1
            assert req(b,"/api/dashboard")["pictures"]==[card]
            req(b,"/api/picture/cancel",key(card))
            requests+=1
    return requests


def stress(db,b):
    # Keep a dashboard-like master reader alive until after the picture write.
    with app.db_open(db) as reader:
        reader.execute("BEGIN")
        reader.execute("SELECT COUNT(*) FROM account").fetchone()
        card=req(b,PLAN,SAMPLE)
        assert req(b,"/api/dashboard")["pictures"]==[card]
        req(b,"/api/picture/cancel",key(card))
    print("PASS master reader and concurrent pairs",refresh_race(b),flush=True)


def main():
    content()
    clock=app.now
    with tempfile.TemporaryDirectory(prefix="xy-scene-") as folder:
        db=Path(folder)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:
            stress(db,b)
            ref,reviewed,copy=check(b)
        finally:stop(s,t);app.now=clock
        restored=db.parent/"恢复副本"/copy/app.backup.BASE
        for role in ("super","content","learner","teacher"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:assert req(b,START,ref)==reviewed
        finally:stop(s,t)
    print("PASS 21 个知识点、23 个情境、排重、作答前隐藏、并发首答、回看、自评、用尽、权限及恢复。")


if __name__=="__main__":main()

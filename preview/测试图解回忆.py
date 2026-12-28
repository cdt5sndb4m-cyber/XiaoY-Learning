"""Real HTTP and synthetic accounts. No production data or outside network."""
from concurrent.futures import ThreadPoolExecutor
import json,secrets,tempfile,urllib.error
from pathlib import Path
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop

DAY=86400
PLAN,OPEN,SAVE,SUBMIT,CANCEL=["/api/picture/"+x for x in ("plan","open","save","submit","cancel")]
SAMPLE=dict(lesson="math/凑十加法",example=0,edition=1)


def key(d):
    return {k:d[k] for k in ("id","stage","revision")}


def both(fn):
    with ThreadPoolExecutor(max_workers=2) as pool:return list(pool.map(fn,range(2)))


def compare_rounds(b,initial,other):
    now=app.now()
    def submit(row,values,**extra):
        return req(b,SUBMIT,key(row)|dict(values=values,unsure=False)|extra)
    def view(card):
        return req(b,OPEN,dict(id=card["id"]))
    assert initial["support"]=="unknown" and initial["previous"] is None
    assert "previous" not in other
    req(b,PLAN,dict(previous=other["id"],example=1),expected=400)
    fixed=submit(other,["4","3","13"])
    assert "previous" not in fixed
    second=submit(fixed,["换到六就需要补四。"])
    prev=second["previous"]
    assert prev["kind"]=="switch" and prev["first_at"]==initial["first_at"]
    assert prev["steps"][0]["right"]=="2" and prev["steps"][0]["first"]["value"]=="1"
    assert second["original"]["questions"][0]["right"]=="4"
    req(b,PLAN,dict(previous=initial["id"],example=1),expected=409)
    request=dict(previous=second["id"],example=1)
    req(b,PLAN,request,role="peer",expected=400)
    req(b,PLAN,request|dict(example=True),expected=400)
    app.now=lambda:now-1
    req(b,PLAN,request,expected=409)
    app.now=lambda:now
    a,z=both(lambda _:req(b,PLAN,request))
    assert a==z and a["due"]==now+DAY and "previous" not in view(a)
    req(b,PLAN,request|dict(example=0),expected=409)
    app.now=lambda:now+DAY
    first=view(a)
    assert first["stage"]=="first" and "previous" not in first and "right" not in app.j(first)
    values=["4","3","13"]
    for bad in [True,None,{},"guess"]:
        req(b,SAVE,key(first)|dict(values=values,support=bad),expected=400)
    draft=req(b,SAVE,key(first)|dict(values=values,support="help"))
    assert view(a)==draft and draft["support"]=="help"
    req(b,SUBMIT,key(first)|dict(values=values,support="memory",unsure=False),expected=409)
    changed=req(b,SAVE,key(draft)|dict(values=values,support="memory"))
    assert changed["revision"]>draft["revision"] and view(a)["support"]=="memory"
    locked=submit(changed,values)
    assert locked["support"]=="memory" and "previous" not in locked
    req(b,SUBMIT,key(locked)|dict(values=values,support="help",unsure=False),expected=400)
    third=submit(submit(locked,values),["先找空位，再算剩下的个数。"])
    assert third["support"]=="memory" and third["previous"]["kind"]=="same"
    assert third["previous"]["first_at"]==second["first_at"]
    assert all(not x["first"]["same"] and x["revised"]["same"] for x in third["previous"]["steps"])
    assert view(initial)==initial and view(second)==second
    assert "previous" not in app.j(req(b,"/api/weekly",dict(offset=0))["pictures"])
    req(b,OPEN,dict(id=third["id"]),role="peer",expected=400)
    return third


def alignment():
    import sqlite3
    import 图解回忆 as picture
    catalogue=json.loads(Path("图解索引.json").read_text(encoding="utf-8"))["lessons"]
    c=sqlite3.connect(":memory:")
    c.row_factory=sqlite3.Row
    try:
        c.executescript(picture.SCHEMA)
        for name,book in catalogue.items():
            examples=book["examples"]
            for i in range(2):
                ts=(i+1)*DAY
                values=picture.packed([q["right"] for q in examples[i]["questions"]])
                uid=secrets.token_hex(16)
                c.execute("""INSERT INTO picture_recall(id,lesson,example,snapshot,created,due,updated,
                    first,first_at,revision_text,revised_at,explanation,finished)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",(uid,name,i,picture.packed(book),ts-DAY,ts,ts,values,ts,values,ts,"好",ts))
            current=picture.entry(c,dict(id=uid))
            result=picture.previous(c,current)
            left={q["label"]:q["right"] for q in examples[0]["questions"]}
            expected=[(i,left[q["label"]]) for i,q in enumerate(examples[1]["questions"]) if q["label"] in left]
            assert [(x["index"],x["right"]) for x in result["steps"]]==expected
            assert picture.previous(c,dict(current)|dict(created=DAY-1))=={"kind":"time"}
            assert picture.previous(c,dict(current)|dict(snapshot="{}"))=={"kind":"changed"}
    finally:c.close()


def check(b):
    start=app.now()
    app.now=lambda:start
    catalogue=json.loads(Path("图解索引.json").read_text(encoding="utf-8"))
    assert len(catalogue["lessons"])==21
    for lesson,info in catalogue["lessons"].items():
        assert len(info["examples"])==2 and lesson.split("/")[1]==info["skill"]
        for ex in info["examples"]:
            assert all(q["right"] in q["options"] for q in ex["questions"])
    for bad in [dict(lesson="unknown"),dict(edition=True),dict(example=2),dict(example=False),dict(id="fake")]:
        req(b,PLAN,SAMPLE|bad,expected=400)
    for role in ("teacher","content","super"):
        for url in (PLAN,OPEN,SAVE,SUBMIT,CANCEL):req(b,url,SAMPLE,role=role,expected=403)
    a,z=both(lambda _:req(b,PLAN,SAMPLE))
    assert a==z and a["stage"]=="waiting" and a["due"]==start+DAY
    req(b,PLAN,SAMPLE|dict(example=1),expected=409)
    req(b,CANCEL,key(a))
    req(b,OPEN,dict(id=a["id"]),expected=400)
    a=req(b,PLAN,SAMPLE)
    ident=dict(id=a["id"])
    get=lambda:req(b,OPEN,ident)
    assert req(b,"/api/dashboard")["pictures"]==[a]
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    user=dict(username="picture_peer",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",user|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",user,None)[1]["Set-Cookie"].split(";",1)[0]
    req(b,OPEN,ident,role="peer",expected=400)
    req(b,CANCEL,key(a),role="peer",expected=400)
    assert req(b,"/api/dashboard",role="peer")["pictures"]==[]
    app.now=lambda:start+DAY-1
    req(b,SUBMIT,key(a)|dict(values=["2","3","13"],unsure=False),expected=409)
    assert "cue" not in get()
    app.now=lambda:start+DAY
    d=get()
    assert d["stage"]=="first" and d["labels"]==["移几枚","还剩几枚","一共几枚"]
    assert not set(("first","rule","original","other","ask","explanation"))&set(d) and "right" not in app.j(d)
    assert "options" not in app.j(d)
    for values in ([],["2"],["2",True,"13"],["x"*101,"3","10"]):
        req(b,SAVE,key(d)|dict(values=values),expected=400)
    first=["1","4","13"]
    saved=req(b,SAVE,key(d)|dict(values=first))
    assert saved==get() and saved["draft"]==first
    req(b,CANCEL,key(saved),expected=409)
    req(b,SAVE,key(d)|dict(values=first),expected=409)
    req(b,SUBMIT,key(saved)|dict(values=first,unsure=True),expected=400)
    def race(_):
        try:return req(b,SUBMIT,key(saved)|dict(values=first,unsure=False))
        except urllib.error.HTTPError as exc:
            assert exc.code==409
            return None
    assert len(list(filter(bool,both(race))))==1
    locked=get()
    assert locked["stage"]=="revise" and [x["same"] for x in locked["first"]]==[False,False,True]
    assert not locked["draft"] and "other_cue" not in locked
    req(b,SUBMIT,key(locked)|dict(values=["2","","13"],unsure=False),expected=400)
    fix=req(b,SUBMIT,key(locked)|dict(values=["2","3","13"],unsure=False))
    assert fix["first"]==locked["first"] and all(x["same"] for x in fix["revised"])
    assert "other" not in fix and fix["other_cue"].startswith("6 + 7")
    note="先移四枚补到十，七枚里就剩三枚。"
    saved=req(b,SAVE,key(fix)|dict(values=[note]))
    assert saved==get()
    req(b,SUBMIT,key(saved)|dict(values=[" "],unsure=False),expected=400)
    done=req(b,SUBMIT,key(saved)|dict(values=[note],unsure=False))
    assert done["stage"]=="done" and done["explanation"]==note and done["first"]==locked["first"]
    req(b,SAVE,key(done)|dict(values=["改写"]),expected=409)
    dash=req(b,"/api/dashboard")
    assert not dash["pictures"] and not dash["attempt_count"] and not dash["today"]["answers"]
    assert dash["picture_win"]==dict(id=a["id"],skill="凑十加法") and note not in app.j(dash)
    report=req(b,"/api/weekly",dict(offset=0))
    assert report["pictures"][0]["id"]==a["id"] and not report["answers"]
    assert note not in app.j(report) and note not in app.j(req(b,"/api/export"))
    second=req(b,PLAN,SAMPLE|dict(example=1))
    assert second["id"]!=a["id"]
    midnight=((start+DAY+28800)//DAY+1)*DAY-28800
    app.now=lambda:midnight-1
    assert req(b,"/api/dashboard")["picture_win"]==dash["picture_win"]
    app.now=lambda:midnight
    assert not req(b,"/api/dashboard")["picture_win"]
    app.now=lambda:start+8*DAY
    assert req(b,"/api/weekly",dict(offset=1))["pictures"][0]["id"]==a["id"]
    assert get()==done
    second=req(b,OPEN,dict(id=second["id"]))
    empty=key(second)|dict(values=["","",""],unsure=False)
    req(b,SUBMIT,empty,expected=400)
    unsure=req(b,SUBMIT,empty|dict(unsure=True))
    assert all(not x["value"] for x in unsure["first"]) and unsure["stage"]=="revise"
    third=compare_rounds(b,done,unsure)
    snapshot=req(b,"/api/backup/create",{"confirm":True},role="super")
    copy=req(b,"/api/backup/restore",{"id":snapshot["id"],"confirm":True},role="super")["copy"]
    return done,third,copy


def main():
    alignment()
    clock=app.now
    with tempfile.TemporaryDirectory(prefix="xy-picture-") as folder:
        db=Path(folder)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:done,third,copy=check(b)
        finally:stop(s,t)
        restored=db.parent/"恢复副本"/copy/app.backup.BASE
        for role in ("super","content","learner","teacher"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:
            for row in (done,third):assert req(b,OPEN,dict(id=row["id"]))==row
        finally:
            stop(s,t)
            app.now=clock
    print("PASS 图解预约、24 小时边界、空图、草稿、并发、首次锁定、订正、换例、周报、权限、跨轮首答、21 组栏位匹配、帮助记录与恢复。")


if __name__=="__main__":main()

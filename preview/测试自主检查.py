"""Synthetic, time-shifted method checks on isolated learner accounts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import secrets
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop
from 测试把握核对 import practice,choice,details,START as SELF
from 测试分步提示 import save,reveal,finish
from 测试复习效果 import move

BASE="/api/method/"
OPEN,PLAN,BEGIN,STOP,REVIEW=[BASE+x for x in ("open","plan","start","stop","review")]
DAY=86400
RULE="先确认要转换的方向，再用相反方向核对一遍。"
NEXT="先看清字母的顺序，再把每一对大小写读一遍。"
TEXT="题目要找小写。M 对应 m，反过来 m 的大写是 M。"
PROOF="反过来 m 的大写是 M"


def seed(db,b,pack=True):
    paper=practice(b,"基础英语")
    req(b,"/api/draft/save",choice(paper,1,3))
    finish(b,paper,1,1)
    fix=req(b,SELF,details(paper)|dict(mentor="Dot",criterion=RULE))
    save(b,fix,0,0,"我先看要找什么。a 变成 A，把 A 还原也得到 a。")
    finish(b,fix,1,0)
    if pack:
        for name in ("apply_basics","retell_trials","delayed_transfer"):
            req(b,"/api/course/import",dict(course_id=name),role="content")
    return fix["attempt_id"]


def view(b,aid,n=0):
    return req(b,OPEN,dict(source_id=aid,round=n))


def cmd(d):
    return {k:d[k] for k in ("source_id","round","token")}


def review(d):
    return cmd(d)|dict(reviewer="指导老师",support="没有其他帮助",verdict="原文能看出",
        field="final_reason",quote=PROOF,note="明确从小写反向检查了大写。",decision="继续练",adjust="",days=1)


def confirm(db,b):
    aid=seed(db,b,False)
    key=dict(source_id=aid,round=0)
    action=key|dict(mentor="Dot",method=RULE,days=1)
    assert view(b,aid)["supply"]=="missing"
    for role in ("teacher","content","super"):
        for path,data in ((OPEN,key),(PLAN,action),(BEGIN,key),(REVIEW,key),(STOP,key)):
            req(b,path,data,role=role,expected=403)
    for bad in (dict(round=True),dict(days=True),dict(days=0),dict(method=" "),dict(mentor="他人"),dict(score=1)):
        req(b,PLAN,action|bad,expected=400)
    req(b,OPEN,dict(source_id="other",round=0),expected=400)
    d=req(b,PLAN,action)
    old=cmd(d)
    req(b,PLAN,action,expected=409)
    req(b,STOP,old)
    d=req(b,PLAN,action|dict(round=1))
    assert d["round"]==2 and d["state"]=="waiting"
    assert RULE not in app.j(d) and RULE not in app.j(req(b,"/api/dashboard"))
    command=cmd(d)
    req(b,STOP,old,expected=409)
    req(b,BEGIN,command|dict(token="wrong"),expected=409)
    invite=req(b,"/api/account/invite",dict(role="learner"),role="super")
    peer=dict(username="method_peer",password=secrets.token_urlsafe(18))
    req(b,"/api/account/setup",peer|dict(activation=invite["activation"]),role=None)
    actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
    for path,data in ((OPEN,key),(PLAN,action),(STOP,command),(BEGIN,command),(REVIEW,review(d))):
        req(b,path,data,role="peer",expected=400)
    due=d["due"]
    app.now=lambda:due-1
    req(b,BEGIN,command,expected=409)
    app.now=lambda:due
    assert view(b,aid)["state"]=="missing"
    req(b,"/api/course/import",dict(course_id="apply_basics"),role="content")
    assert view(b,aid)["state"]=="ready"
    with ThreadPoolExecutor(max_workers=2) as pool:
        a,z=pool.map(lambda _:req(b,BEGIN,command),range(2))
    assert a["attempt_id"]==z["attempt_id"] and a["reused"]!=z["reused"]
    assert RULE not in app.j(a) and "explanation" not in a["questions"][0]
    assert RULE not in app.j(view(b,aid))
    req(b,STOP,command,expected=409)
    reveal(b,a,0,expected=400)
    save(b,a,0,0,"我先看是要大写还是小写。")
    h=reveal(b,a,1)
    assert h["hint"]["level"]=="method" and h["hint"]["cue"]==RULE
    assert reveal(b,a,1)==h and req(b,BEGIN,command)["guide"]["hint"]["response"]==0
    save(b,a,2,2,TEXT)
    result=finish(b,a,3,2)
    assert result["method"]==dict(source_id=aid,round=2) and result["guide"]["criterion"]==RULE
    assert finish(b,a,3,2)["duplicate"]
    move(db,a,due+1,started=due)
    app.now=lambda:due+5
    req(b,BEGIN,command,expected=409)
    d=view(b,aid)
    assert d["state"]=="correct" and d["blocks"]["before_reason"]=="我先看是要大写还是小写。"
    assert d["blocks"]["final_reason"]==TEXT
    check=review(d)|dict(decision="调整动作",adjust=NEXT)
    for bad in (dict(quote="凭空补写"),dict(field="before_reason"),dict(note=""),dict(days=2),dict(adjust=RULE),
                dict(verdict="证据不足"),dict(quote=""),dict(field="expected"),dict(quote=RULE)):
        req(b,REVIEW,check|bad,expected=400)
    assert view(b,aid)["state"]=="correct"
    first=req(b,REVIEW,check)
    assert first["review"]["label"]=="提醒后有依据" and first["latest"]==3
    req(b,REVIEW,check,expected=409)
    d=view(b,aid)
    assert d["state"]=="waiting" and NEXT not in app.j(d)
    assert RULE not in app.j(req(b,"/api/dashboard"))
    assert NEXT not in app.j(req(b,"/api/export"))
    req(b,"/api/course/import",dict(course_id="retell_trials"),role="content")
    app.now=lambda:d["due"]
    paper=req(b,BEGIN,cmd(d))
    assert NEXT not in app.j(paper) and paper["questions"][0]["id"]=="yxverify.case"
    reason="先比顺序 b、d，再读 B、D，顺序和字母都对应。"
    save(b,paper,0,1,reason)
    finish(b,paper,1,1)
    move(db,paper,d["due"],started=d["due"])
    d=view(b,aid)
    assert d["method"]==NEXT and "before_reason" not in d["blocks"] and not d["hinted"]
    check=review(d)|dict(quote="先比顺序 b、d",note="先检查了顺序。",decision="结束",days=0)
    proof=req(b,REVIEW,check)
    assert proof["review"]["label"]=="未请求提醒，有依据"
    assert not req(b,"/api/dashboard")["methods"]
    assert req(b,"/api/weekly",dict(offset=0))["methods"][0]["label"]=="未请求提醒，有依据"
    assert view(b,aid,2)["review"]==first["review"]
    req(b,REVIEW,check,expected=409)
    snap=req(b,"/api/backup/create",{"confirm":True},role="super")
    copy=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")["copy"]
    with app.db_open(db) as c:q=next(x for x in app.latest(c) if x["id"]=="yxverify.case")
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="method-revision",
                              records=[q|dict(version=2,prompt="换版测试")]),role="content")
    assert view(b,aid)["state"]=="archived"
    return aid,proof,copy


def limited(db,b):
    aid=seed(db,b)
    data=req(b,PLAN,dict(source_id=aid,round=0,mentor="自主练习",method=RULE,days=3))
    app.now=lambda:data["due"]
    a=req(b,BEGIN,cmd(data))
    req(b,"/api/draft/discard",dict(attempt_id=a["attempt_id"],revision=0))
    p=req(b,BEGIN,cmd(data))
    assert p["questions"][0]["id"]!=a["questions"][0]["id"]
    finish(b,p,0,1)
    move(db,p,data["due"],started=data["due"])
    item=view(b,aid)
    assert not item["blocks"]
    req(b,REVIEW,review(item),expected=400)
    payload=review(item)|dict(field="",quote="",verdict="还没用上")
    req(b,REVIEW,payload,expected=400)
    req(b,REVIEW,payload|dict(verdict="证据不足",note="没有留下依据。"))
    next_round=view(b,aid)
    app.now=lambda:next_round["due"]
    p=req(b,BEGIN,cmd(next_round))
    assert p["questions"][0]["id"]=="yxwide.case"
    save(b,p,0,1,TEXT)
    reveal(b,p,1)
    finish(b,p,2,1)
    move(db,p,next_round["due"],started=next_round["due"])
    data=review(next_round)|dict(days=0,decision="结束")
    req(b,REVIEW,data,expected=400)
    checked=req(b,REVIEW,data|dict(field="before_reason",decision="继续练",days=7))
    assert checked["review"]["label"]=="提醒前有依据"
    upcoming=view(b,aid)
    app.now=lambda:upcoming["due"]
    assert view(b,aid)["state"]=="used"
    with app.db_open(db) as c:q=next(x for x in app.latest(c) if x["id"]=="yxverify.case")
    req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="method-blank",records=[
        q|dict(id="new.case",prompt="原来是小写字母 b、d，按左右顺序改写为大写是哪一组？")]),role="content")
    a=req(b,BEGIN,cmd(upcoming))
    req(b,"/api/submit",dict(attempt_id=a["attempt_id"],revision=0,answers={}))
    move(db,a,upcoming["due"],started=upcoming["due"])
    item=view(b,aid)
    assert item["state"]=="blank"
    check=review(item)|dict(days=0,decision="结束",quote="",field="",verdict="还没用上",note="未作答。")
    req(b,REVIEW,check,expected=400)
    assert req(b,REVIEW,check|dict(verdict="证据不足"))["label"]=="证据不足"
    assert req(b,"/api/dashboard")["methods"]==[]


def short_answer(db,b):
    def grade(p,score):
        q=p["questions"][0]
        actors.grade(b,dict(schema_version=1,type="reviews",batch_id=secrets.token_hex(12),records=[dict(
            attempt_id=p["attempt_id"],question_id=q["id"],question_version=q["version"],score=score,
            feedback="检查例子是否能支撑条件。")]))
    p=practice(b,"逻辑与表达")
    original="先举例说明。"
    req(b,"/api/draft/save",choice(p,original,3))
    finish(b,p,1,original)
    grade(p,1)
    method="先明确条件，再举一个符合条件的例子。"
    fix=req(b,SELF,details(p)|dict(mentor="指导老师",criterion=method))
    finish(b,fix,0,"先说清条件。比如要解释顺序，就标出每一步的先后。")
    aid=fix["attempt_id"]
    assert view(b,aid)["state"]=="retry_first"
    grade(fix,fix["questions"][0]["points"])
    d=req(b,PLAN,dict(source_id=aid,round=0,mentor="指导老师",method=method,days=7))
    app.now=lambda:d["due"]
    t=req(b,BEGIN,cmd(d))
    assert t["questions"][0]["type"]=="short"
    early="先说明判断条件，再看例子。"
    save(b,t,0,early,"我先列出所有需要核实的地方。")
    reveal(b,t,1)
    final="如果要解释规则，可以用遵守和不遵守规则的例子来对照。"
    save(b,t,2,final,early)
    finish(b,t,3,final)
    move(db,t,d["due"],started=d["due"])
    assert view(b,aid)["state"]=="pending" and view(b,aid)["blocks"]["before_answer"]==early
    data=review(d)|dict(quote=early,decision="结束",days=0,note="提醒前的简答已经提到条件。")
    req(b,REVIEW,data,expected=409)
    grade(t,2)
    assert view(b,aid)["state"]=="wrong" and view(b,aid)["blocks"]["final_answer"]==final
    req(b,REVIEW,data,expected=400)
    req(b,REVIEW,data|dict(field="final_answer",quote="检查例子是否能支撑条件。"),expected=400)
    assert req(b,REVIEW,data|dict(field="before_answer"))["label"]=="提醒前有依据"
    app.now=lambda:d["due"]+7*DAY
    assert any(r["source_id"]==aid for r in req(b,"/api/weekly",dict(offset=1))["methods"])


def main():
    clock=app.now
    with tempfile.TemporaryDirectory(prefix="xiaoy-method-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:aid,proof,copy=confirm(db,b)
        finally:stop(s,t)
        restored=db.parent/"恢复副本"/copy/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(restored),role]=actors.creds[str(db),role]
        s,t,b=run(restored)
        try:assert view(b,aid)==proof
        finally:stop(s,t)
        app.now=clock
        other=db.parent/"extra"/"synthetic.sqlite3"
        other.parent.mkdir()
        s,t,b=run(other)
        try:
            limited(other,b)
            app.now=clock
            short_answer(other,b)
        finally:
            stop(s,t)
            app.now=clock
    print("PASS 自主检查、提醒锁定、原文核对、多轮调整、缺证、简答实批、跨周、并发、私库权限和恢复。")


if __name__=="__main__":main()

"""Learner-only question, explanation and evidence. Disposable accounts, loopback only."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import tempfile
from 测试学习系统 import app,req,run,stop
from 测试分步提示 import seed,save,reveal,finish,FIRST,FINAL
from 测试指导对照 import start
import 测试鉴权 as actors

MENU="/api/guide/inquiries"
WRITE="/api/guide/inquiry"
ASK=dict(question="  两个半格\n能不能合起来算一个整格？ ",guess="要看题目问的是面积还是个数。")
EXAMPLE=dict(author="指导老师",scenario="一张贴纸只盖了两格的各一半，求覆盖面积和完整格数。",criterion="分别解释两个量怎样计算。")
DRAFT=dict(explanation="我先看要求。",support="独立解释")
EXPLAIN=dict(explanation="面积加起来是一格，但每格都只盖了一半，完整的有零格。",support="独立解释")
REVIEW=dict(reviewer="Dot",verdict="能解释",feedback="区分了求和与逐一判断。",takeaway="我会先圈出要数的对象。")


def submitted(b,p):
    save(b,p,0,1,FIRST)
    reveal(b,p,1)
    save(b,p,2,0,FINAL)
    return finish(b,p,3,0)


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-inquiry-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        try:
            p=seed(b)
            aid=p["attempt_id"]
            def send(cmd,rev,data,expected=200,role="learner",key=aid):
                return req(b,WRITE,dict(action=cmd,attempt_id=key,revision=rev)|data,expected=expected,role=role)
            assert req(b,MENU)==[]
            send("ask",0,ASK,400)
            r=submitted(b,p)
            assert r["score"]==1 and r["guide"]["inquiry"] is None
            other=req(b,"/api/start",dict(mode="practice",count=1,course="方格实验",minutes=10))
            finish(b,other,0,1)
            send("ask",0,ASK,400,key=other["attempt_id"])
            for role in ("teacher","content","super"):
                send("ask",0,ASK,403,role)
                req(b,MENU,role=role,expected=403)
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer=dict(username="inquiry_peer",password=secrets.token_urlsafe(18))
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            for bad in ({"score":1},{"question":" "},{"guess":None},{"question":"a"*801},{"action":[]},{"revision":False}):
                send("ask",0,ASK|bad,400)
            send("example",0,EXAMPLE,400)
            before=req(b,"/api/export")
            with ThreadPoolExecutor(max_workers=2) as pool:
                one,two=pool.map(lambda _:send("ask",0,ASK),range(2))
            assert one==two and one["revision"]==1 and one["question"]==ASK["question"]
            assert req(b,MENU)[0]["attempt_id"]==aid
            assert req(b,MENU,role="peer")==[]
            send("ask",1,ASK,400,"peer")
            send("ask",0,ASK|{"guess":""},409)
            send("example",1,EXAMPLE|dict(scenario="  "+p["questions"][0]["prompt"]+"\n"),400)
            send("example",1,EXAMPLE|dict(author="管理员"),400)
            send("explain",1,EXPLAIN,400)
            assert send("example",1,EXAMPLE)["stage"]=="ready"
            send("ask",2,ASK,400)
            send("review",2,REVIEW,400)
            assert send("draft",2,DRAFT)["revision"]==3
            send("example",3,EXAMPLE|dict(criterion="改了标准"),400)
            send("explain",2,EXPLAIN,409)
            answer=send("explain",3,EXPLAIN)
            assert answer==send("explain",3,EXPLAIN) and answer["stage"]=="explained"
            send("draft",4,DRAFT,400)
            send("explain",4,DRAFT,400)
            send("review",4,REVIEW|dict(feedback=""),400)
            send("review",4,REVIEW|dict(takeaway=""),400)
            d=req(b,"/api/dashboard")
            assert d["inquiries"]==dict(total=1,pending=1) and ASK["question"] not in app.j(d)
            done=send("review",4,REVIEW)
            assert done["stage"]=="reviewed" and done==send("review",4,REVIEW)
            changed=send("review",5,REVIEW|dict(reviewer="自己",verdict="证据不足"))
            assert changed["revision"]==6 and changed["explanation"]==EXPLAIN["explanation"]
            assert req(b,"/api/dashboard")["inquiries"]==dict(total=1,pending=0)
            after=req(b,"/api/export")
            for data in (before,after):data.pop("generated")
            assert before==after
            detail=req(b,"/api/results/"+aid)
            assert detail["score"]==1 and detail["guide"]["hint"]["reasoning"]==FIRST
            assert detail["guide"]["inquiry"]==changed
            plain=start(b,"逻辑与表达","diagnose",qid="logic-001")
            assert finish(b,plain,0,"待批简答")["pending"]==1
            second=plain["attempt_id"]
            send("ask",0,ASK|dict(guess=""),key=second)
            send("example",1,EXAMPLE,400,key=second)
            assert [x["attempt_id"] for x in req(b,MENU)]==[second,aid]
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:stop(s,t)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        s,t,b=run(copy)
        try:
            assert req(b,"/api/results/"+aid)["guide"]["inquiry"]==changed
            assert req(b,"/api/dashboard")["inquiries"]==dict(total=2,pending=1)
        finally:stop(s,t)
    print("PASS 追问原话、新例查重、首次解释锁定、手记、并发、权限、备份与评分隔离。")


if __name__=="__main__":main()

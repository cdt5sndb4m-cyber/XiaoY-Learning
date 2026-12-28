"""Synthetic HTTP checks. Only the local test server's clock is advanced."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import tempfile
import 测试鉴权 as actors
from 测试学习系统 import app,req,run,stop
from 测试追问 import seed,submitted,EXAMPLE,EXPLAIN,WRITE

DAY=86400
OPEN="/api/guide/recall/open"
SAVE="/api/guide/recall"
ASK=dict(question="两个半格能合起来算一格吗？判断时应该先看什么？",guess="先看题目要求。")
REVIEW=dict(reviewer="指导老师",verdict="能解释",feedback="说清了可以相加的前提。再想想有一角露出来时怎么判断。",
            takeaway="先看问的是面积还是完整格数。求面积可以把两半相加，数整格要逐个检查是否完全盖住。")
ANSWER=dict(answer="加起来是一个格子的面积。我记得要看是不是全部盖住。",support="独立解释")
CHECK=dict(reviewer="Dot",outcome="漏了关键条件",detail="我只说了看是否盖住，漏了先分清要数什么。",
           correction="先区分面积和完整格数。求面积可以相加，数整格时每格都要完全被盖住，露出一角也不算。",days=1)


def fixture(b):
    p=seed(b)
    aid=p["attempt_id"]
    submitted(b,p)
    for rev,(action,values) in enumerate((("ask",ASK),("example",EXAMPLE),("explain",EXPLAIN),("review",REVIEW))):
        row=req(b,WRITE,dict(attempt_id=aid,revision=rev,action=action)|values)
        assert row["revision"]==rev+1
    return aid


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-recall-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        s,t,b=run(db)
        clock=app.now
        try:
            req(b,OPEN,{"attempt_id":None},expected=400)
            when=clock()
            app.now=lambda:when
            aid=fixture(b)
            def read(role="learner",expected=200):
                return req(b,OPEN,{"attempt_id":aid},role=role,expected=expected)
            def send(cmd,n,rev,fields=None,expected=200,role="learner"):
                return req(b,SAVE,dict(action=cmd,attempt_id=aid,round=n,revision=rev)|(fields or {}),
                           expected=expected,role=role)
            def dash():return req(b,"/api/dashboard")["recall"]
            before=req(b,"/api/export")
            start=read()
            assert start["anchor"]==when and start["due_at"]==when+DAY and start["state"]=="waiting"
            assert not dash()["due"] and dash()["upcoming"]==when+DAY
            for role in ("super","content","teacher"):
                read(role,403)
                send("submit",1,1,ANSWER,403,role)
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer=dict(username="recall_peer",password=secrets.token_urlsafe(18))
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            read("peer",400)
            send("peek",1,1,expected=400,role="peer")
            when+=200
            req(b,WRITE,dict(attempt_id=aid,action="review",revision=3)|REVIEW)
            assert read()["anchor"]==start["anchor"]
            changed=REVIEW|dict(feedback="有具体理由，还要指出哪一个条件改变了。")
            req(b,WRITE,dict(attempt_id=aid,action="review",revision=4)|changed)
            assert read()["anchor"]==when and read()["revision"]==2
            when+=DAY-1
            send("submit",1,2,ANSWER,400)
            send("draft",1,2,dict(answer="先试"),400)
            send("peek",1,2,expected=400)
            assert dash()["due"]==0
            when+=1
            due=read()
            assert dash()["due"]==1 and due["state"]=="due" and due["question"]==ASK["question"]
            assert not any(k in due for k in ("history","basis","criterion","feedback","takeaway","correction"))
            blocked=req(b,"/api/results/"+aid)["guide"]["inquiry"]
            assert blocked["stage"]=="recall"
            for v in (ASK["guess"],EXAMPLE["criterion"],EXPLAIN["explanation"],changed["feedback"],REVIEW["takeaway"]):
                assert v not in app.j(due) and v not in app.j(blocked)
            for bad in ({"due_at":0},{"submitted":0},{"round":True},{"support":[]},{"answer":"  "},{"answer":"a"*1601}):
                send("submit",1,2,ANSWER|bad,400)
            send("check",1,2,CHECK,400)
            send("submit",1,1,ANSWER,409)
            draft=send("draft",1,2,dict(answer="  我记得\n面积能相加。 ",support="独立解释"))
            assert draft["draft_support"]=="独立解释"
            assert draft==read() and draft["revision"]==3 and draft["draft"].startswith("  ")
            req(b,WRITE,dict(attempt_id=aid,action="review",revision=5)|REVIEW,expected=400)
            assert req(b,"/api/results/"+aid)["guide"]["inquiry"]["stage"]=="recall"
            when+=3791
            with ThreadPoolExecutor(max_workers=2) as pool:
                left,right=pool.map(lambda _:send("submit",1,3,ANSWER),range(2))
            assert left==right and left["state"]=="check" and dash()["checks"]==1
            proof=left["history"][0]
            assert proof["basis"]["statement"]==REVIEW["takeaway"] and proof["basis"]["feedback"]==changed["feedback"]
            assert proof["answer"]==ANSWER["answer"] and proof["gap"]==DAY+3791
            send("submit",1,4,ANSWER,400)
            send("draft",1,3,dict(answer="别的"),409)
            send("check",1,4,CHECK|{"days":True},400)
            send("check",1,4,CHECK|{"detail":"  "},400)
            when+=123
            saved=send("check",1,4,CHECK)
            assert saved==send("check",1,4,CHECK) and saved["round"]==2 and saved["due_at"]==when+DAY
            assert saved["history"][0]["correction"]==CHECK["correction"]
            req(b,WRITE,dict(attempt_id=aid,action="review",revision=5)|REVIEW)
            assert read()["history"][0]["basis"]["feedback"]==changed["feedback"]
            when+=DAY
            assert "history" not in read() and CHECK["correction"] not in app.j(read())
            seen=send("peek",2,1)
            assert seen==send("peek",2,1) and seen["basis"]["statement"]==CHECK["correction"]
            send("submit",2,1,ANSWER,409)
            send("submit",2,2,ANSWER,400)
            send("submit",2,2,ANSWER|dict(support="看过上次记录"))
            send("check",2,3,CHECK|dict(days=7))
            when+=7*DAY
            missed=send("submit",3,1,dict(answer="",support="暂时想不起"))
            assert missed["history"][0]["gap"]==7*DAY and not missed["history"][0]["answer"]
            send("check",3,2,CHECK|dict(outcome="条件和理由都讲清了"),400)
            ended=send("check",3,2,CHECK|dict(days=0,reviewer="自己"))
            assert ended["state"]=="done" and len(ended["history"])==3
            assert not dash()["due"] and not dash()["checks"] and dash()["upcoming"] is None
            after=req(b,"/api/export")
            for data in (before,after):data.pop("generated")
            assert before==after and req(b,"/api/dashboard")["attempt_count"]==2
            # Model an imported v9 inquiry without a timestamp using the other submitted attempt.
            other=req(b,"/api/results/"+aid)["guide"]["source_id"]
            with app.db_open(actors.paths[db]) as db2:
                db2.execute("""INSERT INTO guide_inquiry(attempt_id,revision,stage,question,guess,criterion,takeaway,feedback,reviewer)
                               VALUES(?,4,'reviewed','另一个问题','','说明条件','先读题','注意单位','自己')""",(other,))
            assert dash()["unplanned"]==1 and req(b,OPEN,{"attempt_id":None})["state"]=="unplanned"
            cmd=dict(attempt_id=other,round=0,revision=4,action="plan")
            scheduled=req(b,SAVE,cmd)
            when+=400
            assert req(b,SAVE,cmd)["anchor"]==when-400 and scheduled["due_at"]==when-400+DAY
            app.now=clock
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:
            app.now=clock
            stop(s,t)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        s,t,b=run(copy)
        try:
            assert read()["history"]==ended["history"]
            assert req(b,OPEN,{"attempt_id":other})["due_at"]==scheduled["due_at"]
            app.now=lambda:when
            resumed=send("resume",3,3,{"days":3})
            assert resumed["round"]==4 and resumed["due_at"]==when+3*DAY
            assert resumed==send("resume",3,3,{"days":3})
            send("resume",3,3,{"days":1},409)
            assert read()["history"]==ended["history"]
            app.now=clock
        finally:stop(s,t)
    print("PASS 隔天再讲、时序边界、旧记录、盲答与回看、并发、三轮对照、权限、评分隔离与恢复。")


if __name__=="__main__":main()

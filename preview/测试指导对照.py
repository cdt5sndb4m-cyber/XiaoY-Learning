"""HTTP tests on disposable learners. Dates are simulated, scores use the real grader."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import secrets
import tempfile
import time

from 测试学习系统 import app,req,run,stop
from 测试知识点 import practice
from 测试复习效果 import move,rate
import 测试鉴权 as actors

COMPARE="/api/guide/compare"
CHECK="/api/guide/check"
DAY=86400


def report(b,aid=None,expected=200,role="learner"):
    return req(b,COMPARE,dict(attempt_id=aid),expected=expected,role=role)


def start(b,course,step,mentor="Dot",task="先说出判断依据，再选择。",qid=None):
    item=next(x for x in req(b,"/api/guide/options") if x["course"]==course and x["action"]["step"]==step
              and (not qid or x["action"]["question_id"]==qid))
    return req(b,"/api/guide/start",dict(action=item["action"],mentor=mentor,task=task,
        criterion="能指出必须满足的条件，并说明为什么要排除反例。"))


def submit(b,paper,answer,thought,support,focus):
    aid=paper["attempt_id"]
    answers={paper["questions"][0]["id"]:answer}
    rev=req(b,"/api/draft/save",dict(attempt_id=aid,revision=0,answers=answers,position=0,reasoning=thought))
    result=req(b,"/api/submit",dict(attempt_id=aid,answers=answers,revision=rev["revision"]))
    req(b,"/api/guide/reflect",dict(attempt_id=aid,revision=0,support=support,focus=focus,detail="个人说明"))
    return result


def seed(db,b):
    t=int(time.time())
    p=start(b,"方格实验","diagnose")
    initial=submit(b,p,1,"我以为只要纸片碰到这个格子就可以算。","独立完成","概念没分清")
    move(db,initial,t-9*DAY)
    fixed=submit(b,start(b,"方格实验","correct","指导老师","圈出题目中的关键条件，用一个反例说明判断依据。"),
                 0,"要看整个格子是否都被盖住。半格还有一部分露在外面。","看过提示","解释不清")
    move(db,fixed,t-8*DAY)
    if app.learning.available():rate(db,b,fixed,t-8*DAY+10,t-2*DAY)
    card=fixed["items"][0]["application"]
    trial=req(b,"/api/skills/apply",app.application.command(card))
    target=trial["questions"][0]["id"]
    applied=req(b,"/api/submit",dict(attempt_id=trial["attempt_id"],answers={target:0}))
    move(db,applied,t-7*DAY)
    if app.learning.available():
        later=submit(b,start(b,"方格实验","due","自主练习","收起笔记，先讲定义，再做题。"),
                     0,"没有完全盖住的方格不计入。","独立完成","能独立讲清")
        move(db,later,t-86400,started=t-86400)
    return initial["attempt_id"],fixed["attempt_id"],applied["attempt_id"]


def main():
    with tempfile.TemporaryDirectory(prefix="xiaoy-compare-") as tmp:
        db=Path(tmp)/"synthetic.sqlite3"
        server,thread,b=run(db)
        try:
            assert report(b)=={"menu":[]}
            for role in ("content","teacher","super"):
                report(b,expected=403,role=role)
                req(b,CHECK,{},expected=403,role=role)
            req(b,COMPARE,dict(attempt_id=None,learner="peer"),expected=400)
            first,anchor,other=seed(db,b)
            initial=report(b,first)
            assert not initial["before"] and initial["transfer"]["state"]=="none" and not initial["reviews"]
            d=report(b,anchor)
            # Rapid tab switches can overlap while the master is also being attached read-only.
            def read(i):
                if i%4==0:assert report(b,anchor)["before"]["attempt_id"]==first
                elif i%4==1:assert req(b,"/api/retention")["rows"]
                elif i%4==2:assert "evidence" in req(b,"/api/weekly",dict(offset=0))
                else:assert "groups" in req(b,"/api/skills",dict(weeks=4))
            with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(read,range(24)))
            assert d["before"]["attempt_id"]==first and "碰到" in d["before"]["reasoning"]
            assert d["practice"]["status"]=="correct" and d["practice"]["reflection"]["support"]=="看过提示"
            assert d["transfer"]["state"]=="failed" and d["transfer"]["answer"]["attempt_id"]==other
            assert "answer" not in d["practice"] and "expected" not in d["practice"]
            if app.learning.available():
                period,=d["reviews"]
                assert period["status"]=="correct" and period["support"]=="独立完成" and period["gap"]>=7*DAY
                assert report(b)["attempt_id"]==period["answer"]["attempt_id"]
            else:assert not d["reviews"]
            report(b,other,400)
            body=dict(attempt_id=anchor,revision=0,reviewer="指导老师",verdict="提示后做到",
                      note="能复述条件，还没有在新情境中应用。",next_task="画图解释两个半格。")
            for change in (dict(revision=False),dict(reviewer="系统"),dict(verdict="已掌握"),dict(score=10),
                           dict(note=" "),dict(next_task="字"*1001),dict(attempt_id=other)):
                req(b,CHECK,body|change,expected=400)
            one=req(b,CHECK,body)
            assert one["revision"]==1 and req(b,CHECK,body)==one
            req(b,CHECK,body|{"note":"未保存的另一份"},expected=409)
            changed=req(b,CHECK,body|{"revision":1,"note":"能说出定义，换题还会混淆。"})
            assert changed["revision"]==2 and report(b,anchor)["check"]==changed
            def follow(action,reject=False,**edits):
                p=dict(action=action,mentor="指导老师",task=changed["next_task"],criterion=d["criterion"],
                       followup=dict(attempt_id=anchor,revision=2))
                return req(b,"/api/guide/start",p|edits,expected=409 if edits or reject else 200)
            opts=req(b,"/api/guide/options")
            action=next(x["action"] for x in opts if x["action"]["question_id"]==d["transfer"]["answer"]["question_id"])
            wrong=next(x["action"] for x in opts if x["course"]=="基础英语")
            follow(action,task="其他要求")
            follow(action,followup=dict(attempt_id=anchor,revision=1))
            follow(wrong,reject=True)
            follow(action,followup=dict(attempt_id=other,revision=2))
            assert not req(b,"/api/dashboard")["drafts"]
            retest=follow(action)
            assert follow(action)["attempt_id"]==retest["attempt_id"]
            assert report(b,anchor)["followups"][0]["answer"] is None
            submit(b,retest,1,"两块半格都没有完全盖住。","独立完成","能独立讲清")
            assert report(b,retest["attempt_id"])["parent"]==dict(anchor_id=anchor,check_revision=2)
            trial,=report(b,anchor)["followups"]
            assert trial["answer"]["status"]=="correct" and trial["support"]=="独立完成"
            req(b,CHECK,body|{"revision":2,"next_task":"核对面积和整格数的差别。"})
            after=report(b,anchor)
            assert after["check"]["revision"]==3 and after["followups"]==[trial]
            # Repetition does not rewrite the selected source, transfer or profile.
            practice(b,"方格实验",[0,1])
            again=report(b,anchor)
            assert again["followups"]==[trial]
            assert all(again[k]==d[k] for k in ("before","practice","transfer","reviews"))
            assert report(b,first)["check"] is None
            assert "能说出定义" not in app.j(req(b,"/api/export"))
            invite=req(b,"/api/account/invite",{"role":"learner"},role="super")
            peer=dict(username="guide_peer",password=secrets.token_urlsafe(18))
            req(b,"/api/account/setup",peer|{"activation":invite["activation"]},role=None)
            actors.cookies[b,"peer"]=actors.call(b,"/api/login",peer,None)[1]["Set-Cookie"].split(";",1)[0]
            assert not report(b,role="peer")["menu"]
            report(b,anchor,400,"peer")
            req(b,CHECK,body,expected=400,role="peer")
            essay=start(b,"逻辑与表达","diagnose",qid="logic-001")
            draft=essay["attempt_id"]
            report(b,draft,400)
            req(b,CHECK,body|{"attempt_id":draft},expected=400)
            pending=submit(b,essay,"先看事实","第一条是理由。","独立完成","其他")
            assert pending["pending"] and report(b,draft)["practice"]["status"]=="pending"
            req(b,CHECK,body|{"attempt_id":draft},expected=400)
            blank=start(b,"基础数学","diagnose")
            bid=blank["attempt_id"]
            req(b,"/api/submit",dict(attempt_id=bid,answers={}))
            assert report(b,bid)["practice"]["status"]=="blank"
            req(b,CHECK,body|{"attempt_id":bid},expected=400)
            with app.db_open(db) as c:
                original=next(q for q in app.latest(c) if q["id"]==d["practice"]["question_id"])
            req(b,"/api/import",dict(schema_version=1,type="questions",batch_id="guide-revision",
                records=[dict(original,version=2,prompt="新版整格题")]),role="content")
            old=report(b,anchor)
            assert old["archived"] and old["transfer"]["state"]=="archived" and old["practice"]==d["practice"]
            snap=req(b,"/api/backup/create",{"confirm":True},role="super")
            restored=req(b,"/api/backup/restore",{"id":snap["id"],"confirm":True},role="super")
        finally:stop(server,thread)
        copy=db.parent/"恢复副本"/restored["copy"]/app.backup.BASE
        for role in ("super","learner","teacher","content"):
            actors.creds[str(copy),role]=actors.creds[str(db),role]
        server,thread,b=run(copy)
        try:
            assert report(b,anchor)==old
        finally:stop(server,thread)
    print("PASS 指导对照、换题失分、延迟复习、自报提示、转记冲突、待批空答、换版、隔离及恢复。")


if __name__=="__main__":main()

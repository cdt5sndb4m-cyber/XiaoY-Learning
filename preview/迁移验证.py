"""One delayed first response on a different prompt after a weekly retry."""
import json
import secrets

import 学习反馈 as learning
import 周报重点 as priority
import 再讲验证 as trial
import 隔天再讲 as recall
import 换题检验 as application
import 指导对照 as comparison
from 学习周报 import state

SCHEMA="""
CREATE TABLE IF NOT EXISTS delayed_transfer(
 practice_id TEXT PRIMARY KEY REFERENCES weekly_focus(practice_id) ON DELETE CASCADE,
 token TEXT NOT NULL UNIQUE, created INTEGER NOT NULL, due INTEGER NOT NULL,
 mentor TEXT NOT NULL, criterion TEXT NOT NULL,
 attempt_id TEXT UNIQUE REFERENCES guidance(attempt_id) ON DELETE SET NULL
);
"""
TASK="先合上旧答卷，试着独立解题。卡住时可以先写下尝试，再请求提示。"
RULE="写出你的判断依据。交卷后再对照之前约定的检查标准。"


def origin(c,aid):
    row=c.execute("SELECT practice_id,criterion FROM delayed_transfer WHERE attempt_id=?",(aid,)).fetchone()
    return dict(row) if row else None


def validate(p,op):
    fields={"practice_id"}
    if op=="plan":fields.update(("days","mentor","criterion"))
    if op in ("cancel","start"):fields.add("token")
    if set(p)!=fields or not recall.valid(p["practice_id"],80):
        raise ValueError("请选择一份本人的周报复练。")
    if "token" in fields and not recall.valid(p["token"],80):
        raise ValueError("请重新打开这次换题。")
    if op=="plan" and (type(p["days"]) is not int or p["days"] not in (1,3,7)
                         or p["mentor"] not in ("Dot","指导老师","自主练习")
                         or not recall.valid(p["criterion"],600)):
        raise ValueError("请选择间隔、指导来源，写下一个可检查的条件，最多 600 字。")


def evaluate(c,aid,qs,results,now,detail=True):
    row=c.execute(priority.PLAN+"WHERE f.practice_id=? AND a.result IS NOT NULL",(aid,)).fetchone()
    if not row:raise ValueError("请从本人的周报中选择已交卷的同题复练。")
    plan=c.execute("SELECT * FROM delayed_transfer WHERE practice_id=?",(aid,)).fetchone()
    old=priority.inspect(c,row,qs,results,now)
    base=dict(practice_id=aid,now=now)
    if plan:
        base.update(token=plan["token"],created=plan["created"],due=plan["due"],mentor=plan["mentor"],
                    attempt_id=plan["attempt_id"])
    if old["state"]=="retell":return base|dict(state="retell",origin=row["origin"])
    papers={r["attempt_id"]:r for r in results}
    practice=papers[aid]
    q=practice["items"][0]
    base.update(course=q["course"],chapter=q["chapter"],skill=q["skill"])
    original=papers[row["source_id"]]
    if old["state"] not in ("wrong","correct"):problem=old["state"]
    elif learning.stamp(original)>=learning.stamp(practice):problem="changed"
    elif practice["submitted"]>now or plan and not practice["submitted"]<=plan["created"]<=now:problem="clock"
    elif not learning.actual(q) or state(q)!="correct":problem="retry_first"
    else:problem=None
    tid=plan["attempt_id"] if plan else None
    if not tid:
        if problem:return base|dict(state=problem)
        status,_=trial.fresh(c,qs,results,q)
        base["supply"]=status
        if not plan:
            if detail:base.update(previous=row["criterion"],source=row["mentor"])
            return base|dict(state="offer")
        return base|dict(state="waiting" if now<plan["due"] else status)
    attempt=c.execute("SELECT started,snapshot FROM attempt WHERE id=?",(tid,)).fetchone()
    target=json.loads(attempt["snapshot"])[0]
    paper=papers.get(tid)
    if learning.key(target) not in {learning.key(x) for x in qs}:problem="archived"
    elif attempt["started"]<plan["due"] or now<attempt["started"]:problem="clock"
    elif paper and (not attempt["started"]<=paper["submitted"]<=now
                    or learning.stamp(paper)<=learning.stamp(practice)):problem="clock"
    elif trial.contested(results,target,tid,paper):problem="changed"
    base["gap"]=attempt["started"]-plan["created"]
    if not paper:return base|dict(state=problem or "draft")
    item=paper["items"][0]
    outcome=state(item) if learning.actual(item) else "blank"
    base.update(state=problem or outcome,submitted=paper["submitted"])
    if detail:
        samples=[old["practice"],comparison.sample(c,practice,q),comparison.sample(c,paper,item)]
        base.update(samples=samples,criterion=plan["criterion"],check=comparison.check(c,tid))
    return base


def dashboard(c,qs,results,now):
    rows=c.execute("""SELECT t.practice_id,a.result IS NOT NULL AS finished
                      FROM delayed_transfer t LEFT JOIN attempt a ON a.id=t.attempt_id
                      ORDER BY finished,json_extract(a.result,'$.submitted_at_ns') DESC,t.due DESC,t.rowid DESC""")
    active=[]
    recent=None
    for row in rows:
        aid=row["practice_id"]
        if row["finished"]:
            if recent is None:recent=aid
        else:active.append(evaluate(c,aid,qs,results,now,False))
    active.sort(key=lambda x:(x["state"] not in ("draft","ready","retell"),x["due"]))
    return active+[evaluate(c,recent,qs,results,now,False)] if recent else active


def week(c,report,qs,results,now):
    """A completed probe stays accessible from either week, even without new retries."""
    links={x["practice_id"]:x for x in report["priority"]["plans"]}
    dates={r["attempt_id"]:priority.day(learning.stamp(r)) for r in results}
    extra=[]
    for aid,tid in c.execute("SELECT practice_id,attempt_id FROM delayed_transfer ORDER BY rowid DESC"):
        if aid not in links and not (tid in dates and report["start"]<=dates[tid]<=report["end"]):continue
        summary=evaluate(c,aid,qs,results,now,False)
        if aid in links:links[aid]["transfer"]=summary
        else:extra.append(summary)
    return extra


def change(c,p,op,qs,results,now,create,open_draft,conflict):
    validate(p,op)
    aid=p["practice_id"]
    data=evaluate(c,aid,qs,results,now,False)
    stale="约定、题版或作答已变化，请重新打开隔天换题。"
    if op=="plan":
        if data["state"]!="offer":raise conflict(stale)
        token=secrets.token_hex(16)
        c.execute("""INSERT INTO delayed_transfer(practice_id,token,created,due,mentor,criterion)
                      VALUES(?,?,?,?,?,?)""",(aid,token,now,now+p["days"]*recall.DAY,p["mentor"],p["criterion"].strip()))
        return evaluate(c,aid,qs,results,now,False)
    if data.get("token")!=p["token"]:raise conflict(stale)
    if op=="cancel":
        if data["attempt_id"]:raise conflict("已经开题，请保留作答记录。")
        c.execute("DELETE FROM delayed_transfer WHERE token=?",(p["token"],))
        return {"cancelled":True}
    if data["state"]=="draft":
        return open_draft(c,"open",{"attempt_id":data["attempt_id"]})|{"reused":True}
    if data["state"]!="ready":raise conflict("尚未到期、没有可用新题或记录已变化，请刷新后核对。")
    source=next(r for r in results if r["attempt_id"]==aid)["items"][0]
    status,q=trial.fresh(c,qs,results,source)
    if status!="ready":raise conflict(stale)
    cards,_=application.choices(c,qs,results)
    card=cards.get(application.group(q))
    tid=create(c,"practice",q["course"],[q],now)["attempt_id"]
    if (card and card["state"]=="ready" and card["source"]==application.ref(aid,learning.key(source))
        and (card["target"]["question_id"],card["target"]["version"])==learning.key(q)):
        c.execute("INSERT INTO application_origin VALUES(?,?,?,?)",(tid,aid,*learning.key(source)))
    c.execute("""INSERT INTO guidance(attempt_id,source_id,source_question,source_version,mentor,task,criterion,step)
                 VALUES(?,?,?,?,?,?,?,'transfer')""",(tid,aid,*learning.key(source),data["mentor"],TASK,RULE))
    c.execute("UPDATE delayed_transfer SET attempt_id=? WHERE practice_id=?",(tid,aid))
    return open_draft(c,"open",{"attempt_id":tid})|{"reused":False}

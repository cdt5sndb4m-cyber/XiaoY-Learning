"""One learner-selected task, anchored to a graded first response after a retelling."""
from datetime import datetime,timedelta
import secrets

import 学习反馈 as learning
import 学习周报 as weekly
import 指导对照 as comparison
import 隔天再讲 as recall
import 再讲验证 as trial

SCHEMA="""
CREATE TABLE IF NOT EXISTS weekly_focus(
 id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES recall_trial(attempt_id),
 week TEXT NOT NULL, due TEXT NOT NULL, kind TEXT NOT NULL, mentor TEXT NOT NULL,
 task TEXT NOT NULL, criterion TEXT NOT NULL, created INTEGER NOT NULL,
 practice_id TEXT UNIQUE REFERENCES guidance(attempt_id) ON DELETE SET NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS focus_waiting ON weekly_focus((1)) WHERE practice_id IS NULL;
"""

ORDER=("gap","wrong","help","reason")


def day(stamp):
    return datetime.fromtimestamp(stamp//10**9,weekly.ZONE).date().isoformat()


def next_week(now):
    today=datetime.fromtimestamp(now,weekly.ZONE).date()
    return (today+timedelta(days=7-today.weekday())).isoformat()


def brief(sample,check):
    support=(sample["reflection"] or {}).get("support","未记录")
    out={k:sample[k] for k in ("status","score","points","submitted","attempt_id")}
    out.update(hinted=bool(sample.get("hint")),support=support,reason=bool(sample["reasoning"].strip()))
    if check:out.update(reviewer=check["reviewer"],verdict=check["verdict"])
    return out


def classify(info):
    before=brief(info["practice"],info["check"])
    if before["status"]=="wrong":
        reasons=["gap" if info["outcome"]==recall.OUTCOMES[0] else "wrong"]
    else:
        reasons=[]
        if (before["hinted"] or before["support"] in ("看过提示","对照示范")
            or before.get("verdict")=="提示后做到"):reasons.append("help")
        if not before["reason"]:reasons.append("reason")
    return reasons,before


def inspect(c,row,qs,results,now):
    return trial.inspect_trial(c,row["origin"],row["round"],qs,results,now)


def evidence(row,info,before):
    return dict(source_id=row["source_id"],origin=row["origin"],round=row["round"],
                skill=info["skill"],course=info["course"],prompt=info["practice"]["prompt"],
                question_id=info["target_id"],version=info["target_version"],
                outcome=info["outcome"],reviewer=info["reviewer"],before=before)


PLAN="""SELECT f.*,t.source_id AS origin,t.round,a.result AS finished
        FROM weekly_focus f JOIN recall_trial t ON t.attempt_id=f.source_id
        LEFT JOIN attempt a ON a.id=f.practice_id """


def current(c):
    return c.execute(PLAN+"WHERE a.result IS NULL").fetchone()


def describe(c,row,qs,results,now,summary=False):
    info=inspect(c,row,qs,results,now)
    state=info["state"]
    if state in ("correct","wrong"):state="draft" if row["practice_id"] else "planned"
    out=dict(id=row["id"],state=state,due=row["due"],week=row["week"],practice_id=row["practice_id"])
    if state=="retell":return out|{"origin":row["origin"]}
    today=datetime.fromtimestamp(now,weekly.ZONE).date().isoformat()
    out["scheduled"]=today>=row["due"]
    out.update(skill=info["skill"],mentor=row["mentor"],task=row["task"],criterion=row["criterion"],kind=row["kind"])
    if summary:return out
    reasons,before=classify(info)
    out.update(evidence(row,info,before))
    if row["finished"]:
        paper=next(x for x in results if x["attempt_id"]==row["practice_id"])
        source=next(x for x in results if x["attempt_id"]==row["source_id"])
        after=brief(comparison.sample(c,paper,paper["items"][0]),comparison.check(c,row["practice_id"]))
        out.update(after=after,date=day(learning.stamp(paper)),state="submitted",
                   ordered=learning.stamp(paper)>learning.stamp(source) and info["state"] in ("correct","wrong"))
    elif row["kind"] not in reasons and not row["practice_id"]:
        out["state"]="changed"
    return out


def home(c,qs,results,now):
    row=current(c)
    return describe(c,row,qs,results,now,True) if row else None


def report(c,week,qs,results,now):
    papers={r["attempt_id"]:r for r in results}
    inside=lambda date:week["start"]<=date<=week["end"]
    plans=[]
    taken=set()
    active=None
    for row in c.execute(PLAN+"ORDER BY f.rowid DESC"):
        completed=row["finished"] is not None
        if completed:
            date=day(learning.stamp(papers[row["practice_id"]]))
            if not (inside(date) or inside(row["due"]) or inside(row["week"])):continue
        plan=describe(c,row,qs,results,now)
        if completed:
            if plan["state"]!="retell":plans.append(plan)
        else:active=plan
        if not completed or plan.get("after",{}).get("status")!="blank":taken.add(row["source_id"])
    items=[]
    excluded={}
    graded=0
    for row in c.execute("SELECT source_id AS origin,round,attempt_id AS source_id FROM recall_trial"):
        aid=row["source_id"]
        if aid not in papers or not inside(day(learning.stamp(papers[aid]))):continue
        info=inspect(c,row,qs,results,now)
        status=info["state"]
        if status not in ("correct","wrong"):
            excluded[status]=excluded.get(status,0)+1
            continue
        graded+=1
        reasons,before=classify(info)
        if not reasons or aid in taken:continue
        item=evidence(row,info,before)
        items.append(item|dict(kind=reasons[0],reasons=reasons))
    items.sort(key=lambda x:(ORDER.index(x["kind"]),-x["before"]["submitted"],x["source_id"]))
    return dict(items=items,graded=graded,excluded=excluded,active=active,plans=plans,due=next_week(now))


def change(c,p,qs,results,now,conflict):
    cancel=set(p)=={"cancel"}
    if cancel:
        if not recall.valid(p["cancel"],80):raise ValueError("请指定待取消的任务。")
    elif (set(p)!={"source_id","kind","offset","start","due","mentor","task","criterion"}
          or p["mentor"] not in ("Dot","指导老师","自主练习") or p["kind"] not in ORDER
          or not recall.valid(p["source_id"],80) or not recall.valid(p["task"],1000)
          or not recall.valid(p["criterion"],600)):
        raise ValueError("请选择练习来源，填好动作和验收标准，分别最多 1000 和 600 字。")
    old=current(c)
    if cancel and old and not old["practice_id"] and old["id"]==p["cancel"]:
        c.execute("DELETE FROM weekly_focus WHERE id=?",(old["id"],))
        return {"cancelled":True}
    if cancel or old:raise conflict("当前任务已变化或正在作答，请刷新周报。")
    week=weekly.report(results,qs,p["offset"],now)
    data=report(c,week,qs,results,now)
    if (p["start"]!=week["start"] or data["due"]!=p["due"]
        or not any(x["source_id"]==p["source_id"] and x["kind"]==p["kind"] for x in data["items"])):
        raise conflict("日期、首答或指导记录已变化，请刷新周报后再选。")
    fid=secrets.token_hex(16)
    c.execute("""INSERT INTO weekly_focus(id,source_id,week,due,kind,mentor,task,criterion,created)
                 VALUES(?,?,?,?,?,?,?,?,?)""",(fid,p["source_id"],p["start"],p["due"],p["kind"],
                     p["mentor"],p["task"].strip(),p["criterion"].strip(),now))
    return {"id":fid}


def start(c,p,qs,results,now,create,open_draft,singles,conflict):
    if set(p)!={"id"} or not recall.valid(p["id"],80):raise ValueError("请选择本人的周报任务。")
    row=current(c)
    if row and row["id"]==p["id"]:
        plan=describe(c,row,qs,results,now)
        if plan["state"]=="draft":
            return open_draft(c,"open",dict(attempt_id=row["practice_id"]))|{"reused":True}
        if plan["state"]=="planned":
            original=next(r for r in results if r["attempt_id"]==row["source_id"])
            key=learning.key(original["items"][0])
            q=next(q for q in qs if learning.key(q)==key)
            if singles(c,[q]):raise conflict("此题还有其他单题草稿，请先从今日学习处理原草稿。")
            if now<max(row["created"],original["submitted"]):raise conflict("设备时间早于原记录，请先核对时间。")
            aid=create(c,"practice",q["course"],[q],now)["attempt_id"]
            c.execute("""INSERT INTO guidance(attempt_id,source_id,source_question,source_version,mentor,task,criterion,step)
                         VALUES(?,?,?,?,?,?,?,'focus')""",(aid,row["source_id"],*key,row["mentor"],row["task"],row["criterion"]))
            c.execute("UPDATE weekly_focus SET practice_id=? WHERE id=?",(aid,row["id"]))
            return open_draft(c,"open",dict(attempt_id=aid))|{"reused":False}
    raise conflict("任务、题版或再讲状态已变化，请刷新周报，先完成到期的再讲。")

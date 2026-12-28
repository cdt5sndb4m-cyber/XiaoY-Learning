"""Review one learner-selected intervention and its directly linked evidence."""
import json
import time

import 学习反馈 as learning
import 学习指导 as coaching
import 换题检验 as application
import 复习效果 as retention
import 分步提示 as hints
from 学习周报 import state


SCHEMA="""
CREATE TABLE IF NOT EXISTS guidance_check(
 attempt_id TEXT PRIMARY KEY REFERENCES guidance(attempt_id) ON DELETE CASCADE,
 revision INTEGER NOT NULL, updated INTEGER NOT NULL,
 reviewer TEXT NOT NULL, verdict TEXT NOT NULL, note TEXT NOT NULL, next_task TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS guidance_followup(
 attempt_id TEXT PRIMARY KEY REFERENCES guidance(attempt_id) ON DELETE CASCADE,
 anchor_id TEXT NOT NULL REFERENCES guidance_check(attempt_id), check_revision INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS guidance_followup_origin ON guidance_followup(anchor_id);
"""


def check(c,aid):
    row=c.execute("SELECT * FROM guidance_check WHERE attempt_id=?",(aid,)).fetchone()
    return dict(row) if row else None


def save(c,p,conflict):
    fields=("reviewer","verdict","note","next_task")
    if (set(p)!={"attempt_id","revision",*fields} or not isinstance(p["attempt_id"],str)
        or type(p["revision"]) is not int or p["revision"]<0
        or p["reviewer"] not in ("Dot","指导老师","本人")
        or p["verdict"] not in ("还没做到","提示后做到","能独立做到","证据不足")
        or not isinstance(p["note"],str) or not p["note"].strip() or len(p["note"])>1000
        or not isinstance(p["next_task"],str) or len(p["next_task"])>1000):
        raise ValueError("请选核对来源和结论，写下具体表现。每段最多 1000 字。")
    aid=p["attempt_id"]
    row=c.execute("""SELECT a.result FROM guidance g JOIN attempt a ON a.id=g.attempt_id
                     WHERE g.attempt_id=? AND a.result IS NOT NULL""",(aid,)).fetchone()
    if not row:raise ValueError("请先提交本人的指导练习。")
    q=json.loads(row[0])["items"][0]
    if not learning.actual(q) or state(q)=="pending":
        raise ValueError("空答或待批改的指导练习暂不能记录核对结论。")
    old=check(c,aid)
    clean={name:p[name].strip() for name in fields}
    if old and all(old[k]==v for k,v in clean.items()):return old
    if (old["revision"] if old else 0)!=p["revision"]:
        raise conflict("另一页面已保存新的核对记录。请先保留文字，再刷新本页。")
    c.execute("""INSERT INTO guidance_check VALUES(?,?,?,?,?,?,?) ON CONFLICT(attempt_id)
                 DO UPDATE SET revision=excluded.revision,updated=excluded.updated,reviewer=excluded.reviewer,
                 verdict=excluded.verdict,note=excluded.note,next_task=excluded.next_task""",
              (aid,p["revision"]+1,int(time.time()),*clean.values()))
    return check(c,aid)


def sample(c,paper,q):
    item=retention.evidence(paper,q)
    if not learning.actual(q):item["status"]="blank"
    guide=coaching.for_paper(c,paper["attempt_id"])
    item.update(prompt=q["prompt"],type=q["type"],response=q["response"],options=q.get("options",[]),
                reasoning=guide["reasoning"] if guide else "",reflection=guide["reflection"] if guide else None)
    prediction=c.execute("SELECT level FROM answer_prediction WHERE attempt_id=? AND question_id=?",(paper["attempt_id"],q["id"])).fetchone()
    if prediction:item["confidence_level"]=prediction[0]
    if guide and guide["hint"]:item["hint"]=guide["hint"]
    if q["type"]=="short" and item["status"] in ("correct","wrong"):item["feedback"]=q.get("feedback","")
    return item


def attach(c,reference,aid,action,values,existed,qs,results,conflict):
    """Link only an explicit request for the same unchanged feedback, within the draft transaction."""
    if (not isinstance(reference,dict) or set(reference)!={"attempt_id","revision"}
        or not isinstance(reference["attempt_id"],str) or type(reference["revision"]) is not int):
        raise ValueError("请选择已保存的核对记录。")
    anchor=reference["attempt_id"]
    saved=check(c,anchor)
    if not saved or saved["revision"]!=reference["revision"]:
        raise conflict("核对记录已变化，请回到指导对照刷新后再练。")
    original=coaching.for_paper(c,anchor)
    reviewer=saved["reviewer"] if saved["reviewer"]!="本人" else "自主练习"
    if values!=dict(mentor=reviewer,task=saved["next_task"],criterion=original["criterion"]):
        raise conflict("任务与保存的反馈不一致，请重新带入。")
    source=next(r for r in results if r["attempt_id"]==anchor)
    key=learning.key(source["items"][0])
    allowed={key}
    if key not in {learning.key(q) for q in qs}:
        raise conflict("原指导题目已换版，请重新核对。")
    if key!=(action["question_id"],action["version"]):
        _,checks=application.choices(c,qs,results)
        for entry in checks.values():
            if entry["state"]=="failed" and entry["source"]==application.ref(anchor,key):
                target=entry["target"]
                allowed.add((target["question_id"],target["version"]))
    if (action["question_id"],action["version"]) not in allowed:
        raise conflict("题目与本次指导没有直接关联。")
    if existed:
        old=c.execute("SELECT anchor_id,check_revision FROM guidance_followup WHERE attempt_id=?",(aid,)).fetchone()
        if not old or tuple(old)!=(anchor,saved["revision"]):
            raise conflict("已有其他指导草稿，请先完成原练习。")
        return
    c.execute("INSERT INTO guidance_followup VALUES(?,?,?)",(aid,anchor,saved["revision"]))


def followups(c,papers,anchor):
    rows=[]
    for aid,revision,task in c.execute("""SELECT f.attempt_id,f.check_revision,g.task FROM guidance_followup f
            JOIN guidance g ON f.attempt_id=g.attempt_id WHERE f.anchor_id=? ORDER BY f.rowid DESC""",(anchor,)):
        paper=papers.get(aid)
        row=dict(revision=revision,task=task,answer=None)
        if paper:
            q=paper["items"][0]
            row["answer"]=retention.evidence(paper,q)
            if not learning.actual(q):row["answer"]["status"]="blank"
            reflection=coaching.reflection(c,aid)
            row["hinted"]=hints.requested(c,aid)
            row["support"]=reflection["support"] if reflection else "未记录"
        rows.append(row)
    return rows


def compare(c,qs,results,selected):
    """Compare only the saved source, never the most recent same-skill lookalike."""
    papers={r["attempt_id"]:r for r in results}
    active={learning.key(q) for q in qs}
    menu=[]
    for aid,mentor,step,checked in c.execute("""SELECT g.attempt_id,g.mentor,g.step,k.revision
            FROM guidance g LEFT JOIN guidance_check k ON k.attempt_id=g.attempt_id ORDER BY g.rowid DESC"""):
        if aid not in papers:continue
        paper=papers[aid]
        q=paper["items"][0]
        menu.append(dict(attempt_id=aid,mentor=mentor,step=step,course=q["course"],chapter=q["chapter"],
                         skill=q["skill"],submitted=paper["submitted"],checked=bool(checked)))
    menu.sort(key=lambda x:learning.stamp(papers[x["attempt_id"]]),reverse=True)
    if selected is None:
        if not menu:return {"menu":[]}
        selected=menu[0]["attempt_id"]
    if not isinstance(selected,str) or not any(x["attempt_id"]==selected for x in menu):
        raise ValueError("请从本人已提交的指导练习中选择。")
    g=coaching.for_paper(c,selected)
    current=papers[selected]
    item=current["items"][0]
    key=learning.key(item)
    source=papers.get(g["source_id"])
    source_key=(g["source_question"],g["source_version"])
    before=None
    if source:
        q=next((q for q in source["items"] if learning.key(q)==source_key),None)
        if q:before=sample(c,source,q)
    out=dict(menu=menu,attempt_id=selected,task=g["task"],criterion=g["criterion"],
             before=before,practice=sample(c,current,item),check=check(c,selected),
             archived=key not in active,transfer={"state":"none"},reviews=[])
    out["followups"]=followups(c,papers,selected)
    link=c.execute("SELECT anchor_id,check_revision FROM guidance_followup WHERE attempt_id=?",(selected,)).fetchone()
    if link:out["parent"]=dict(link)
    if before:out["order_uncertain"]=learning.stamp(source)>=learning.stamp(current)
    # A guided transfer is itself the first test. Otherwise only accept a direct application_origin.
    cards,checks=application.choices(c,qs,results)
    card=cards.get(application.group(item))
    anchors=[(selected,key,"practice")]
    linked=checks.get(selected)
    if linked is None:
        linked=next((x for x in checks.values() if x["source"]==application.ref(selected,key)),None)
    if linked:
        aid=linked["target"]["attempt_id"]
        q=papers[aid]["items"][0]
        out["transfer"]=dict(state=linked["state"],answer=sample(c,papers[aid],q),same=aid==selected)
        if aid!=selected and linked["state"] in ("passed","failed"):
            anchors.append((aid,learning.key(q),"transfer"))
    elif card and card["source"]==application.ref(selected,key):
        out["transfer"]={"state":card["state"]}
    grouped=retention.histories(results)
    starts=dict(c.execute("SELECT id,started FROM attempt WHERE result IS NOT NULL"))
    now=int(time.time())
    for aid,k,kind in anchors:
        events=c.execute("""SELECT attempt_id,rated_at,due_at,rating FROM review_event
                            WHERE question_id=? AND version=?""",k).fetchall()
        for period in retention.cycles(grouped[k],events,starts,now):
            if period["source"]["attempt_id"]!=aid:continue
            if k not in active and period["status"] in ("waiting","due"):period["status"]="archived"
            period["kind"]=kind
            if "answer" in period:
                period["hinted"]=hints.requested(c,period["answer"]["attempt_id"])
                rating=coaching.reflection(c,period["answer"]["attempt_id"])
                period["support"]=rating["support"] if rating else "未记录"
            out["reviews"].append(period)
            break
    return out

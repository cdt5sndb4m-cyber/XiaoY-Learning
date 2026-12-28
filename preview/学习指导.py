"""Learner-confirmed guidance. Text is private, never a command or a grading rule."""
import json
import 学习反馈 as learning
import 换题检验 as application
import 复习效果 as retention
import 分步提示 as hints

SCHEMA="""
CREATE TABLE IF NOT EXISTS guidance(
 attempt_id TEXT PRIMARY KEY REFERENCES attempt(id) ON DELETE CASCADE,
 source_id TEXT REFERENCES attempt(id), source_question TEXT NOT NULL, source_version INTEGER NOT NULL,
 mentor TEXT NOT NULL, task TEXT NOT NULL, criterion TEXT NOT NULL, step TEXT NOT NULL,
 reasoning TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS guide_reflection(
 attempt_id TEXT PRIMARY KEY REFERENCES guidance(attempt_id) ON DELETE CASCADE,
 revision INTEGER NOT NULL, focus TEXT NOT NULL, detail TEXT NOT NULL, support TEXT NOT NULL
);
"""


def reflection(c,aid):
    row=c.execute("SELECT revision,focus,detail,support FROM guide_reflection WHERE attempt_id=?",(aid,)).fetchone()
    return dict(row) if row else None


def reflect(c,p,conflict):
    support=p.get("support","未记录")
    if (set(p)-{"support"}!={"attempt_id","revision","focus","detail"} or not isinstance(p["attempt_id"],str)
        or support not in ("未记录","独立完成","看过提示","对照示范")
        or type(p["revision"]) is not int or not isinstance(p["detail"],str) or len(p["detail"])>800
        or p["focus"] not in ("概念没分清","读题漏条件","步骤卡住","解释不清","能独立讲清","其他")):
        raise ValueError("请选择本次复盘情况，说明最多 800 字。")
    aid=p["attempt_id"]
    if not c.execute("""SELECT 1 FROM guidance g JOIN attempt a ON a.id=g.attempt_id
                        WHERE g.attempt_id=? AND a.result IS NOT NULL""",(aid,)).fetchone():
        raise ValueError("请先提交本人的指导练习。")
    old=reflection(c,aid)
    if old and old["focus"]==p["focus"] and old["detail"]==p["detail"] and old["support"]==support:return old
    if (old["revision"] if old else 0)!=p["revision"]:raise conflict("另一页面已更新复盘。请保留文字并重新打开答卷。")
    c.execute("""INSERT INTO guide_reflection VALUES(?,?,?,?,?) ON CONFLICT(attempt_id)
                 DO UPDATE SET revision=excluded.revision,focus=excluded.focus,detail=excluded.detail,support=excluded.support""",
              (aid,p["revision"]+1,p["focus"],p["detail"],support))
    return reflection(c,aid)


def for_paper(c,aid):
    g=c.execute("SELECT * FROM guidance WHERE attempt_id=?",(aid,)).fetchone()
    return dict(g)|{"reflection":reflection(c,aid),"hint":hints.snapshot(c,aid)} if g else None


def overview(c):
    row=c.execute("""SELECT g.*,a.result,a.snapshot FROM guidance g JOIN attempt a ON g.attempt_id=a.id
                     ORDER BY g.rowid DESC LIMIT 1""").fetchone()
    if not row:return None
    g=dict(row)
    q=json.loads(g.pop("snapshot"))[0]
    result=g.pop("result")
    g.update(course=q["course"],chapter=q["chapter"],skill=q["skill"],question_id=q["id"],version=q["version"])
    if result:
        r=json.loads(result)
        item=r["items"][0]
        g["outcome"]=retention.evidence(r,item)
        if not learning.actual(item):g["outcome"]["status"]="blank"
    g.pop("reasoning")
    g["hinted"]=hints.requested(c,g["attempt_id"])
    note=reflection(c,g["attempt_id"])
    if note:g.update(focus=note["focus"],support=note["support"])
    return g


def options(c,qs,results):
    report=retention.report(c,qs,results)
    seen={(x["question_id"],x["version"]):x for x in report["rows"]}
    cards,_=application.choices(c,qs,results)
    items=[]
    for q in qs:
        k=learning.key(q)
        row=seen.get(k)
        card=cards.get(application.group(q))
        step="diagnose"
        target=q
        if row:
            status=row["status"]
            if status in ("pending","tied","uncertain"):step="wait"
            elif status=="due":step="due"
            elif row["latest"]["status"]=="wrong":step="correct"
            elif card and card["source"]["question_id"]==q["id"] and card["state"] in ("ready","draft"):
                step="apply"
                target={"id":card["target"]["question_id"],"version":card["target"]["version"]}
            else:step="explain"
        action=dict(question_id=q["id"],version=q["version"],source_id=row["latest"]["attempt_id"] if row else None,
                    step=step,target_id=target["id"],target_version=target["version"])
        item=dict(course=q["course"],chapter=q["chapter"],skill=q["skill"],action=action)
        if row:
            item.update(prompt=q["prompt"],latest=row["latest"],status=row["status"],
                        timeline=row["timeline"],periods=row["periods"],errors=row["errors"])
        items.append(item)
    items.sort(key=lambda x:(x["action"]["step"]!="due",-x.get("latest",{}).get("submitted",0),
                             x["course"]!="基础英语",x["course"],x["chapter"],x["skill"]))
    return items

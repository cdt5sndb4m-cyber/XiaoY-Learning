"""One learner-owned question and worked example per submitted guided exercise."""
import json
import 隔天再讲 as recall
from 换题检验 import stem

SCHEMA="""
CREATE TABLE IF NOT EXISTS guide_inquiry(
 attempt_id TEXT PRIMARY KEY REFERENCES guidance(attempt_id) ON DELETE CASCADE,
 revision INTEGER NOT NULL, stage TEXT NOT NULL,
 question TEXT NOT NULL, guess TEXT NOT NULL,
 author TEXT, scenario TEXT, criterion TEXT, explanation TEXT, support TEXT,
 reviewer TEXT, verdict TEXT, feedback TEXT, takeaway TEXT
);
"""

AUTHORS=("Dot","指导老师","自己")
SUPPORT=("独立解释","看过提示","对照过示范")
VERDICTS=("能解释","仍需练习","证据不足")
# Commands own disjoint fields. A submitted explanation never changes on review.
STEPS={
    "ask":((None,"asked"),"asked",{"question":800,"guess":600}),
    "example":(("asked","ready"),"ready",{"author":AUTHORS,"scenario":1200,"criterion":600}),
    "draft":(("ready",),"ready",{"explanation":1600,"support":SUPPORT}),
    "explain":(("ready",),"explained",{"explanation":1600,"support":SUPPORT}),
    "review":(("explained","reviewed"),"reviewed",{"reviewer":AUTHORS,"verdict":VERDICTS,"feedback":1000,"takeaway":600}),
}


def get(c,aid):
    row=c.execute("SELECT * FROM guide_inquiry WHERE attempt_id=?",(aid,)).fetchone()
    return dict(row) if row else None


def menu(c):
    return [dict(row) for row in c.execute("""
        SELECT i.attempt_id,i.stage,json_extract(a.snapshot,'$[0].skill') AS skill,
               json_extract(a.result,'$.submitted') AS submitted,substr(i.question,1,48) AS label
        FROM guide_inquiry i JOIN attempt a ON a.id=i.attempt_id
        ORDER BY i.stage='reviewed',i.rowid DESC""")]


def summary(c):
    return dict(c.execute("""SELECT count(*) AS total,count(*) FILTER(WHERE stage!='reviewed') AS pending
                             FROM guide_inquiry""").fetchone())


def unused(c,scenario):
    key=stem({"prompt":scenario})
    for row in c.execute("SELECT scenario FROM guide_inquiry WHERE scenario IS NOT NULL"):
        if key==stem({"prompt":row[0]}):return False
    for row in c.execute("SELECT snapshot FROM attempt"):
        if any(key==stem(q) for q in json.loads(row[0])):return False
    return True


def save(c,p,conflict,now):
    cmd=p.get("action")
    aid=p.get("attempt_id")
    rev=p.get("revision")
    if (not isinstance(cmd,str) or cmd not in STEPS or not isinstance(aid,str)
        or type(rev) is not int or rev<0):
        raise ValueError("请选择一次指导练习和追问步骤。")
    allowed,target,fields=STEPS[cmd]
    if set(p)!={"action","attempt_id","revision",*fields}:
        raise ValueError("请只填写当前步骤所需的内容。")
    for key,limit in fields.items():
        v=p[key]
        if not isinstance(v,str) or "\0" in v or (not v.strip() and key!="guess"):
            raise ValueError("请填写这一步的必填内容。")
        if isinstance(limit,int):
            if len(v)>limit:raise ValueError(f"有一项超过了 {limit} 字，请精简后保存。")
        elif v not in limit:raise ValueError("请选择有效的来源、帮助情况或核对结论。")
    if not c.execute("""SELECT 1 FROM guidance g JOIN attempt a ON a.id=g.attempt_id
                        WHERE g.attempt_id=? AND a.result IS NOT NULL""",(aid,)).fetchone():
        raise ValueError("请先提交本人的指导练习。")
    old=get(c,aid)
    if old and old["stage"]==target and all(old[k]==p[k] for k in fields):
        return old
    if (old["revision"] if old else 0)!=rev:
        raise conflict("另一页面已更新追问。请先复制未保存的文字，再重新打开。")
    if (old and old["stage"]) not in allowed:
        raise ValueError("这一步已锁定或还未开始，请按顺序完成追问。")
    if cmd=="example":
        if old["explanation"]:raise ValueError("已写下解释，不能替换新例。")
        if old["scenario"]!=p["scenario"] and not unused(c,p["scenario"]):
            raise ValueError("这段题干已出现过。请改变一个关键条件，再用新例验证。")
    values={k:p[k] for k in fields}
    values.update(stage=target,revision=rev+1,attempt_id=aid)
    if old:
        # Column names come only from STEPS.
        assignments=",".join(k+"=:"+k for k in fields)
        c.execute("UPDATE guide_inquiry SET stage=:stage,revision=:revision,"+assignments+
                  " WHERE attempt_id=:attempt_id",values)
    else:
        c.execute("""INSERT INTO guide_inquiry(attempt_id,revision,stage,question,guess)
                     VALUES(:attempt_id,:revision,:stage,:question,:guess)""",values)
    row=get(c,aid)
    if cmd=="review":recall.schedule_review(c,row,now)
    return row

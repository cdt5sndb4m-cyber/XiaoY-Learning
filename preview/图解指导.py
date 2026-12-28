"""Learner-owned notes, practice and evidence after a picture case."""
from datetime import datetime
from pathlib import Path
import json
import 图解情境 as scenes
import 再讲验证 as trial
from 学习周报 import ZONE

DAY=86400
SCHEMA="""
CREATE TABLE IF NOT EXISTS picture_coach(
 picture_id TEXT PRIMARY KEY REFERENCES picture_case(picture_id) ON DELETE CASCADE,
 plan TEXT, planned INTEGER, due INTEGER, example TEXT,
 attempt TEXT, submitted INTEGER, reflection TEXT, checked INTEGER,
 paused INTEGER NOT NULL DEFAULT 0 CHECK(paused IN (0,1)),
 CHECK(planned IS NULL OR (plan IS NOT NULL AND due>=planned)),
 CHECK(submitted IS NULL OR (attempt IS NOT NULL AND due IS NOT NULL AND submitted>=due)),
 CHECK(checked IS NULL OR (reflection IS NOT NULL AND submitted IS NOT NULL AND checked>=submitted))
);
CREATE INDEX IF NOT EXISTS picture_coach_submission ON picture_coach(submitted);
"""

# The version belongs to the original scene. Edits to the self-rating and a coach
# draft on another device must never silently invalidate one another.
JOIN="""SELECT s.picture_id,s.lesson,s.revision,s.reflection AS choice,s.updated,s.submitted AS original_at,
        t.due,t.checked,t.submitted,t.planned,coalesce(t.paused,0) AS paused,
        t.plan IS NOT NULL AS has_plan,t.attempt IS NOT NULL AS has_attempt,
        t.reflection IS NOT NULL AS has_review """
SOURCE=" FROM picture_case s LEFT JOIN picture_coach t ON t.picture_id=s.picture_id "
DETAIL=JOIN+""",s.judgment,s.reason,s.support,s.snapshot,s.case_id,t.plan,t.example,t.attempt,t.reflection """+SOURCE


def need(ok,message="请选择自己的一次情境练习和当前步骤。"):
    if not ok:raise ValueError(message)


def packed(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"))


def catalogue():
    return json.loads(Path(__file__).with_name("图解追问.json").read_text(encoding="utf-8"))


def reference(scene):
    # Never pair a changed or retired question with an older learner snapshot.
    if not any(q==scene for q in scenes.catalogue()):return None
    return catalogue().get(scene["id"])


def brief(row,now):
    if row["checked"] is not None:stage="done"
    elif row["updated"]>now:stage="clock"
    elif row["submitted"] is not None:stage="check"
    elif row["planned"] is None:stage="prepare"
    elif now<row["due"]:stage="wait"
    else:stage="try"
    saved={"prepare":row["has_plan"],"try":row["has_attempt"],"check":row["has_review"]}.get(stage)
    return dict(id=row["picture_id"],skill=row["lesson"].split("/",1)[1],stage=stage,revision=row["revision"],
                origin=row["original_at"],due=row["due"],submitted=row["submitted"],checked=row["checked"],
                paused=bool(row["paused"]),saved=bool(saved),choice=row["choice"])


def dashboard(c,now):
    start=int(datetime.fromtimestamp(now,ZONE).replace(hour=0,minute=0,second=0,microsecond=0).timestamp())
    items=[brief(row,now) for row in c.execute(JOIN+SOURCE+"""
        WHERE s.submitted IS NOT NULL AND t.checked IS NULL
          AND (s.reflection IN ('ask','practice') OR t.picture_id IS NOT NULL)
        ORDER BY s.updated DESC,s.rowid DESC""")]
    items.sort(key=lambda x:(x["paused"],{"try":0,"check":1,"prepare":2,"wait":3,"clock":4}[x["stage"]]))
    completed=c.execute(JOIN+""",t.reflection """+SOURCE+"""
        WHERE t.checked BETWEEN ? AND ? ORDER BY t.checked DESC,t.rowid DESC LIMIT 1""",(start,now)).fetchone()
    win=brief(completed,now)|{"marked":json.loads(completed["reflection"])["result"]=="found"} if completed else None
    return dict(items=items,win=win)


def week(c,report,now):
    start=int(datetime.fromisoformat(report["start"]).replace(tzinfo=ZONE).timestamp())
    end=int(datetime.fromisoformat(report["end"]).replace(tzinfo=ZONE).timestamp())+DAY
    # One row anchored to the retry, even when the picture was first seen weeks earlier.
    return [brief(row,now)|dict(marked=bool(row["checked"] is not None and json.loads(row["reflection"])["result"]=="found"))
            for row in c.execute(JOIN+""",t.reflection """+SOURCE+"""
            WHERE t.submitted>=? AND t.submitted<? ORDER BY t.submitted DESC,t.rowid DESC""",(start,end))]


def entry(c,p):
    uid=p.get("id")
    need(isinstance(uid,str) and len(uid)==32)
    row=c.execute(DETAIL+" WHERE s.picture_id=? AND s.submitted IS NOT NULL",(uid,)).fetchone()
    need(row,"请先完成本人的情境练习。")
    return row


def present(row,now):
    d=brief(row,now)
    step=d["stage"]
    if step in ("wait","clock"):return d
    plan=json.loads(row["plan"]) if row["plan"] else dict(
        mentor="self" if row["choice"]=="practice" else "",keep="",goal="",prompt="",delay=0)
    scene=json.loads(row["snapshot"])
    original=dict(prompt=scene["prompt"],judgment=row["judgment"],reason=row["reason"],support=row["support"])
    if step=="prepare":
        ref=reference(scene)
        return d|dict(original=original,ask=scene["ask"],suggestion=ref["goal"] if ref else None,draft=plan)
    attempt=json.loads(row["attempt"]) if row["attempt"] else dict(judgment="",reason="",support="unknown")
    d.update(prompt=plan["prompt"] or scene["ask"],context=None if plan["prompt"] else scene["prompt"])
    if step=="try":
        return d|dict(draft=attempt)
    check=json.loads(row["reflection"]) if row["reflection"] else dict(result="",quote="",note="")
    return d|dict(original=original,plan=plan,attempt=attempt,planned=row["planned"],draft=check,
                  example=json.loads(row["example"]) if row["example"] else None)


def read(c,p,now):
    need(set(p)=={"id"})
    return present(entry(c,p),now)


def valid(text,size=600):
    return isinstance(text,str) and len(text)<=size and "\x00" not in text and not any(
        0xd800<=ord(ch)<=0xdfff for ch in text)


def validate(fields,spec):
    need(isinstance(fields,dict) and set(fields)==set(spec))
    for key,limit in spec.items():
        value=fields[key]
        if key=="delay":need(type(value) is int and value in limit)
        elif type(limit) is int:
            need(valid(value,limit),f"请填写有效文字，每栏最多 {limit} 字。")
        else:need(isinstance(value,str) and value in limit,"请使用当前页面给出的选项。")


def change(c,p,op,now,conflict):
    row=entry(c,p)
    uid=row["picture_id"]
    need(type(p.get("revision")) is int and isinstance(p.get("stage"),str))
    if (row["revision"]!=p["revision"] or row["updated"]>now or p["stage"]!=brief(row,now)["stage"]):
        raise conflict("记录或时间已变化，请保留未保存的文字，再重新打开。")
    step=p["stage"]
    if step=="done":raise conflict("已保留这次核对，请重新打开回看。")
    c.execute("INSERT OR IGNORE INTO picture_coach(picture_id) VALUES(?)",(uid,))
    if op=="coach-pause":
        need(set(p)=={"id","revision","stage","paused"} and type(p["paused"]) is bool)
        c.execute("UPDATE picture_coach SET paused=? WHERE picture_id=?",(int(p["paused"]),uid))
    else:
        need(op in ("coach-save","coach-commit") and set(p)=={"id","revision","stage","values"})
        submit=op=="coach-commit"
        fields=p["values"]
        if step=="prepare":
            validate(fields,dict(mentor=("","Dot","teacher","self"),keep=400,goal=400,prompt=1000,delay=(0,1)))
            plan=fields.copy()
            if submit:
                need(plan["mentor"] and plan["goal"].strip(),"请选择建议来源，写下一件下次能做出来的事。")
                plan.update({k:plan[k].strip() for k in ("keep","goal","prompt")})
                scene=json.loads(row["snapshot"])
                example=reference(scene) if not plan["prompt"] else None
                if plan["prompt"]:
                    trial.remember(c,[dict(id="picture-coach."+uid,prompt=plan["prompt"])])
                c.execute("""UPDATE picture_coach SET plan=?,planned=?,due=?,example=?,paused=0 WHERE picture_id=?""",
                    (packed(plan),now,now+plan["delay"]*DAY,packed(example) if example else None,uid))
            else:c.execute("UPDATE picture_coach SET plan=? WHERE picture_id=?",(packed(plan),uid))
        elif step=="try":
            validate(fields,dict(judgment=600,reason=600,support=("unknown","memory","help","seen")))
            if submit:
                need(fields["judgment"].strip() and fields["reason"].strip(),"请保留你的判断和理由。还不确定时，可以写下卡住的地方。")
            c.execute("UPDATE picture_coach SET attempt=?,submitted=? WHERE picture_id=?",
                      (packed(fields),now if submit else None,uid))
        elif step=="check":
            validate(fields,dict(result=("","found","unclear"),quote=600,note=400))
            if submit:
                need(fields["result"],"请说明是否在第一遍里找到了依据。")
                fields={k:v.strip() for k,v in fields.items()}
                if fields["result"]=="found":
                    need(fields["quote"] and fields["quote"] in json.loads(row["attempt"])["reason"],
                         "请从这次提交的理由中摘出一句原话。暂时找不到时可以换选「还没找到」。")
                else:
                    need(not fields["quote"],"还没找到时，请让摘录栏留空。")
            c.execute("UPDATE picture_coach SET reflection=?,checked=? WHERE picture_id=?",
                      (packed(fields),now if submit else None,uid))
        else:raise conflict("还没到约定时间，请稍后再试。")
    c.execute("UPDATE picture_case SET revision=revision+1,updated=? WHERE picture_id=?",(now,uid))
    return present(entry(c,p),now)

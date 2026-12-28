"""Optional delayed reconstruction. Separate from the graded answer history."""
from datetime import datetime
import json
from pathlib import Path
import secrets
from 学习周报 import ZONE
import 图解情境 as scenes

DAY=86400
SCHEMA="""
CREATE TABLE IF NOT EXISTS picture_recall(
 id TEXT PRIMARY KEY, lesson TEXT NOT NULL, example INTEGER NOT NULL,
 snapshot TEXT NOT NULL, created INTEGER NOT NULL, due INTEGER NOT NULL,
 revision INTEGER NOT NULL DEFAULT 0, updated INTEGER NOT NULL, draft TEXT,
 first TEXT, first_at INTEGER, revision_text TEXT, revised_at INTEGER,
 explanation TEXT, finished INTEGER
);
CREATE TABLE IF NOT EXISTS picture_support(
 picture_id TEXT PRIMARY KEY REFERENCES picture_recall(id) ON DELETE CASCADE,
 source TEXT NOT NULL CHECK(source IN ('memory','help'))
);
CREATE UNIQUE INDEX IF NOT EXISTS picture_active ON picture_recall(lesson) WHERE finished IS NULL;
"""


def packed(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"))


def require(test,message="请选择自己的图解回忆和当前步骤。"):
    if not test:raise ValueError(message)


def stage(row,now):
    if row["finished"] is not None:return "done"
    if row["updated"]>now:return "clock"
    if row["revised_at"] is not None:return "explain"
    if row["first_at"] is not None:return "revise"
    return "waiting" if now<row["due"] else "first"


def brief(row,now):
    return {k:row[k] for k in ("id","lesson","example","due","revision","finished")}|dict(
        stage=stage(row,now),skill=row["lesson"].split("/",1)[1],saved=row["draft"] is not None)


def dashboard(c,now):
    rows=c.execute("SELECT * FROM picture_recall WHERE finished IS NULL ORDER BY due,rowid")
    cards=[brief(row,now) for row in rows]
    return sorted(cards,key=lambda x:x["stage"] in ("waiting","clock"))


def recent(c,now):
    start=int(datetime.fromtimestamp(now,ZONE).replace(hour=0,minute=0,second=0,microsecond=0).timestamp())
    row=c.execute("""SELECT id,lesson FROM picture_recall WHERE finished BETWEEN ? AND ?
                     ORDER BY finished DESC,rowid DESC LIMIT 1""",(start,now)).fetchone()
    return dict(id=row["id"],skill=row["lesson"].split("/",1)[1]) if row else None


def week(c,report,now):
    start=int(datetime.fromisoformat(report["start"]).replace(tzinfo=ZONE).timestamp())
    end=int(datetime.fromisoformat(report["end"]).replace(tzinfo=ZONE).timestamp())+DAY
    return [brief(row,now)|dict(scene=scenes.status(c,row["id"])) for row in c.execute(
        "SELECT * FROM picture_recall WHERE first_at>=? AND first_at<? ORDER BY first_at DESC,rowid DESC",(start,end))]


def compare(values,questions):
    # Literal agreement is only a reading aid, not grading or a claim of mastery.
    return [dict(value=v,same=(v.strip()==q["right"])) for v,q in zip(values,questions,strict=True)]


def detail(row,now):
    out=brief(row,now)
    step=out["stage"]
    if step in ("waiting","clock"):return out
    book=json.loads(row["snapshot"])
    ex=book["examples"][row["example"]]
    out.update(cue=ex["cue"],labels=[q["label"] for q in ex["questions"]],
               draft=json.loads(row["draft"]) if row["draft"] else None)
    if step=="first":return out
    out.update(original=ex,rule=book["rule"],first=compare(json.loads(row["first"]),ex["questions"]),
               first_at=row["first_at"])
    if step=="revise":return out
    other=book["examples"][1-row["example"]]
    out.update(revised=compare(json.loads(row["revision_text"]),ex["questions"]),
               revised_at=row["revised_at"],other_cue=other["cue"],ask=book["ask"])
    if step=="done":out.update(explanation=row["explanation"],other=other)
    return out


def support(c,uid):
    row=c.execute("SELECT source FROM picture_support WHERE picture_id=?",(uid,)).fetchone()
    return row["source"] if row else "unknown"


def previous(c,row):
    # Only compare the immediately preceding completed round of this skill.
    # The row order also disambiguates submissions made within the same second.
    prior=c.execute("""SELECT * FROM picture_recall WHERE lesson=? AND finished IS NOT NULL
        AND rowid < (SELECT rowid FROM picture_recall WHERE id=?)
        ORDER BY rowid DESC LIMIT 1""",(row["lesson"],row["id"])).fetchone()
    if not prior:return None
    if row["created"]<prior["finished"] or row["first_at"]-prior["finished"]<DAY:
        return {"kind":"time"}
    current=json.loads(row["snapshot"])
    if current!=json.loads(prior["snapshot"]):
        return {"kind":"changed"}
    past=detail(prior,prior["finished"])
    now_questions=current["examples"][row["example"]]["questions"]
    labels=[q["label"] for q in now_questions]
    shared=[]
    for i,label in enumerate(labels):
        if labels.count(label)!=1 or past["labels"].count(label)!=1:continue
        j=past["labels"].index(label)
        shared.append(dict(index=i,first=past["first"][j],revised=past["revised"][j],
                           right=past["original"]["questions"][j]["right"]))
    return dict(kind="same" if row["example"]==prior["example"] else "switch",
                first_at=prior["first_at"],cue=past["cue"],support=support(c,prior["id"]),
                steps=shared,graphic=past["original"]["graphic"])


def present(c,row,now):
    out=detail(row,now)
    if out["stage"] not in ("waiting","clock"):
        out["support"]=support(c,row["id"])
    if out["stage"]=="done":
        out["previous"]=previous(c,row)
        out["scene"]=scenes.status(c,row["id"])
    return out


def entry(c,p):
    require(isinstance(p.get("id"),str) and len(p["id"])==32)
    row=c.execute("SELECT * FROM picture_recall WHERE id=?",(p["id"],)).fetchone()
    require(row is not None)
    return row


def read(c,p,now):
    require(set(p)=={"id"})
    return present(c,entry(c,p),now)


def plan(c,p,now,conflict):
    source=None
    if set(p)=={"previous","example"}:
        source=entry(c,dict(id=p["previous"]))
        require(source["finished"] is not None,"请完成上一轮再预约。")
        p=dict(lesson=source["lesson"],example=p["example"],edition=1)
    require(set(p)=={"lesson","example","edition"} and type(p["example"]) is int and p["example"] in (0,1)
            and type(p["edition"]) is int and isinstance(p["lesson"],str) and len(p["lesson"])<=120)
    latest=c.execute("""SELECT id,finished FROM picture_recall WHERE lesson=? AND finished IS NOT NULL
                        ORDER BY rowid DESC LIMIT 1""",(p["lesson"],)).fetchone()
    if latest and latest["finished"]>now:raise conflict("记录时间异常，请核对设备时间。")
    if source and source["id"]!=latest["id"]:raise conflict("已有更新的一轮，请打开最近完成的记录再约。")
    catalogue=json.loads(Path(__file__).with_name("图解索引.json").read_text(encoding="utf-8"))
    item=catalogue["lessons"].get(p["lesson"])
    require(item and catalogue["edition"]==p["edition"],"图解内容有变，请刷新后重新选择。")
    if source and json.loads(source["snapshot"])!=item:raise conflict("这份图解已更新，请从看图记忆重新选择。")
    existing=c.execute("SELECT * FROM picture_recall WHERE lesson=? AND finished IS NULL",(p["lesson"],)).fetchone()
    if existing:
        if existing["example"]!=p["example"]:raise conflict("这个知识点已有另一幅图待还原，请先完成或取消。")
        return brief(existing,now)
    uid=secrets.token_hex(16)
    c.execute("""INSERT INTO picture_recall(id,lesson,example,snapshot,created,due,updated)
                 VALUES(?,?,?,?,?,?,?)""",(uid,p["lesson"],p["example"],packed(item),now,now+DAY,now))
    return brief(entry(c,dict(id=uid)),now)


def change(c,p,op,now,conflict):
    if op=="plan":return plan(c,p,now,conflict)
    keys={"id","revision","stage"}
    if op!="cancel":keys.add("values")
    if op=="submit":keys.add("unsure")
    if "support" in p:
        require(op in ("save","submit") and p.get("stage")=="first" and p["support"] in ("memory","help","unknown"))
        keys.add("support")
    require(set(p)==keys and type(p["revision"]) is int and isinstance(p["stage"],str)
            and (op!="submit" or type(p["unsure"]) is bool))
    row=entry(c,p)
    step=stage(row,now)
    if row["revision"]!=p["revision"] or step!=p["stage"]:
        raise conflict("其他页面已保存，或步骤有变化。请保留自己的文字，再重新打开。")
    if op=="cancel":
        if step not in ("waiting","first","clock") or row["draft"] or row["first_at"]:
            raise conflict("已经有作答，请保留这份回忆。")
        c.execute("DELETE FROM picture_recall WHERE id=?",(row["id"],))
        return {"cancelled":True}
    if step not in ("first","revise","explain"):raise conflict("还没到时间，或本轮已经完成。")
    items=p["values"]
    length=1 if step=="explain" else len(detail(row,now)["labels"])
    limit=600 if step=="explain" else 100
    require(isinstance(items,list) and len(items)==length and all(
        isinstance(v,str) and len(v)<=limit and "\x00" not in v for v in items),"请按图中各栏填写，不要超过字数限制。")
    before=support(c,row["id"])
    source=p.get("support",before)
    if op=="save":
        value=packed(items) if any(items) or (step=="first" and source!="unknown") else None
        if row["draft"]==value and before==source:return present(c,row,now)
        clause="draft=?"
    else:
        items=[v.strip() for v in items]
        require(p["unsure"]==(step=="first" and not any(items)) and (any(items) or p["unsure"]),
                "请先写下记得的内容。完全想不起时可以明确选择暂时想不起。")
        if step=="revise":require(all(items),"请填写每一步，也可以用自己的话表达。")
        field,stamp={"first":("first","first_at"),"revise":("revision_text","revised_at"),
                     "explain":("explanation","finished")}[step]
        value=items[0] if step=="explain" else packed(items)
        clause=field+"=?,"+stamp+"=?,draft=NULL"
    args=(value,now,now,row["id"]) if op=="submit" else (value,now,row["id"])
    c.execute("UPDATE picture_recall SET "+clause+",revision=revision+1,updated=? WHERE id=?",args)
    if before!=source:
        c.execute("DELETE FROM picture_support WHERE picture_id=?",(row["id"],))
        if source!="unknown":
            c.execute("INSERT INTO picture_support(picture_id,source) VALUES(?,?)",(row["id"],source))
    return present(c,entry(c,p),now)

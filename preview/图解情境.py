"""First attempt in a new setting. The worked example stays in the learner database."""
import json
from pathlib import Path
import 再讲验证 as trial

SCHEMA="""
CREATE TABLE IF NOT EXISTS picture_case(
 picture_id TEXT PRIMARY KEY REFERENCES picture_recall(id), case_id TEXT NOT NULL UNIQUE,
 lesson TEXT NOT NULL, fingerprint TEXT NOT NULL UNIQUE, snapshot TEXT NOT NULL,
 revision INTEGER NOT NULL DEFAULT 0, opened INTEGER NOT NULL, updated INTEGER NOT NULL,
 judgment TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '', support TEXT NOT NULL DEFAULT 'unknown',
 submitted INTEGER, reflection TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS picture_case_active ON picture_case(lesson) WHERE submitted IS NULL;
"""


def require(ok,message="请选择本人的图解情境。"):
    if not ok:raise ValueError(message)


def catalogue():
    return json.loads(Path(__file__).with_name("图解情境.json").read_text(encoding="utf-8"))


def candidate(c,lesson,book):
    # Use the same normalization as the rest of the new-question flows.
    cases=[q for q in catalogue() if q["lesson"]==lesson]
    ids=set()
    prompts={trial.fingerprint({"prompt":x["cue"]}) for x in book["examples"]}
    for uid,digest in c.execute("SELECT question_id,fingerprint FROM discarded_prompt UNION ALL SELECT case_id,fingerprint FROM picture_case"):
        ids.add(uid)
        prompts.add(digest)
    for scenario, in c.execute("SELECT scenario FROM guide_inquiry WHERE scenario IS NOT NULL"):
        prompts.add(trial.fingerprint({"prompt":scenario}))
    for snapshot, in c.execute("SELECT snapshot FROM attempt UNION ALL SELECT snapshot FROM offline_pack"):
        for q in json.loads(snapshot):
            ids.add(q["id"])
            prompts.add(trial.fingerprint(q))
    return next((q for q in cases if q["id"] not in ids and trial.fingerprint(q) not in prompts),None)


def status(c,uid):
    row=c.execute("SELECT submitted FROM picture_case WHERE picture_id=?",(uid,)).fetchone()
    return ("solution" if row["submitted"] is not None else "scene") if row else None


def pending(c):
    return [dict(id=row["picture_id"],skill=row["lesson"].split("/",1)[1]) for row in c.execute(
        "SELECT picture_id,lesson FROM picture_case WHERE submitted IS NULL ORDER BY updated DESC,rowid DESC")]


def show(row,source):
    data=json.loads(row["snapshot"])
    done=row["submitted"] is not None
    out=dict(id=row["picture_id"],skill=row["lesson"].split("/",1)[1],revision=row["revision"],
             stage="solution" if done else "scene",prompt=data["prompt"],support=row["support"],
             saved=bool(row["revision"]),draft=[row["judgment"],row["reason"]])
    if done:
        ex=json.loads(source["snapshot"])["examples"][source["example"]]
        i=data["step"]
        out.update(submitted=row["submitted"],reflection=row["reflection"],solution=data,attached=bool(row["attached"]),
                   anchor=dict(cue=ex["cue"],label=ex["questions"][i]["label"],
                               first=json.loads(source["first"])[i],revised=json.loads(source["revision_text"])[i]))
    return out


def change(c,p,op,now,conflict):
    uid=p.get("id")
    require(isinstance(uid,str) and len(uid)==32)
    source=c.execute("SELECT * FROM picture_recall WHERE id=? AND finished IS NOT NULL",(uid,)).fetchone()
    require(source is not None,"请先完成本人的图解还原和换例解释。")
    def read():
        return c.execute("""SELECT s.*,EXISTS(SELECT 1 FROM picture_coach t WHERE t.picture_id=s.picture_id) AS attached
                            FROM picture_case s WHERE s.picture_id=?""",(uid,)).fetchone()
    row=read()
    if op=="scene":
        require(set(p)=={"id"})
        if row:return show(row,source)
        if now<source["finished"]:raise conflict("请核对设备时间后再开始。")
        lesson=source["lesson"]
        other=c.execute("SELECT picture_id FROM picture_case WHERE lesson=? AND submitted IS NULL",(lesson,)).fetchone()
        if other:raise conflict("这个知识点还有一份新情境草稿，请回到今日学习继续。")
        book=json.loads(source["snapshot"])
        current=json.loads(Path(__file__).with_name("图解索引.json").read_text(encoding="utf-8"))["lessons"].get(lesson)
        if current!=book:raise conflict("图解内容已经更新，请先完成新版的还原。")
        q=candidate(c,lesson,book)
        if not q:
            return dict(stage="empty",skill=book["skill"],id=uid,ask=book["ask"])
        c.execute("""INSERT INTO picture_case(picture_id,case_id,lesson,fingerprint,snapshot,opened,updated)
                     VALUES(?,?,?,?,?,?,?)""",(uid,q["id"],lesson,trial.fingerprint(q),json.dumps(q,ensure_ascii=False),now,now))
        # Opening discloses the prompt, even if the learner never submits a response.
        trial.remember(c,[q])
        return show(read(),source)
    require(row and type(p.get("revision")) is int)
    if row["revision"]!=p["revision"] or row["updated"]>now:
        raise conflict("这份记录已更新或时间有变。请保留自己的文字，再重新打开。")
    if op=="scene-review":
        require(set(p)=={"id","revision","reflection"} and row["submitted"] is not None
                and p["reflection"] in ("explain","practice","ask"))
        c.execute("UPDATE picture_case SET reflection=?,revision=revision+1,updated=? WHERE picture_id=?",
                  (p["reflection"],now,uid))
    else:
        require(op in ("scene-save","scene-submit") and set(p)=={"id","stage","revision","values","support"}
                and p["stage"]=="scene" and p["support"] in ("unknown","memory","help","seen"))
        if row["submitted"] is not None:raise conflict("第一次作答已经保留，请重新打开回看。")
        values=p["values"]
        require(isinstance(values,list) and len(values)==2 and all(isinstance(v,str) and len(v)<=600 and "\x00" not in v for v in values),
                "请分别填写判断和理由，每项最多 600 字。")
        submit=op=="scene-submit"
        if submit:
            require(all(v.strip() for v in values),"请先写下判断和理由。没把握时也可以说明卡在哪里。")
        c.execute("""UPDATE picture_case SET judgment=?,reason=?,support=?,submitted=?,revision=revision+1,updated=?
                     WHERE picture_id=?""",(*values,p["support"],now if submit else None,now,uid))
    return show(read(),source)

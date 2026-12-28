"""Optional pre-submission judgments. No changes to grades, answer exports or scheduling."""
import json
from datetime import datetime

import 学习反馈 as learning
from 学习周报 import state,ZONE
from 隔天再讲 import valid

SCHEMA="""
CREATE TABLE IF NOT EXISTS answer_prediction(
 attempt_id TEXT NOT NULL REFERENCES attempt(id) ON DELETE CASCADE,
 question_id TEXT NOT NULL, version INTEGER NOT NULL,
 level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 3), risk TEXT NOT NULL,
 PRIMARY KEY(attempt_id,question_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_confidence_retry
 ON guidance(source_id,source_question,source_version) WHERE step='calibrate';
"""
ORDER=("miss","unsure","help","other","pending","blank","archived")
TASK="先检查约定的这一步，再作答并写下依据。交卷前重新判断把握。"


def saved(c,aid):
    return {qid:dict(level=level,risk=risk) for qid,level,risk in c.execute(
        "SELECT question_id,level,risk FROM answer_prediction WHERE attempt_id=?",(aid,))}


def prepare(c,p,clean,previous,hinted):
    old=saved(c,p["attempt_id"])
    if "predictions" not in p:
        # Older clients cannot silently carry a prediction to a different answer.
        wanted=old if hinted else {k:v for k,v in old.items() if previous.get(k)==clean.get(k)}
    else:wanted=p["predictions"]
    if not isinstance(wanted,dict) or not set(wanted)<=set(clean):
        raise ValueError("请只记录本份练习中题目的把握。")
    for k,obj in wanted.items():
        if (not isinstance(obj,dict) or set(obj)!={"level","risk"} or type(obj["level"]) is not int
            or not 1<=obj["level"]<=3 or not isinstance(obj["risk"],str) or len(obj["risk"])>180
            or "\0" in obj["risk"]):
            raise ValueError("请选择把握程度，最可能出错的一步最多 180 字。")
        if not hinted and not learning.actual({"response":clean[k]}):
            raise ValueError("请先回答这道题，再记录把握。")
    if hinted and wanted!=old:raise ValueError("提示前的判断已保留，不能事后修改或补填。")
    return wanted,wanted!=old


def write(c,aid,qs,wanted):
    c.execute("DELETE FROM answer_prediction WHERE attempt_id=?",(aid,))
    c.executemany("INSERT INTO answer_prediction VALUES(?,?,?,?,?)",[
        (aid,q["id"],q["version"],wanted[q["id"]]["level"],wanted[q["id"]]["risk"])
        for q in qs if q["id"] in wanted])


def verify(c,aid,clean,conflict):
    # A later revision is allowed after a cue, but never enters the unassisted counts.
    keys=saved(c,aid)
    if not keys or c.execute("SELECT 1 FROM guide_hint WHERE attempt_id=?",(aid,)).fetchone():return
    row=c.execute("SELECT answers FROM practice_draft WHERE attempt_id=?",(aid,)).fetchone()
    prior=json.loads(row[0]) if row else {}
    if any(prior.get(k)!=clean.get(k) for k in keys):
        raise conflict("答案和记录把握时不同，请先保存最新作答，再交卷。")


ROWS="""SELECT p.*,h.attempt_id IS NOT NULL AS hinted,r.support,k.verdict,
           g.reasoning,other.attempt_id AS follow_id
        FROM answer_prediction p
        LEFT JOIN guide_hint h ON h.attempt_id=p.attempt_id
        LEFT JOIN guide_reflection r ON r.attempt_id=p.attempt_id
        LEFT JOIN guidance_check k ON k.attempt_id=p.attempt_id
        LEFT JOIN guidance g ON g.attempt_id=p.attempt_id
        LEFT JOIN guidance other ON other.source_id=p.attempt_id AND other.source_question=p.question_id
          AND other.source_version=p.version AND other.step='calibrate' """


def classify(row,item,current):
    status=state(item) if learning.actual(item) else "blank"
    assisted=bool(row["hinted"] or row["support"] in ("看过提示","对照示范") or row["verdict"]=="提示后做到")
    if learning.key(item) not in current:kind="archived"
    elif status in ("blank","pending"):kind=status
    elif assisted:kind="help"
    elif status=="wrong" and row["level"]==3:kind="miss"
    elif status=="correct" and row["level"]==1:kind="unsure"
    else:kind="other"
    return dict(level=row["level"],kind=kind,status=status,assisted=assisted,hinted=bool(row["hinted"]),
                support=row["support"],explained=bool((row["reasoning"] or "").strip()),follow_id=row["follow_id"])


def decorate(c,result,questions):
    rows={x["question_id"]:x for x in c.execute(ROWS+"WHERE p.attempt_id=?",(result["attempt_id"],))}
    if not rows:return
    current={learning.key(q) for q in questions}
    for item in result["items"]:
        row=rows.get(item["id"])
        if row:item["prediction"]=classify(row,item,current)|dict(risk=row["risk"])


def week(c,report,qs,results):
    current={learning.key(q) for q in qs}
    papers={}
    for paper in results:
        stamp=learning.stamp(paper)
        day=datetime.fromtimestamp(stamp//10**9,ZONE).date().isoformat()
        if report["start"]<=day<=report["end"]:
            for item in paper["items"]:papers[(paper["attempt_id"],item["id"])]=(item,stamp)
    cells=[dict(total=0,correct=0) for _ in range(3)]
    counts={k:0 for k in ORDER}
    records=[]
    for row in c.execute(ROWS):
        key=(row["attempt_id"],row["question_id"])
        if key not in papers:continue
        q,stamp=papers[key]
        x=classify(row,q,current)
        counts[x["kind"]]+=1
        if x["kind"] in ("miss","unsure","other"):
            band=cells[x["level"]-1]
            band["total"]+=1
            band["correct"]+=x["status"]=="correct"
        records.append(x|dict(attempt_id=key[0],question_id=key[1],version=q["version"],skill=q["skill"],
                             course=q["course"],prompt=q["prompt"],submitted=stamp//10**9,
                             score=q["score"],points=q["points"]))
    records.sort(key=lambda x:(ORDER.index(x["kind"]),-x["submitted"],x["question_id"]))
    return dict(records=records,counts=counts,cells=cells)


def validate(p,start=False):
    fields={"attempt_id","question_id","version"}
    if start:fields.update(("mentor","criterion"))
    if (set(p)!=fields or not valid(p["attempt_id"],80) or not valid(p["question_id"],80)
        or type(p["version"]) is not int or not 0<p["version"]<2**63):
        raise ValueError("请选择本人已经记录把握的题目。")
    if start and (p["mentor"] not in ("Dot","指导老师","自主练习") or not valid(p["criterion"],600)):
        raise ValueError("请选择来源，并写下具体的检查动作，最多 600 字。")


def hint_match(sample,q):
    # Only compare after submission, and never award a second score for the pre-cue choice.
    hint=sample.get("hint")
    if (not hint or q["type"]=="short" or q.get("expected") is None or
        not learning.actual({"response":hint["response"]})):return
    value=hint["response"]
    expected=q["expected"]
    sample["hint_match"]=type(value) is type(expected) and value==expected


def review(c,p,qs):
    aid=p["attempt_id"]
    row=c.execute(ROWS+"WHERE p.attempt_id=? AND p.question_id=? AND p.version=?",
                  (aid,p["question_id"],p["version"])).fetchone()
    def get(tid):
        raw=c.execute("SELECT result FROM attempt WHERE id=?",(tid,)).fetchone()
        return json.loads(raw[0]) if raw and raw[0] else None
    r=get(aid)
    if not row or not r:raise ValueError("请从本人的已交卷记录选择一道题。")
    import 指导对照 as comparison
    q=next(item for item in r["items"] if learning.key(item)==(p["question_id"],p["version"]))
    current={learning.key(x) for x in qs}
    before=comparison.sample(c,r,q)
    hint_match(before,q)
    before["prediction"]=classify(row,q,current)|dict(risk=row["risk"])
    out=dict(course=q["course"],skill=q["skill"],before=before)
    tid=row["follow_id"]
    if tid:
        out["guide"]=dict(c.execute("SELECT mentor,criterion FROM guidance WHERE attempt_id=?",(tid,)).fetchone())
        after=get(tid)
        if after:
            item=after["items"][0]
            sample=comparison.sample(c,after,item)
            hint_match(sample,item)
            pred=c.execute(ROWS+"WHERE p.attempt_id=?",(tid,)).fetchone()
            if pred:sample["prediction"]=classify(pred,item,current)|dict(risk=pred["risk"])
            out.update(after=sample,ordered=learning.stamp(r)<learning.stamp(after),check=comparison.check(c,tid))
    return out


def start(c,p,qs,now,create,open_draft,singles,conflict):
    validate(p,True)
    info=review(c,p,qs)
    before=info["before"]
    if before["prediction"]["kind"] in ("archived","blank","pending") or info.get("after"):
        raise conflict("本次记录不能再开自查练习，请重新打开对照。")
    criterion=p["criterion"].strip()
    if info.get("guide"):
        if info["guide"]!=dict(mentor=p["mentor"],criterion=criterion):
            raise conflict("已按另一条要求开题，请重新打开对照继续原草稿。")
        return open_draft(c,"open",dict(attempt_id=before["prediction"]["follow_id"]))|{"reused":True}
    key=(p["question_id"],p["version"])
    q=next(x for x in qs if learning.key(x)==key)
    if singles(c,[q]):raise conflict("同一题还有其他单题草稿，请先从今日学习处理。")
    if now<before["submitted"]:raise conflict("时间早于原答卷，请先核对设备时间。")
    tid=create(c,"practice",q["course"],[q],now)["attempt_id"]
    c.execute("""INSERT INTO guidance(attempt_id,source_id,source_question,source_version,mentor,task,criterion,step)
                 VALUES(?,?,?,?,?,?,?,'calibrate')""",(tid,p["attempt_id"],*key,p["mentor"],TASK,criterion))
    return open_draft(c,"open",dict(attempt_id=tid))|{"reused":False}

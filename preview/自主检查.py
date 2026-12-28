"""Delayed use of a chosen checking action. Mark evidence only in saved learner text."""
import json
import secrets
import 学习反馈 as learning
import 指导对照 as comparison
import 隔天再讲 as recall
import 再讲验证 as trial
import 换题检验 as application
from 学习周报 import state
from 周报重点 import day

SCHEMA="""
CREATE TABLE IF NOT EXISTS method_round(
 source_id TEXT NOT NULL REFERENCES guidance(attempt_id), round INTEGER NOT NULL,
 token TEXT NOT NULL UNIQUE, mentor TEXT NOT NULL, method TEXT NOT NULL,
 created INTEGER NOT NULL, due INTEGER NOT NULL,
 attempt_id TEXT UNIQUE REFERENCES guidance(attempt_id) ON DELETE SET NULL,
 stopped INTEGER, reviewed INTEGER, record TEXT,
 PRIMARY KEY(source_id,round)
);
"""

TASK="先自己作答，再写下你是怎么想的。"
RULE="交卷后核对思路。需要帮助时可以请求提醒。"
FOUND="原文能看出"
UNCLEAR="证据不足"
MENTORS=("自主练习","Dot","指导老师")
SUPPORT=("未核实","没有其他帮助","还得到过帮助")
DECISIONS=("继续练","调整动作","结束")


def origin(c,aid):
    row=c.execute("SELECT source_id,round FROM method_round WHERE attempt_id=?",(aid,)).fetchone()
    return dict(row) if row else None


def validate(p,op):
    keys={"source_id","round"}
    if op=="plan":keys.update(("mentor","method","days"))
    if op in ("start","stop","review"):keys.add("token")
    if op=="review":keys.update(("reviewer","support","verdict","field","quote","note","decision","adjust","days"))
    if (set(p)!=keys or not recall.valid(p.get("source_id"),80) or type(p.get("round")) is not int
        or not 0<=p["round"]<2**63 or ("token" in keys and not recall.valid(p["token"],80))):
        raise ValueError("请选择自己的同题自查和对应轮次。")
    if op=="plan" and (not recall.valid(p["method"],600) or p["mentor"] not in MENTORS):
        raise ValueError("请选来源，并写下一条能从作答中看出的动作，最多 600 字。")
    if "days" in keys and (type(p["days"]) is not int or
            p["days"] not in ((0,) if p.get("decision")=="结束" else (1,3,7))):
        raise ValueError("请选择下次练习的间隔。")
    if op=="review":
        if (p["reviewer"] not in ("本人","Dot","指导老师") or p["support"] not in SUPPORT
            or p["verdict"] not in (FOUND,"还没用上",UNCLEAR) or not recall.valid(p["note"],600)
            or p["decision"] not in DECISIONS or not isinstance(p["field"],str)
            or not isinstance(p["quote"],str) or not isinstance(p["adjust"],str)):
            raise ValueError("请选择核对来源、帮助情况和下一步，写下具体观察。")
        if (p["decision"]=="调整动作" and not recall.valid(p["adjust"],600)
            or p["decision"]!="调整动作" and p["adjust"]!=""):
            raise ValueError("调整时请写下一条新的检查动作，最多 600 字。")


def sources(sample):
    # Never use the expected answer, post-submission feedback, or the reminder itself.
    blocks={}
    def add(prefix,obj):
        if obj["reasoning"].strip():blocks[prefix+"_reason"]=obj["reasoning"]
        if sample["type"]=="short" and (obj["response"] or "").strip():blocks[prefix+"_answer"]=obj["response"]
    if sample.get("hint"):add("before",sample["hint"])
    add("final",sample)
    return blocks


def summary(row,sample):
    if not row["record"]:return None
    record=json.loads(row["record"])
    if record["verdict"]!=FOUND:label=record["verdict"]
    elif record["field"].startswith("before_"):label="提醒前有依据"
    elif sample.get("hint"):label="提醒后有依据"
    else:label="未请求提醒，有依据"
    return record|dict(label=label,reviewed=row["reviewed"])


def evaluate(c,aid,n,qs,results,now,detail=True):
    papers={r["attempt_id"]:r for r in results}
    source=c.execute("SELECT * FROM guidance WHERE step='calibrate' AND attempt_id=?",(aid,)).fetchone()
    if not source or aid not in papers:raise ValueError("请从本人的同题自查答卷进入。")
    original=papers[aid]
    q=original["items"][0]
    current={learning.key(x) for x in qs}
    rows=c.execute("SELECT * FROM method_round WHERE source_id=? ORDER BY round DESC",(aid,)).fetchall()
    last=rows[0]["round"] if rows else 0
    row=next((v for v in rows if v["round"]==(n or last)),None)
    if n and not row:raise ValueError("找不到这一轮练习。")
    out=dict(source_id=aid,round=row["round"] if row else 0,latest=last,now=now,course=q["course"],
             chapter=q["chapter"],skill=q["skill"])
    if detail:
        out["rounds"]=[dict(round=r["round"],due=r["due"],reviewed=bool(r["record"]),stopped=r["stopped"] is not None)
                       for r in rows if r["stopped"] is None or r["round"]==last]
    if learning.key(q) not in current:issue="archived"
    elif not learning.actual(q) or state(q)!="correct":issue="retry_first"
    elif learning.stamp(papers[source["source_id"]])>=learning.stamp(original):issue="changed"
    elif now<original["submitted"]:issue="clock"
    else:issue=None
    if not row or row["stopped"] is not None:
        if issue:return out|dict(state=issue)
        supply,_=trial.fresh(c,qs,results,q)
        if detail:out.update(method=source["criterion"],mentor=source["mentor"])
        return out|dict(state="offer",supply=supply)
    tid=row["attempt_id"]
    out.update(token=row["token"],created=row["created"],due=row["due"],attempt_id=tid,mentor=row["mentor"])
    if not original["submitted"]<=row["created"]<=now:issue="clock"
    if not tid:
        if issue:return out|dict(state=issue)
        supply,_=trial.fresh(c,qs,results,q)
        return out|dict(state="waiting" if now<row["due"] else supply,supply=supply)
    started,snapshot=c.execute("SELECT started,snapshot FROM attempt WHERE id=?",(tid,)).fetchone()
    target=json.loads(snapshot)[0]
    paper=papers.get(tid)
    if learning.key(target) not in current:issue="archived"
    elif not row["due"]<=started<=now:issue="clock"
    elif paper and (not started<=paper["submitted"]<=now or
                    learning.stamp(paper)<=learning.stamp(original)):issue="clock"
    elif trial.contested(results,target,tid,paper):issue="changed"
    if not paper:return out|dict(state=issue or "draft")
    item=paper["items"][0]
    sample=comparison.sample(c,paper,item)
    record=summary(row,sample)
    out.update(state=issue or ("reviewed" if record else sample["status"]),submitted=paper["submitted"],
               hinted=bool(sample.get("hint")),gap=started-row["created"])
    if record:out.update(label=record["label"],decision=record["decision"])
    if detail:
        out.update(method=row["method"],sample=sample,blocks=sources(sample),review=record)
    return out


def dashboard(c,qs,results,now,guide):
    items=[]
    for row in c.execute("""SELECT m.* FROM method_round m WHERE stopped IS NULL AND reviewed IS NULL
                         AND m.round=(SELECT max(round) FROM method_round WHERE source_id=m.source_id)
                         ORDER BY due"""):
        x=evaluate(c,row["source_id"],row["round"],qs,results,now,False)
        if x.get("submitted") and x["state"] in ("archived","changed"):continue
        items.append(x)
        if guide and not x.get("submitted"):
            ref=guide["attempt_id"]
            if ref==row["source_id"] or c.execute("SELECT 1 FROM method_round WHERE source_id=? AND attempt_id=?",
                                                   (row["source_id"],ref)).fetchone():
                guide.update(criterion=RULE,task=TASK,method_hidden=True)
                for key in ("focus","support","hinted"):guide.pop(key,None)
    return sorted(items,key=lambda x:(x["state"] not in ("ready","draft","wrong","correct"),x["due"]))


def week(c,report,qs,results,now):
    dates={r["attempt_id"]:day(learning.stamp(r)) for r in results}
    recent=[]
    for aid,n,tid in c.execute("SELECT source_id,round,attempt_id FROM method_round WHERE stopped IS NULL ORDER BY rowid DESC"):
        if tid in dates and report["start"]<=dates[tid]<=report["end"]:
            recent.append(evaluate(c,aid,n,qs,results,now,False))
    return recent


def schedule(c,aid,n,mentor,method,now,days):
    c.execute("""INSERT INTO method_round(source_id,round,token,mentor,method,created,due)
                 VALUES(?,?,?,?,?,?,?)""",(aid,n,secrets.token_hex(16),mentor,method.strip(),now,now+days*recall.DAY))


def review(c,p,data,now):
    if data["state"]=="blank" and p["verdict"]!=UNCLEAR:
        raise ValueError("空答只能记为证据不足，可以另约新题。")
    if p["verdict"]==FOUND:
        text=data["blocks"].get(p["field"])
        if not text or not recall.valid(p["quote"],600) or p["quote"].strip() not in text:
            raise ValueError("请从当时的原文中选一句依据，不能补写或改写。")
        if (p["field"].startswith("final_") and data["hinted"] and
            any(p["quote"].strip() in value for key,value in data["blocks"].items() if key.startswith("before_"))):
            raise ValueError("这句话在提醒前已经写过，请选择提醒前的原文。")
    elif p["quote"] or p["field"]:raise ValueError("只有核对出动作时才附原文。")
    if not data["blocks"] and p["verdict"]!=UNCLEAR:
        raise ValueError("没有留下作答原文或判断依据，请保留为证据不足。")
    if p["decision"]=="调整动作" and p["adjust"].strip()==data["method"]:
        raise ValueError("请改写检查动作，或选择继续练。")
    record={k:p[k].strip() if isinstance(p[k],str) else p[k]
            for k in ("reviewer","support","verdict","field","quote","note","decision","adjust","days")}
    c.execute("UPDATE method_round SET reviewed=?,record=? WHERE token=?",
              (now,json.dumps(record,ensure_ascii=False),p["token"]))
    if p["days"]:
        mentor=p["reviewer"] if p["reviewer"]!="本人" else "自主练习"
        schedule(c,data["source_id"],data["round"]+1,mentor,p["adjust"] or data["method"],now,p["days"])


def change(c,p,op,qs,results,now,create,open_draft,conflict):
    validate(p,op)
    aid,n=p["source_id"],p["round"]
    info=evaluate(c,aid,n,qs,results,now)
    stale="安排或作答已变化，请重新打开自主检查。"
    if n!=info["latest"] or (op!="plan" and p["token"]!=info.get("token")):raise conflict(stale)
    status=info["state"]
    if op=="plan":
        if status!="offer":raise conflict(stale)
        schedule(c,aid,n+1,p["mentor"],p["method"],now,p["days"])
        return evaluate(c,aid,0,qs,results,now)
    if op=="stop":
        if info["attempt_id"]:raise conflict("已开题，请保留本轮作答。")
        c.execute("UPDATE method_round SET stopped=? WHERE token=?",(now,p["token"]))
        return {"stopped":True}
    if op=="review":
        if status not in ("correct","wrong","blank") or info.get("review"):raise conflict(stale)
        review(c,p,info,now)
        return evaluate(c,aid,n,qs,results,now)
    if status=="draft":
        return open_draft(c,"open",dict(attempt_id=info["attempt_id"]))|{"reused":True}
    if status!="ready":raise conflict("现在不能开题，请核对时间、作答和题库。")
    source=next(r for r in results if r["attempt_id"]==aid)["items"][0]
    _,q=trial.fresh(c,qs,results,source)
    cards,_=application.choices(c,qs,results)
    card=cards.get(application.group(q))
    tid=create(c,"practice",q["course"],[q],now)["attempt_id"]
    if (card and card["state"]=="ready" and card["source"]==application.ref(aid,learning.key(source))
        and (card["target"]["question_id"],card["target"]["version"])==learning.key(q)):
        c.execute("INSERT INTO application_origin VALUES(?,?,?,?)",(tid,aid,*learning.key(source)))
    c.execute("""INSERT INTO guidance(attempt_id,source_id,source_question,source_version,mentor,task,criterion,step)
                 VALUES(?,?,?,?,?,?,?,'method')""",(tid,aid,*learning.key(source),info["mentor"],TASK,RULE))
    c.execute("UPDATE method_round SET attempt_id=? WHERE token=?",(tid,p["token"]))
    return open_draft(c,"open",dict(attempt_id=tid))|{"reused":False}

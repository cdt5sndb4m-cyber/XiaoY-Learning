"""A checked retelling can lead to one real, previously unseen question."""
import hashlib
import json
import 学习反馈 as learning
import 换题检验 as application
import 隔天再讲 as recall
import 指导对照 as comparison
from 学习周报 import state

SCHEMA="""
CREATE TABLE IF NOT EXISTS recall_trial(
 source_id TEXT NOT NULL, round INTEGER NOT NULL,
 attempt_id TEXT UNIQUE NOT NULL REFERENCES guidance(attempt_id) ON DELETE CASCADE,
 PRIMARY KEY(source_id,round),
 FOREIGN KEY(source_id,round) REFERENCES guide_recall(attempt_id,round) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS discarded_prompt(
 question_id TEXT NOT NULL, fingerprint TEXT NOT NULL, PRIMARY KEY(question_id,fingerprint)
);
"""

TASK="先自己作答，再写出你用了哪个条件。需要帮助时，可以在尝试后请求提示。"


def fingerprint(q):
    return hashlib.sha256(application.stem(q).encode("utf-8")).hexdigest()


def remember(c,qs):
    # Discarding a draft deletes all work. Keep just enough to avoid calling that prompt unseen.
    c.executemany("INSERT OR IGNORE INTO discarded_prompt VALUES(?,?)",[(q["id"],fingerprint(q)) for q in qs])


def origin(c,aid):
    row=c.execute("SELECT source_id AS attempt_id,round FROM recall_trial WHERE attempt_id=?",(aid,)).fetchone()
    return dict(row) if row else None


def validate(p,launch=False):
    keys={"attempt_id","round"}
    if launch:keys.update(("target_id","target_version","mentor","criterion"))
    if (set(p)!=keys or not recall.valid(p.get("attempt_id"),80) or type(p.get("round")) is not int
        or not 0<p["round"]<2**63):
        raise ValueError("请选择一轮已经核对的再讲。")
    if launch and (not recall.valid(p["target_id"],80) or type(p["target_version"]) is not int
                   or p["target_version"]<1 or p["mentor"] not in ("自主练习","Dot","指导老师")
                   or not recall.valid(p["criterion"],600)):
        raise ValueError("请选择来源，并写下一个可观察的动作，最多 600 字。")


def fresh(c,questions,results,source):
    group=application.group(source)
    same={learning.key(q):q for q in questions if application.group(q)==group}
    alternatives=[q for q in same.values() if q["id"]!=source["id"] and application.stem(q)!=application.stem(source)]
    if not alternatives:return "missing",None
    recent={}
    seen=set()
    prompts=set()
    def include(q):
        seen.add(q["id"])
        prompts.add(fingerprint(q))
    for paper in results:
        for q in paper["items"]:
            include(q)
            key=learning.key(q)
            if key not in same or not learning.actual(q):continue
            old=recent.get(key)
            t=learning.stamp(paper)
            if not old or t>old[0]:recent[key]=(t,state(q))
            elif t==old[0]:recent[key]=(t,"tied")
    if learning.key(source) not in recent:return "blank_source",None
    if any(status in ("pending","tied") for _,status in recent.values()):return "unsettled",None
    if any(status=="wrong" for _,status in recent.values()):return "correct_first",None
    for snapshot, in c.execute("""SELECT snapshot FROM attempt WHERE result IS NULL
                                  UNION ALL SELECT snapshot FROM offline_pack"""):
        for q in json.loads(snapshot):include(q)
    for qid,digest in c.execute("SELECT question_id,fingerprint FROM discarded_prompt"):
        seen.add(qid)
        prompts.add(digest)
    for scenario, in c.execute("SELECT scenario FROM guide_inquiry WHERE scenario IS NOT NULL"):
        prompts.add(fingerprint({"prompt":scenario}))
    candidates=[q for q in alternatives if q["id"] not in seen and fingerprint(q) not in prompts]
    if not candidates:return "used",None
    return "ready",min(candidates,key=lambda q:q["id"])


def contested(results,q,aid,paper):
    # Superseding revisions and blank submissions count as exposure too.
    key=application.stem(q)
    for other in results:
        if other["attempt_id"]==aid or paper and learning.stamp(other)>learning.stamp(paper):continue
        if any(x["id"]==q["id"] or application.stem(x)==key for x in other["items"]):return True
    return False


def inspect_trial(c,aid,n,qs,results,now):
    row=c.execute("""SELECT r.*,i.question FROM guide_recall r JOIN guide_inquiry i ON i.attempt_id=r.attempt_id
                     WHERE r.attempt_id=? AND r.round=? AND r.checked IS NOT NULL""",(aid,n)).fetchone()
    if not row:raise ValueError("请先核对本人的这一次再讲。")
    current=recall.latest(c,aid)
    if recall.state(current,now)=="due" and current["peeked"] is None:
        return {"state":"retell","attempt_id":aid,"round":n}
    source=next(r for r in results if r["attempt_id"]==aid)["items"][0]
    out=dict(attempt_id=aid,round=n,skill=source["skill"],course=source["course"],chapter=source["chapter"],
             question=row["question"],answer=row["answer"],support=row["support"],peeked=row["peeked"],
             outcome=row["outcome"],reviewer=row["reviewer"],detail=row["detail"],correction=row["correction"],
             gap=row["submitted"]-row["anchor"],checked=row["checked"])
    linked=c.execute("""SELECT a.id,a.snapshot,a.started,g.mentor,g.criterion FROM recall_trial t
                        JOIN attempt a ON a.id=t.attempt_id JOIN guidance g ON g.attempt_id=t.attempt_id
                        WHERE t.source_id=? AND t.round=?""",(aid,n)).fetchone()
    active={learning.key(q) for q in qs}
    if not linked:
        if learning.key(source) not in active:return out|{"state":"archived"}
        if now<row["checked"]:return out|{"state":"clock"}
        status,candidate=fresh(c,qs,results,source)
        if candidate:out.update(target_id=candidate["id"],target_version=candidate["version"])
        return out|{"state":status}
    tid=linked["id"]
    q=json.loads(linked["snapshot"])[0]
    paper=next((r for r in results if r["attempt_id"]==tid),None)
    out.update(target_id=q["id"],target_version=q["version"],target_attempt=tid,mentor=linked["mentor"],
               criterion=linked["criterion"])
    if paper:
        item=paper["items"][0]
        sample=comparison.sample(c,paper,item)
        out["practice"]=sample
        out["check"]=comparison.check(c,tid)
    if learning.key(source) not in active or learning.key(q) not in active:status="archived"
    elif linked["started"]<row["checked"] or paper and paper["submitted"]<linked["started"]:status="clock"
    elif contested(results,q,tid,paper):status="changed"
    elif not paper:status="draft"
    else:status=sample["status"]
    return out|{"state":status}


def start(c,p,qs,results,now,create,open_draft,conflict):
    validate(p,True)
    aid,n=p["attempt_id"],p["round"]
    info=inspect_trial(c,aid,n,qs,results,now)
    if info["state"] not in ("draft","ready") or any(info[k]!=p[k] for k in ("target_id","target_version")):
        raise conflict("再讲、题版或作答已经变化。请重新打开本轮验证，核对当前安排。")
    mentor,criterion=p["mentor"],p["criterion"].strip()
    if info["state"]=="draft":
        if mentor!=info["mentor"] or criterion!=info["criterion"]:
            raise conflict("已经按另一条要求开题，请重新打开本轮验证，继续原草稿。")
        return open_draft(c,"open",{"attempt_id":info["target_attempt"]})|{"reused":True}
    q=next(q for q in qs if q["id"]==p["target_id"])
    source=next(r for r in results if r["attempt_id"]==aid)["items"][0]
    # If this is also the outstanding correction's first transfer, credit that same paper once.
    cards,_=application.choices(c,qs,results)
    old=cards.get(application.group(q))
    paper=create(c,"practice",q["course"],[q],now)
    tid=paper["attempt_id"]
    if (old and old["state"]=="ready" and old["source"]==application.ref(aid,learning.key(source))
        and (old["target"]["question_id"],old["target"]["version"])==learning.key(q)):
        c.execute("INSERT INTO application_origin VALUES(?,?,?,?)",(tid,aid,*learning.key(source)))
    c.execute("""INSERT INTO guidance(attempt_id,source_id,source_question,source_version,mentor,task,criterion,step)
                 VALUES(?,?,?,?,?,?,?,'verify')""",(tid,aid,*learning.key(source),mentor,TASK,criterion))
    c.execute("INSERT INTO recall_trial VALUES(?,?,?)",(aid,n,tid))
    return open_draft(c,"open",{"attempt_id":tid})|{"reused":False}

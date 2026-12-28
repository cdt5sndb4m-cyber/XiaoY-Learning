"""Read-only review outcomes reconstructed from the learner's versioned FSRS events."""
from collections import defaultdict
from itertools import groupby
import json
import time

import 学习反馈 as learning
import 换题检验 as application
from 学习周报 import state

NS=10**9
DAY=86400


def evidence(r,q):
    return dict(attempt_id=r["attempt_id"],question_id=q["id"],version=q["version"],
                submitted=r["submitted"],score=q["score"],points=q["points"],status=state(q))


def cycles(entries,events,started,now):
    """Each rated response starts a window ending at the next rated response inclusive."""
    by_id={r["attempt_id"]:i for i,(r,_) in enumerate(entries)}
    rated=sorted((by_id[e["attempt_id"]],e) for e in events if e["attempt_id"] in by_id)
    result=[]
    for n,(pos,event) in enumerate(rated):
        r,q=entries[pos]
        due=event["due_at"]
        stop=rated[n+1][0]+1 if n+1<len(rated) else len(entries)
        plan=dict(source=evidence(r,q),rated_at=event["rated_at"],due_at=due,rating=event["rating"])
        result.append(plan)
        if due<=event["rated_at"] or learning.stamp(r)>=due*NS or not learning.actual(q) or state(q)=="pending":
            plan["status"]="uncertain"
            continue
        match=next((i for i in range(pos+1,stop) if learning.stamp(entries[i][0])>=due*NS
                    and learning.actual(entries[i][1])),None)
        if match is None:
            plan["status"]="replaced" if n+1<len(rated) else "due" if due<=now else "waiting"
            continue
        after,item=entries[match]
        stamp=learning.stamp(after)
        ties=[]
        for i in range(match,len(entries)):
            a,x=entries[i]
            if learning.stamp(a)!=stamp:break
            if learning.actual(x):ties.append(evidence(a,x))
        if len(ties)>1:
            plan.update(status="tied",ties=ties)
            continue
        answer=evidence(after,item)
        opened=started.get(after["attempt_id"])
        plan["answer"]=answer
        if after.get("mode")=="offline":
            plan["status"]="offline"
        elif not opened or opened*NS>stamp or stamp>now*NS+NS:
            plan["status"]="uncertain"
        elif opened<due:
            plan["status"]="early"
        else:
            # Even a blank submission may reveal the answer. Never inflate an interval.
            gap=opened*NS-learning.stamp(entries[match-1][0])
            plan.update(status=state(item),gap=max(0,gap//NS))
    return result[::-1]


def histories(results):
    grouped=defaultdict(list)
    for r in sorted(results,key=learning.stamp):
        for q in r["items"]:grouped[learning.key(q)].append((r,q))
    return grouped


def sequence(c,questions,results,grouped):
    """Pair an actual correction with its own application, never by matching a skill label."""
    links={}
    for key,items in grouped.items():
        missed=None
        for _,batch in groupby(items,lambda x:learning.stamp(x[0])):
            valid=[(r,q) for r,q in batch if learning.actual(q)]
            if not valid:continue
            if len(valid)!=1:
                missed=None
                continue
            r,q=valid[0]
            if state(q)=="wrong":missed=evidence(r,q)
            elif state(q)=="correct" and missed:
                links[key]=dict(mistake=missed,correction=evidence(r,q))
                missed=None
    if c.execute("SELECT 1 FROM application_origin LIMIT 1").fetchone():
        _,checks=application.choices(c,questions,results)
        for r in sorted(results,key=learning.stamp):
            check=checks.get(r["attempt_id"])
            if not check or check["state"] in ("changed","archived"):continue
            src=check["source"]
            key=(src["question_id"],src["version"])
            pair=links.get(key)
            if not pair or pair["correction"]["attempt_id"]!=src["attempt_id"]:continue
            q=r["items"][0]
            transfer=evidence(r,q)|{"status":check["state"],"hinted":bool(check.get("hinted"))}
            pair["application"]=transfer
            links.setdefault(learning.key(q),pair)
    return links


def report(c,questions,results,now=None):
    now=int(time.time()) if now is None else now
    grouped=histories(results)
    links=sequence(c,questions,results,grouped)
    active={learning.key(q):q for q in questions}
    seen=learning.observations(results)
    cards=learning.schedule_rows(c)
    rated=learning.rating_keys(c)
    schedules=defaultdict(list)
    for e in c.execute("SELECT attempt_id,question_id,version,rating,rated_at,due_at FROM review_event"):
        schedules[e["question_id"],e["version"]].append(e)
    starts=dict(c.execute("SELECT id,started FROM attempt WHERE result IS NOT NULL"))
    support=dict(c.execute("SELECT attempt_id,support FROM guide_reflection"))
    hinted={aid for aid, in c.execute("SELECT attempt_id FROM guide_hint")}
    rows=[]
    for key,items in grouped.items():
        obs=seen.get(key)
        if not obs:continue
        grade=learning.current_grade(obs)
        current=key in active
        card=learning.active_card(cards,rated,key,grade) if current else None
        r,q=next((r,q) for r,q in reversed(items) if learning.actual(q))
        periods=cycles(items,schedules[key],starts,now)
        for period in periods:
            if "answer" in period:
                aid=period["answer"]["attempt_id"]
                period.update(support=support.get(aid,"未记录"),hinted=aid in hinted)
        latest=periods[0] if periods else None
        if not current:status="archived"
        elif obs["tied"]:status="tied"
        elif not grade:status="pending"
        elif card:
            status=latest["status"] if (latest and latest["due_at"]==card["due_at"]
                    and latest["status"] in ("due","waiting")) else "uncertain"
        else:status="unrated"
        row=dict(question_id=key[0],version=key[1],course=q["course"],chapter=q["chapter"],
                 skill=q["skill"],prompt=q["prompt"],status=status,latest=evidence(r,q),
                 timeline=links.get(key),periods=periods,
                 errors=sum(1 for _,item in items if learning.actual(item) and state(item)=="wrong"))
        if status in ("due","waiting"):
            row["due_at"]=card["due_at"]
            row["plan_id"]=latest["source"]["attempt_id"]
        rows.append(row)
    priority={"due":0,"pending":1,"tied":1,"uncertain":1,"waiting":2,"unrated":3,"archived":4}
    rows.sort(key=lambda x:(priority[x["status"]],x.get("due_at",-x["latest"]["submitted"]),x["question_id"]))
    return dict(rows=rows,now=now,available=learning.available())


def reusable(c,questions,report):
    """An answer saved before the scheduled time is not a delayed recall test."""
    due={(x["question_id"],x["version"]):x for x in report["rows"] if x["status"]=="due"}
    if not due:return {}
    current={learning.key(q):q for q in questions}
    found={}
    for aid,started,snapshot in c.execute("""SELECT a.id,a.started,a.snapshot FROM practice_draft d
            JOIN attempt a ON a.id=d.attempt_id WHERE d.total=1 AND a.result IS NULL
            AND a.deadline IS NULL AND a.mode!='exam' ORDER BY d.updated_ns DESC,d.rowid DESC"""):
        saved=json.loads(snapshot)
        if len(saved)!=1:continue
        k=learning.key(saved[0])
        if k in due and started>=due[k]["due_at"] and saved[0]==current[k]:
            due[k]["resume"]=True
            found.setdefault(k,aid)
    return found


def matched(c,result):
    """Only attach an outcome to the actual first post-due submission."""
    entries=None
    outcomes=[]
    for q in result["items"]:
        if not learning.actual(q):continue
        key=learning.key(q)
        events=c.execute("SELECT attempt_id,rated_at,due_at,rating FROM review_event WHERE question_id=? AND version=?",key).fetchall()
        if not events:continue
        if entries is None:
            entries=histories(learning.all_results(c))
            starts=dict(c.execute("SELECT id,started FROM attempt WHERE result IS NOT NULL"))
        for p in cycles(entries[key],events,starts,int(time.time())):
            if p.get("answer",{}).get("attempt_id")==result["attempt_id"]:
                outcomes.append(p)
                break
    return outcomes

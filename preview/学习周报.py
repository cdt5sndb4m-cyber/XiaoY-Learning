"""Calendar weeks use the same UTC+8 boundary as daily practice."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import 学习反馈 as learning

ZONE = timezone(timedelta(hours=8))


def state(item):
    if item["status"] != "graded" or item["score"] is None:
        return "pending"
    return "correct" if item["score"] == item["points"] else "wrong"


def skills(results, questions, singles, weeks=4, now=None):
    """Track actual attempts per edition. Only current editions contribute to practice."""
    if type(weeks) is not int or weeks not in (1,4,12):
        raise ValueError("请选择本周、近 4 周或近 12 周。")
    today=(datetime.now(ZONE) if now is None else datetime.fromtimestamp(now,ZONE)).date()
    monday=today-timedelta(days=today.weekday())
    first=monday-timedelta(weeks=weeks-1)
    def boundary(day):
        return int(datetime(day.year,day.month,day.day,tzinfo=ZONE).timestamp())*10**9
    low,high=boundary(first),boundary(today+timedelta(days=1))
    current={learning.key(q) for q in questions}
    attempts=defaultdict(list)
    for r in results:
        stamp=learning.stamp(r)
        if low<=stamp<high:
            for item in r["items"]:
                if learning.actual(item):
                    attempts[learning.key(item)].append((stamp,r["attempt_id"],item))
    groups={}
    archived=[]
    for key,events in attempts.items():
        events.sort(key=lambda e:e[0],reverse=True)
        stamp,aid,x=events[0]
        course,chapter,skill=x["course"],x["chapter"],x["skill"]
        history=[dict(attempt_id=a,submitted=t//10**9,status=state(i),score=i["score"],points=i["points"])
                 for t,a,i in events]
        errors=sum(h["status"]=="wrong" for h in history)
        live=key in current
        if live:
            group=groups.setdefault((course,chapter,skill),dict(course=course,chapter=chapter,
                skill=skill,graded=0,rows=[]))
            group["graded"]+=any(h["status"]!="pending" for h in history)
        if not errors:continue
        tied=len(events)>1 and events[1][0]==stamp
        status="tied" if tied else state(x)
        row=dict(question_id=key[0],version=key[1],course=course,chapter=chapter,skill=skill,
                 prompt=x["prompt"],source=x["source"],current=live,status=status,errors=errors,
                 submitted=stamp//10**9,history=history)
        if not live:
            archived.append(row)
            continue
        if status=="wrong":
            day=datetime.fromtimestamp(row["submitted"],ZONE).date()
            start=day-timedelta(days=day.weekday())
            # Reuse the weekly retry transaction, including its exact source and stale-page checks.
            row.update(attempt_id=aid,offset=(monday-start).days//7,start=start.isoformat(),
                       target=dict(version=key[1],latest=aid,resume=key in singles,state="wrong"))
        group["rows"].append(row)
    affected=[g for g in groups.values() if g["rows"]]
    for g in affected:
        rows=g["rows"]
        rows.sort(key=lambda x:(x["status"]!="wrong",-x["errors"],-x["submitted"],x["question_id"]))
        g.update(missed=len(rows),errors=sum(x["errors"] for x in rows),
                 repeated=sum(x["errors"]>=2 for x in rows),
                 **{s:sum(x["status"]==s for x in rows) for s in ("wrong","correct","pending","tied")})
    affected.sort(key=lambda g:(-g["wrong"],-g["repeated"],-g["errors"],g["course"],g["chapter"],g["skill"]))
    archived.sort(key=lambda x:-x["submitted"])
    return dict(weeks=weeks,start=first.isoformat(),end=today.isoformat(),groups=affected,archived=archived)


def targets(sheet,results,questions,singles):
    """Keep the historical week intact. Describe the current action separately."""
    current={q["id"]:q for q in questions}
    seen=learning.observations(results)
    for row in sheet["evidence"]:
        if row["status"]!="wrong":continue
        q=current.get(row["question_id"])
        if not q:
            row["target"]={"state":"retired"}
            continue
        key=learning.key(q)
        obs=seen.get(key)
        grade=learning.current_grade(obs)
        if not obs:state="fresh"
        elif obs["tied"]:state="tied"
        elif not grade:state="pending"
        elif grade["correct"]:state="correct"
        else:state="wrong"
        row["target"]=dict(state=state,version=q["version"],resume=key in singles,
                           latest=obs["last_attempt"] if obs and not obs["tied"] else None)
    return sheet


def report(results, questions, offset=0, now=None):
    if type(offset) is not int or not 0 <= offset <= 52:
        raise ValueError("请选择最近 53 周内的一周")
    today = datetime.now(ZONE) if now is None else datetime.fromtimestamp(now, ZONE)
    start = today.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=today.weekday()+offset*7)
    stop = start + timedelta(days=7)
    low, high = (int(x.timestamp()) * 10**9 for x in (start, stop))
    current = {learning.key(q) for q in questions}
    days = [dict(date=(start+timedelta(days=i)).date().isoformat(), answers=0) for i in range(7)]
    entries = defaultdict(list)
    submitted = 0
    for r in results:
        stamp = learning.stamp(r)
        if stamp >= high:
            continue
        items = [x for x in r["items"] if learning.actual(x)]
        if low <= stamp and items:
            days[(stamp-low)//(86400*10**9)]["answers"] += len(items)
            submitted += 1
        for x in items:
            entries[learning.key(x)].append((stamp,r["attempt_id"],x))

    counts = dict(correct=0, recovered=0, wrong=0, pending=0, tied=0)
    evidence = []
    for k, attempts in entries.items():
        attempts.sort(key=lambda row:row[0])
        t, aid, item = attempts[-1]
        if t < low:
            continue
        status = state(item)
        previous = None
        if len(attempts)>1 and attempts[-2][0]==t:
            status = "tied"
        elif status == "correct":
            # Count a correction only on the week of the first full mark after a mistake.
            # A prior full mark in an earlier week cannot be claimed again on repeat.
            for i in range(len(attempts)-2,-1,-1):
                earlier, old_id, other = attempts[i]
                if i and attempts[i-1][0] == earlier:
                    break
                outcome = state(other)
                if outcome == "wrong":
                    status, previous = "recovered", old_id
                    break
                if outcome == "correct" and earlier < low:
                    break
        counts[status] += 1
        evidence.append(dict(question_id=k[0], version=k[1], course=item["course"], skill=item["skill"],
            prompt=item["prompt"], current=k in current, status=status, submitted=t//10**9,
            attempt_id=None if status=="tied" else aid, previous=previous,
            attempts=sum(ts>=low for ts,_,_ in attempts)))
    order = {"wrong":0, "recovered":1, "pending":2, "tied":3, "correct":4}
    evidence.sort(key=lambda x:(order[x["status"]],-x["submitted"],x["question_id"]))
    return dict(offset=offset, start=days[0]["date"], end=days[-1]["date"], today=today.date().isoformat(),
                days=days, active_days=sum(d["answers"]>0 for d in days), submitted=submitted,
                answers=sum(d["answers"] for d in days), distinct=len(evidence), counts=counts, evidence=evidence)

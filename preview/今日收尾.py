"""A private day-end reflection. Only explicit actions park or resume the home view."""
from datetime import date,datetime
import json
import 学习反馈 as learning
from 学习周报 import ZONE

SCHEMA="""
CREATE TABLE IF NOT EXISTS day_reflection(
 day TEXT PRIMARY KEY, revision INTEGER NOT NULL, updated INTEGER NOT NULL,
 answers INTEGER NOT NULL, retells INTEGER NOT NULL, paused INTEGER NOT NULL,
 learned TEXT NOT NULL, question TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS day_practice(
 day TEXT PRIMARY KEY REFERENCES day_reflection(day) ON DELETE CASCADE,
 snapshot TEXT NOT NULL
);
"""


def local_day(now):
    return datetime.fromtimestamp(now,ZONE).date().isoformat()


def progress(results,start,now):
    # Compare consecutive nonblank attempts on the exact same edition. Skip ambiguous times.
    previous={}
    gains={}
    tied=set()
    for paper in sorted(results,key=learning.stamp):
        stamp=learning.stamp(paper)
        if stamp//10**9>now:continue
        for q in paper["items"]:
            if not learning.actual(q):continue
            k=learning.key(q)
            old=previous.get(k)
            if old and old[0]==stamp:tied.add((k,stamp))
            previous[k]=(stamp,q,not old or old[0]<stamp)
            if not old or not old[2] or old[0]>=stamp or stamp//10**9<start:continue
            before=old[1]
            if any(item["status"]!="graded" or item["score"] is None for item in (before,q)):continue
            if before["score"]<before["points"] and q["score"]==q["points"]:
                gains[k,stamp]=dict(skill=q["skill"],before=before["score"],after=q["score"],points=q["points"],
                          attempt_id=paper["attempt_id"],question_id=k[0],version=k[1])
    return next((gains[ref] for ref in reversed(gains) if ref not in tied),None)


ACTIVITIES={"picture":("picture_recall","finished"),"scene":("picture_case","submitted"),
            "retry":("picture_coach","submitted"),"checked":("picture_coach","checked"),
            "lab":("picture_lab_events","finished"),"shelf":("shelf_event","stamp")}


def practice_counts(c,start,now):
    # Fixed table names only. Drafts, previews, repeat page views and hints do not count.
    return {key:c.execute(f"SELECT count(*) FROM {table} WHERE {field} BETWEEN ? AND ?",
                           (start,now)).fetchone()[0] for key,(table,field) in ACTIVITIES.items()}


def saved_counts(c,day):
    row=c.execute("SELECT snapshot FROM day_practice WHERE day=?",(day,)).fetchone()
    return dict.fromkeys(ACTIVITIES,0) | (json.loads(row[0]) if row else {})


def summary(c,results,now):
    start=int(datetime.fromtimestamp(now,ZONE).replace(hour=0,minute=0,second=0,microsecond=0).timestamp())
    day=local_day(now)
    # Same reporting day as the weekly chart. A pending answer is still an attempt.
    answers=pending=0
    for paper in results:
        stamp=learning.stamp(paper)//10**9
        if not start<=stamp<start+86400 or stamp>now:continue
        for q in paper["items"]:
            if learning.actual(q):
                answers+=1
                pending+=q["status"]=="pending"
    retells=c.execute("SELECT count(*) FROM guide_recall WHERE submitted BETWEEN ? AND ?",(start,now)).fetchone()[0]
    row=c.execute("SELECT revision,answers,retells,paused FROM day_reflection WHERE day=?",(day,)).fetchone()
    previous=c.execute("SELECT max(day) FROM day_reflection WHERE day<? AND (learned!='' OR question!='')",(day,)).fetchone()[0]
    practice=practice_counts(c,start,now)
    paused=bool(row and row["paused"] and (answers,retells)==(row["answers"],row["retells"])
                and practice==saved_counts(c,day))
    return dict(day=day,answers=answers,pending=pending,retells=retells,previous=previous,practice=practice,
                gain=progress(results,start,now) if answers else None,
                paused=paused,revision=row["revision"] if row else 0)


def week(c,report):
    return [r[0] for r in c.execute("""SELECT day FROM day_reflection WHERE day BETWEEN ? AND ?
                  AND (learned!='' OR question!='') ORDER BY day DESC""",(report["start"],report["end"]))]


def valid_day(value):
    try:return isinstance(value,str) and date.fromisoformat(value).isoformat()==value
    except ValueError:return False


def read(c,p,now):
    if set(p)!={"day"} or not valid_day(p["day"]) or p["day"]>local_day(now):
        raise ValueError("请选择有效的学习日期。")
    row=c.execute("SELECT * FROM day_reflection WHERE day=?",(p["day"],)).fetchone()
    if p["day"]!=local_day(now):
        if not row:raise ValueError("没有找到当天的收尾记录。")
        return dict(row)|dict(readonly=True,practice=saved_counts(c,p["day"]))
    return summary(c,learning.all_results(c),now)|dict(readonly=False,
        learned=row["learned"] if row else "",question=row["question"] if row else "")


def change(c,p,now,close,conflict):
    keys={"day","revision","answers","retells"}
    expected=p.get("practice",dict.fromkeys(ACTIVITIES,0))
    if isinstance(expected,dict) and "shelf" not in expected:
        expected=expected|{"shelf":0}  # Pre-21 page, only valid if no new reading events.
    if (not isinstance(expected,dict) or set(expected)!=set(ACTIVITIES)
            or not all(type(n) is int and n>=0 for n in expected.values())):
        raise ValueError("请核对今日自练记录。")
    if set(p)-{"practice"}!=keys|({"learned","question"} if close else set()) or not valid_day(p["day"]) or any(
            type(p[k]) is not int or p[k]<0 for k in keys-{"day"}):
        raise ValueError("请从今日学习进入。")
    if close and any(not isinstance(p[k],str) or len(p[k])>300 or "\x00" in p[k] for k in ("learned","question")):
        raise ValueError("每项最多 300 字。")
    d=summary(c,learning.all_results(c),now)
    if expected!=d["practice"] or any(d[k]!=p[k] for k in keys):
        raise conflict("日期、作答、自练或收尾记录已变。请保留要用的文字，刷新后再核对。")
    if not (d["answers"] or d["retells"] or any(d["practice"].values())):raise ValueError("请先完成一次作答、再讲或自练。")
    if close:
        c.execute("""INSERT INTO day_reflection(day,revision,updated,answers,retells,paused,learned,question)
                  VALUES(?,?,?,?,?,1,?,?) ON CONFLICT(day) DO UPDATE SET revision=excluded.revision,
                  updated=excluded.updated,answers=excluded.answers,retells=excluded.retells,paused=1,
                  learned=excluded.learned,question=excluded.question""",
                  (d["day"],d["revision"]+1,now,d["answers"],d["retells"],p["learned"].strip(),p["question"].strip()))
        c.execute("""INSERT INTO day_practice VALUES(?,?) ON CONFLICT(day) DO UPDATE SET snapshot=excluded.snapshot""",
                  (d["day"],json.dumps(d["practice"])))
    else:
        if not d["paused"]:raise conflict("今天已经可以继续学习。")
        c.execute("UPDATE day_reflection SET paused=0,revision=revision+1,updated=? WHERE day=?",(now,d["day"]))
    return dict(saved=True)

"""Measured learning evidence and optional pinned upstream FSRS scheduling.

No scores are inferred from empty answers, pending reviews or time spent.
A rating is separate from scoring and applies to one actual versioned response.
"""
import hashlib, json, math, sys, time
from datetime import datetime, timezone
from importlib.metadata import distributions
from pathlib import Path

VENDOR=Path(__file__).resolve().parents[1]/"依赖"
PINNED={"fsrs":"6.3.4","typing-extensions":"4.15.0"}
SCHEDULER=None
Card=Rating=None
try:
    found={d.metadata["Name"].lower().replace("_","-"):d.version for d in distributions(path=[str(VENDOR)])}
    if any(found.get(k)!=v for k,v in PINNED.items()):raise ImportError("Pinned local package not present")
    sys.path.insert(0,str(VENDOR))
    import fsrs,typing_extensions
    if not all(Path(m.__file__).resolve().is_relative_to(VENDOR.resolve()) for m in (fsrs,typing_extensions)):raise ImportError("Local package not loaded")
    from fsrs import Card,Rating,Scheduler
    SCHEDULER=Scheduler()
except (ImportError,AttributeError,OSError,ValueError):
    SCHEDULER=None

SCHEMA="""
CREATE TABLE IF NOT EXISTS review_card(question_id TEXT NOT NULL, version INTEGER NOT NULL, card_json TEXT NOT NULL, due_at INTEGER NOT NULL, last_rated_at INTEGER NOT NULL, PRIMARY KEY(question_id,version), FOREIGN KEY(question_id,version) REFERENCES question(id,version));
CREATE TABLE IF NOT EXISTS review_event(attempt_id TEXT NOT NULL, question_id TEXT NOT NULL, version INTEGER NOT NULL, rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 4), rated_at INTEGER NOT NULL, due_at INTEGER NOT NULL, log_json TEXT NOT NULL, PRIMARY KEY(attempt_id,question_id,version), FOREIGN KEY(attempt_id) REFERENCES attempt(id), FOREIGN KEY(question_id,version) REFERENCES question(id,version));
CREATE INDEX IF NOT EXISTS review_due_idx ON review_card(due_at);
"""
def available():return SCHEDULER is not None
def actual(item):
    response=item.get("response")
    return response is not None and (not isinstance(response,(str,list)) or bool(response.strip() if isinstance(response,str) else response))
def key(item):return item["id"],item["version"]
def stamp(r):return r.get("submitted_at_ns",r["submitted"]*1_000_000_000)
def all_results(c):
    return [json.loads(x[0]) for x in c.execute("SELECT result FROM attempt WHERE result IS NOT NULL ORDER BY rowid")]
def observations(results):
    """Only real answered questions. Old same-second timestamps cannot prove correction order."""
    seen={}
    for r in sorted(results,key=stamp):
        for item in r["items"]:
            if not actual(item):continue
            k=key(item);s=seen.setdefault(k,{"last_attempt":None,"last_time":-1,"last_grade":None,"last_wrong":None,"recovered":False})
            t=stamp(r)
            s["tied"]=s["last_time"]==t
            s["last_attempt"]=r["attempt_id"];s["last_time"]=t
            if item["status"]=="graded" and item["score"] is not None:
                correct=item["score"]==item["points"]
                s["last_grade"]={"correct":correct,"attempt_id":r["attempt_id"],"at":t}
                if not correct:s["last_wrong"]=t
                s["recovered"]=bool(correct and s["last_wrong"] is not None and s["last_wrong"]<t)
    return seen
def current_grade(obs):
    if obs and not obs["tied"] and obs["last_grade"] and obs["last_grade"]["attempt_id"]==obs["last_attempt"]:
        return obs["last_grade"]
    return None
def active_card(cards,rated,k,grade):
    # A new graded answer after the due time fulfils the old reminder.
    # Only an explicit rating may schedule the next one.
    card=cards.get(k)
    if card and grade and (grade["at"]<card["due_at"]*1_000_000_000 or (grade["attempt_id"],*k) in rated):
        return card
    return None
def schedule_rows(c):
    return {(r["question_id"],r["version"]):r for r in c.execute("SELECT question_id,version,due_at FROM review_card")}
def rating_keys(c):
    return {(x["attempt_id"],x["question_id"],x["version"]) for x in c.execute("SELECT attempt_id,question_id,version FROM review_event")}
def review_snapshot(c,results):
    return dict(seen=observations(results),cards=schedule_rows(c),rated=rating_keys(c),now=int(time.time()))
def learning_progress(c,questions,results,snapshot=None):
    state=snapshot if snapshot is not None else review_snapshot(c,results)
    seen,cards,rated,now=(state[k] for k in ("seen","cards","rated","now"))
    totals={"total":len(questions),"answered":0,"graded":0,"correct":0,"recovered":0,"current_wrong":0,"due":0,"unrated_wrong":0}
    courses={}; next_due=None
    for q in questions:
        k=key(q); obs=seen.get(k); grade=current_grade(obs)
        card=active_card(cards,rated,k,grade); due=card is not None and card["due_at"]<=now
        flags={"answered":obs is not None,"graded":grade is not None,"correct":bool(grade and grade["correct"]),"recovered":bool(grade and obs["recovered"]),"current_wrong":bool(grade and not grade["correct"]),"due":due,"unrated_wrong":bool(grade and not grade["correct"] and (grade["attempt_id"],*k) not in rated)}
        for name,yes in flags.items():totals[name]+=int(yes)
        if card and not due:next_due=card["due_at"] if next_due is None else min(next_due,card["due_at"])
        course=courses.setdefault(q["course"],{"name":q["course"],"total":0,"answered":0,"correct":0,"skills":{}})
        skill=course["skills"].setdefault((q["chapter"],q["skill"]),{"chapter":q["chapter"],"name":q["skill"],"total":0,"answered":0,"graded":0,"correct":0})
        for group in (course,skill):
            group["total"]+=1
            for name in ("answered","graded","correct"):
                if name in group:group[name]+=int(flags[name])
    for course in courses.values():course["skills"]=list(course["skills"].values())
    milestones=[]
    if seen:milestones.append("完成首次真实作答")
    if len(seen)>=5:milestones.append("独立作答过至少 5 个题目版本")
    if totals["recovered"]:milestones.append("已经把曾经的错题重新答对")
    if any(r["mode"]=="exam" and any(actual(x) for x in r["items"]) for r in results):milestones.append("完成一次真实模拟考试交卷")
    if not seen:message="开始一道题就可以。今天不需要证明什么。"
    elif totals["recovered"]:message=f"你已经重新答对 {totals['recovered']} 道曾经的错题。真实进步值得记住。"
    elif totals["due"] or totals["unrated_wrong"]:message="有适合回顾的题。先做几道，累了就休息。"
    else:message="保持自己的节奏。答题结果只帮助我们决定下一步。"
    return totals|{"scheduler":"fsrs-6.3.4" if available() else "unavailable","next_due":next_due,"courses":list(courses.values()),"milestones":milestones,"message":message}
def review_queue(c,questions,adaptive,*,seen=None,cards=None,rated=None,now=None):
    if seen is None:seen=observations(all_results(c))
    if cards is None:cards=schedule_rows(c)
    if rated is None:rated=rating_keys(c)
    if now is None:now=int(time.time())
    queue=[]
    for q in questions:
        k=key(q);grade=current_grade(seen.get(k))
        if not grade:continue
        wrong=not grade["correct"]
        card=active_card(cards,rated,k,grade)
        # Legacy wrong-review remains available; adaptive prioritizes rated cards actually due,
        # then mistakes never rated. Do not claim a timestamp when FSRS is unavailable.
        if not adaptive:
            if wrong:queue.append((0,grade["at"],q))
        elif card and card["due_at"]<=now:queue.append((0,card["due_at"],q))
        elif wrong and ((grade["attempt_id"],*k) not in rated or not available()):queue.append((1,grade["at"],q))
    return [q for _,__,q in sorted(queue,key=lambda x:(x[0],x[1],x[2]["id"]))]
def decorate(c,result):
    """Do not modify the stored exam snapshot; decorate only a returned copy."""
    seen=observations(all_results(c))
    events={(r["question_id"],r["version"]):r for r in c.execute("SELECT question_id,version,rating,due_at FROM review_event WHERE attempt_id=?",(result["attempt_id"],))}
    current=dict(c.execute("SELECT id,max(version) FROM question GROUP BY id"))
    enriched=dict(result,items=[])
    for x in result["items"]:
        obs=seen.get(key(x));event=events.get(key(x))
        choices=[]
        if available() and not event and actual(x) and x["status"]=="graded" and x["score"] is not None and current.get(x["id"])==x["version"] and current_grade(obs) and obs["last_attempt"]==result["attempt_id"]:
            choices=[1,2,3,4] if x["score"]==x["points"] else [1]
        # A later correct answer only counts as recovery when an earlier wrong answer is evidenced.
        improved=bool(current_grade(obs) and obs["recovered"] and obs["last_grade"]["attempt_id"]==result["attempt_id"])
        enriched["items"].append(x|{"rating_choices":choices,"rating":event["rating"] if event else None,"due_at":event["due_at"] if event else None,"recovered":improved})
    return enriched|{"scheduler":"fsrs-6.3.4" if available() else "unavailable"}
def rate(c,p):
    if not available():raise ValueError("FSRS 依赖不可用，当前仅记录实际成绩；没有自动复习安排")
    if not isinstance(p,dict) or not isinstance(p.get("attempt_id"),str) or not isinstance(p.get("question_id"),str) or type(p.get("version")) is not int or type(p.get("rating")) is not int or p["rating"] not in (1,2,3,4):
        raise ValueError("复习评价参数无效")
    aid,qid,v,rating=p["attempt_id"],p["question_id"],p["version"],p["rating"]
    old=c.execute("SELECT rating,due_at FROM review_event WHERE attempt_id=? AND question_id=? AND version=?",(aid,qid,v)).fetchone()
    if old:
        if old["rating"]!=rating:raise ValueError("这次作答已经评价；请在新一次真实作答后再次评价")
        return {"status":"ok","rating":rating,"due_at":old["due_at"],"duplicate":True}
    row=c.execute("SELECT result FROM attempt WHERE id=?",(aid,)).fetchone()
    if not row or not row[0]:raise ValueError("仅允许对已交卷作答评价")
    result=json.loads(row[0])
    item=next((x for x in result["items"] if key(x)==(qid,v)),None)
    obs=observations(all_results(c)).get((qid,v))
    if not item or not actual(item) or item["status"]!="graded" or item["score"] is None:raise ValueError("需有真实作答及确定评分后才能安排复习")
    if c.execute("SELECT max(version) FROM question WHERE id=?",(qid,)).fetchone()[0]!=v:
        raise ValueError("题目已更新版本，请学习当前版本")
    if not current_grade(obs) or obs["last_attempt"]!=aid:raise ValueError("请确认最近一次作答的时间与评分后再评价")
    if item["score"]!=item["points"] and rating!=1:raise ValueError("答错或未完全掌握时请选择「忘记/重练」")
    oldcard=c.execute("SELECT card_json FROM review_card WHERE question_id=? AND version=?",(qid,v)).fetchone()
    card_id=(int.from_bytes(hashlib.sha256((qid+":"+str(v)).encode()).digest()[:8],"big") & ((1<<63)-1)) or 1
    card=Card.from_json(oldcard[0]) if oldcard else Card(card_id=card_id)
    rated=datetime.now(timezone.utc)
    card,log=SCHEDULER.review_card(card,Rating(rating),review_datetime=rated)
    due=math.ceil(card.due.timestamp()); at=int(rated.timestamp())
    c.execute("INSERT INTO review_card VALUES(?,?,?,?,?) ON CONFLICT(question_id,version) DO UPDATE SET card_json=excluded.card_json,due_at=excluded.due_at,last_rated_at=excluded.last_rated_at",(qid,v,card.to_json(),due,at))
    c.execute("INSERT INTO review_event VALUES(?,?,?,?,?,?,?)",(aid,qid,v,rating,at,due,log.to_json()))
    return {"status":"ok","rating":rating,"due_at":due,"duplicate":False}

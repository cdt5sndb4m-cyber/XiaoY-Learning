"""小小Y学习系统 1.0 预览版 21 · 从小学到大学的自学资料库。"""
import argparse, hashlib, json, sqlite3, time, uuid, re
from pathlib import Path
from contextlib import contextmanager
from 局域网 import verify_wifi, LanAccess
import 账号 as auth
import 学习反馈 as learning
import 学习路径 as paths
import 课程离线 as offline
import 课程制作 as studio
import 学习周报 as weekly
import 换题检验 as application
import 复习效果 as retention
import 学习指导 as coaching
import 指导对照 as comparison
import 学习追问 as inquiry
import 隔天再讲 as recall
import 再讲验证 as trial
import 周报重点 as priority
import 迁移验证 as transfer
import 把握核对 as confidence
import 自主检查 as methods
import 今日收尾 as closing
import 图解回忆 as pictures
import 图解情境 as scenes
import 图解指导 as coach
import 动手实验 as labs
import 资料库 as shelf
import 分步提示 as hints
import 本机备份 as backup
import 个人核对 as audit
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
from datetime import datetime, timezone, timedelta

VERSION="1.0.0-preview.21"
ROOT = Path(__file__).resolve().parent
COMMON_SCHEMA = """
CREATE TABLE IF NOT EXISTS xiaoy_development(singleton INTEGER PRIMARY KEY CHECK(singleton=1));
INSERT OR IGNORE INTO xiaoy_development VALUES(1);
CREATE TABLE IF NOT EXISTS question(id TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(id,version));
CREATE TABLE IF NOT EXISTS batch(id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL);
"""
SCHEMA = COMMON_SCHEMA + "CREATE TABLE IF NOT EXISTS attempt(id TEXT PRIMARY KEY, mode TEXT NOT NULL, course TEXT NOT NULL, started INTEGER NOT NULL, deadline INTEGER, snapshot TEXT NOT NULL, submission TEXT, result TEXT);"
SCHEMA += """
CREATE TABLE IF NOT EXISTS practice_draft(
 attempt_id TEXT PRIMARY KEY REFERENCES attempt(id) ON DELETE CASCADE,
 revision INTEGER NOT NULL, position INTEGER NOT NULL, answers TEXT NOT NULL,
 answered INTEGER NOT NULL, total INTEGER NOT NULL, updated_ns INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS retry_origin(
 attempt_id TEXT PRIMARY KEY REFERENCES attempt(id) ON DELETE CASCADE,
 source_id TEXT NOT NULL REFERENCES attempt(id), question_id TEXT NOT NULL, source_version INTEGER NOT NULL
);
"""
SCHEMA+=application.SCHEMA+coaching.SCHEMA+comparison.SCHEMA+hints.SCHEMA+inquiry.SCHEMA+recall.SCHEMA+trial.SCHEMA+priority.SCHEMA+transfer.SCHEMA+confidence.SCHEMA+methods.SCHEMA+closing.SCHEMA+pictures.SCHEMA+scenes.SCHEMA+coach.SCHEMA+labs.SCHEMA+shelf.SCHEMA
def j(v): return json.dumps(v,ensure_ascii=False,separators=(",",":"),sort_keys=True)
def now(): return int(time.time())
def today(): return datetime.now(timezone(timedelta(hours=8))).date().isoformat()
def need(ok, msg):
    if not ok: raise ValueError(msg)
def text(s, limit=5000):
    return isinstance(s,str) and 0 < len(s.strip()) <= limit
def ident(s): return isinstance(s,str) and bool(re.fullmatch(r"[A-Za-z0-9._-]{1,80}",s))
@contextmanager
def db_open(path):
    c=sqlite3.connect(path,timeout=10,uri=True)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        with c:
            yield c
    finally:
        c.close()
def init_db(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    private=path.parent/(path.name+"-private")
    if (not path.exists() or not path.stat().st_size) and private.is_dir() and any(private.iterdir()):
        raise ValueError("检测到已有学员库，但公共库缺失或为空。请核对备份，未初始化新库。")
    with db_open(path) as c:
        c.execute("BEGIN IMMEDIATE")
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables and ("xiaoy_development" not in tables or "isolation_v1" not in tables or "account" not in tables or
                       tables.intersection({"attempt","local_account","offline_pack","review_event","review_card"})):
            raise ValueError("检测到旧库或非数据库，拒绝接管。请使用原版本访问记录，另建空库测试。")
        # No executescript here: it would implicitly commit the preflight transaction.
        for sql in (COMMON_SCHEMA+auth.SCHEMA+studio.SCHEMA).split(";"):
            if sql.strip():
                c.execute(sql)
        if not auth.configured(c) and c.execute("SELECT 1 FROM account LIMIT 1").fetchone():
            raise ValueError("缺少唯一超级管理员，禁止重新初始化")
        if "known_store" not in tables:
            # Older development releases only created a file on first use.
            c.execute("""CREATE TABLE known_store(learner TEXT PRIMARY KEY REFERENCES account(id),
                         marked INTEGER NOT NULL CHECK(marked IN (0,1)))""")
            for row in c.execute("SELECT id FROM account WHERE role='learner'").fetchall():
                if private_path(path,row[0]).is_file():
                    c.execute("INSERT INTO known_store VALUES(?,0)",(row[0],))
        if not tables:
            seed=json.loads((ROOT/"内容"/"示例题库.json").read_text(encoding="utf-8-sig"))
            import_batch(c,seed)
            for course in offline.catalogue():
                if course["id"] in ("eng","math","work","ai","tile"):
                    import_batch(c,course["bank"])

def private_path(master,aid):
    folder=master.parent/(master.name+"-private")
    path=folder/(auth.check_id(aid)+".sqlite3")
    auth.guard(folder.resolve().parent==master.parent.resolve() and path.resolve()==master.parent.resolve()/folder.name/path.name)
    return path

def prepare_store(master,common,aid):
    """Only a verified login may initialize a previously unused learner store."""
    common.execute("BEGIN IMMEDIATE")
    known=common.execute("SELECT marked FROM known_store WHERE learner=?",(aid,)).fetchone()
    path=private_path(master,aid)
    exists=path.is_file()
    need(not known or exists,"已登记的学员库缺失。请核对备份，未创建空库。")
    if not exists:
        path.parent.mkdir(exist_ok=True)
        path.touch(exist_ok=False)
    with db_open(path.as_uri()+"?mode=rw") as c:
        c.execute("BEGIN IMMEDIATE")
        if exists:
            backup.verify_owner(c,aid,known is None or known[0])
        if known and known[0]:return
        for sql in (SCHEMA+learning.SCHEMA+offline.SCHEMA+paths.SCHEMA).split(";"):
            if sql.strip():c.execute(sql)
        c.execute("CREATE TABLE IF NOT EXISTS store_owner(singleton INTEGER PRIMARY KEY CHECK(singleton=1),learner TEXT NOT NULL)")
        c.execute("INSERT OR IGNORE INTO store_owner VALUES(1,?)",(aid,))
        backup.verify_owner(c,aid,True)
    common.execute("INSERT INTO known_store VALUES(?,1) ON CONFLICT(learner) DO UPDATE SET marked=1",(aid,))

@contextmanager
def account_db(master,profile):
    auth.guard(profile["role"]=="learner")
    path=private_path(master,profile["id"])
    need(path.is_file(),"已登记的学员库缺失。请核对备份，未创建空库。")
    with db_open(path.as_uri()+"?mode=rw") as c:
        backup.verify_owner(c,profile["id"],True)
        c.executescript("BEGIN IMMEDIATE;\n"+SCHEMA+learning.SCHEMA+offline.SCHEMA+paths.SCHEMA+"\nCOMMIT;")
        c.execute("ATTACH DATABASE ? AS common",(master.resolve().as_uri()+"?mode=ro",))
        c.execute("CREATE TEMP VIEW course_release AS SELECT id,title,revision,book FROM common.course_release")
        c.execute("""CREATE TEMP VIEW question AS SELECT id,version,data FROM common.question q
                     WHERE q.id NOT GLOB 'book.*' OR NOT EXISTS(
                        SELECT 1 FROM common.course_release r
                        WHERE r.id=substr(q.id,1,29) AND r.revision>q.version)""")
        def authorize(action,arg1,arg2,db,source):
            if db=="common":
                if action==sqlite3.SQLITE_READ and arg1 in ("question","course_release"):return sqlite3.SQLITE_OK
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        c.set_authorizer(authorize)
        yield c
def validate_question(q):
    need(isinstance(q,dict),"题目必须是对象")
    need(ident(q.get("id")) and type(q.get("version")) is int and 1<=q["version"]<=2**63-1,"题目 ID 或 version 无效")
    for key in ("course","chapter","skill","prompt","source","explanation"):
        need(text(q.get(key)),f"缺少或无效字段 {key}")
    need(q.get("difficulty") in ("入门","基础","进阶","专业"),"difficulty 无效")
    need(q.get("type") in ("single","multiple","boolean","short"),"题型无效")
    need(type(q.get("points")) is int and 1<=q["points"]<=100,"分值须为 1–100 整数")
    need(isinstance(q.get("prerequisites",[]),list) and all(ident(x) for x in q.get("prerequisites",[])),"先修 ID 无效")
    if q["type"]=="short":
        need(text(q.get("rubric")),"简答题必须有评分要点")
        need(q.get("answer") is None and q.get("options") in (None,[]),"简答题不应有客观答案或选项")
    elif q["type"]=="boolean":
        need(type(q.get("answer")) is bool,"判断题答案必须为 bool")
        need(q.get("options") in (None,[]),"判断题不需要选项")
    else:
        opts=q.get("options")
        need(isinstance(opts,list) and 2<=len(opts)<=10 and all(text(x,1000) for x in opts) and len(set(opts))==len(opts),"选项无效或重复")
        a=q.get("answer")
        if q["type"]=="single":
            need(type(a)is int and 0<=a<len(opts),"单选答案索引无效")
        else:
            need(isinstance(a,list) and a and all(type(x)is int and 0<=x<len(opts) for x in a) and len(a)==len(set(a)),"多选答案索引无效")
    return {k:q[k] for k in ("id","version","course","chapter","skill","prompt","source","explanation","difficulty","type","points")} | {"prerequisites":q.get("prerequisites",[]),"options":q.get("options") or [],"answer":q.get("answer"),"rubric":q.get("rubric","")}
def latest(c):
    return [json.loads(r[0]) for r in c.execute("""SELECT data FROM question q
        WHERE version=(SELECT max(version) FROM question WHERE id=q.id)
        AND (q.id NOT GLOB 'book.*' OR NOT EXISTS(SELECT 1 FROM course_release r
            WHERE r.id=substr(q.id,1,29) AND r.revision>q.version)) ORDER BY id""")]
def import_batch(c,b):
    need(isinstance(b,dict) and type(b.get("schema_version")) is int and b["schema_version"]==1,"不支持的 schema_version")
    need(ident(b.get("batch_id")),"batch_id 无效")
    digest=hashlib.sha256(j(b).encode()).hexdigest()
    old=c.execute("SELECT digest, receipt FROM batch WHERE id=?",(b["batch_id"],)).fetchone()
    if old:
        need(old["digest"]==digest,"batch_id 已存在但内容不同")
        return json.loads(old["receipt"]) | {"duplicate":True}
    kind=b.get("type")
    need(kind in ("questions","reviews"),"type 须为 questions 或 reviews")
    records=b.get("records")
    need(isinstance(records,list) and 1<=len(records)<=1000,"records 需为 1–1000 项")
    count=0
    if kind=="questions":
        for q0 in records:
            q=validate_question(q0); key=(q["id"],q["version"])
            old=c.execute("SELECT data FROM question WHERE id=? AND version=?",key).fetchone()
            if old:
                need(old[0]==j(q),"同一题目版本不得改写")
            else:
                maxv=c.execute("SELECT max(version) FROM question WHERE id=?",(q["id"],)).fetchone()[0]
                need(maxv is None or q["version"]>maxv,"新版本必须递增")
                c.execute("INSERT INTO question VALUES(?,?,?)",(*key,j(q)));count+=1
    else:
        for review in records:
            need(isinstance(review,dict),"评分记录须为对象")
            for key in ("attempt_id","question_id"):
                need(ident(review.get(key)),f"{key} 无效")
            need(type(review.get("question_version")) is int and 1<=review["question_version"]<=2**63-1,"question_version 无效")
            need(type(review.get("score")) is int and text(review.get("feedback")),"请提供整数评分及依据")
            a=c.execute("SELECT result FROM attempt WHERE id=?",(review["attempt_id"],)).fetchone()
            need(a and a[0],"找不到已提交作答")
            result=json.loads(a[0])
            target=next((x for x in result["items"] if x["id"]==review["question_id"] and x["version"]==review["question_version"]),None)
            need(target and target["type"]=="short" and target["status"]=="pending","题目非待批改简答题")
            need(0<=review["score"]<=target["points"],"分数超出范围")
            target.update(score=review["score"],status="graded",feedback=review["feedback"],review_date=None)
            summarize(result)
            c.execute("UPDATE attempt SET result=? WHERE id=?",(j(result),review["attempt_id"]));count+=1
    receipt={"schema_version":1,"batch_id":b["batch_id"],"status":"ok","count":count,"duplicate":False,"errors":[]}
    c.execute("INSERT INTO batch VALUES(?,?,?)",(b["batch_id"],digest,j(receipt)))
    return receipt
def summarize(r):
    r["score"]=sum(x["score"] for x in r["items"] if x["score"] is not None)
    r["graded_points"]=sum(x["points"] for x in r["items"] if x["score"] is not None)
    r["max_points"]=sum(x["points"] for x in r["items"])
    r["pending"]=sum(x["status"]=="pending" for x in r["items"])
    return r
def public_question(q):
    return {k:q[k] for k in ("id","version","course","chapter","skill","prompt","difficulty","type","points","options")}
def select_questions(c,p):
    need(isinstance(p,dict),"请求格式无效")
    course=p.get("course","全部");chapter=p.get("chapter","")
    need(text(course,200) and (chapter=="" or text(chapter,200)) and (course!="全部" or chapter==""),"课程或章节无效")
    n=p.get("count",10);need(type(n) is int and 1<=n<=30,"题数须为1–30")
    qs=[q for q in latest(c) if (course=="全部" or q["course"]==course) and (not chapter or q["chapter"]==chapter)]
    return course,chapter,n,qs
def start(c,p):
    course,chapter,n,qs=select_questions(c,p)
    mode=p.get("mode","practice")
    need(mode in ("practice","daily","exam","review","adaptive"),"学习模式无效")
    if mode in ("review","adaptive"):
        qs=learning.review_queue(c,qs,adaptive=mode=="adaptive")
    need(bool(qs),"当前没有需要复习的题，可以自由练习或先休息" if mode in ("review","adaptive") else "当前选择没有题目")
    if mode=="daily":
        offset=int(hashlib.sha256((today()+course).encode()).hexdigest()[:8],16)%len(qs)
        qs=qs[offset:]+qs[:offset]
    qs=qs[:n]
    started=now(); deadline=None
    if mode=="exam":
        mins=p.get("minutes",20); need(type(mins)is int and 1<=mins<=120,"考试时长须为1–120分钟")
        deadline=started+mins*60
    return create_attempt(c,mode,course,qs,started,deadline)

def create_attempt(c,mode,course,qs,started,deadline=None):
    aid=uuid.uuid4().hex
    c.execute("INSERT INTO attempt VALUES(?,?,?,?,?,?,NULL,NULL)",(aid,mode,course,started,deadline,j(qs)))
    out={"attempt_id":aid,"mode":mode,"deadline":deadline,"questions":[public_question(q) for q in qs]}
    if mode!="exam":
        c.execute("INSERT INTO practice_draft VALUES(?,0,0,'{}',0,?,?)",(aid,len(qs),time.time_ns()))
        out["revision"]=0
    return out
def safe_answer(q,a):
    if a is None:return None
    typ=q["type"]
    if typ=="short":
        need(isinstance(a,str) and len(a)<=10000,"简答答案格式无效或过长")
    elif typ=="boolean":need(type(a)is bool,"判断答案无效")
    elif typ=="single":need(type(a)is int and 0<=a<len(q["options"]),"单选答案无效")
    else:
        need(isinstance(a,list) and len(a)<=len(q["options"]) and all(type(x)is int and 0<=x<len(q["options"]) for x in a) and len(a)==len(set(a)),"多选答案无效")
        a=sorted(a)
    return a
class DraftConflict(Exception):
    """The caller is editing an earlier revision of the same attempt."""

def single_drafts(c,questions):
    # Never consume a partially answered multi-question paper or an exam.
    active={learning.key(q):q for q in questions}
    found={}
    for aid,snapshot in c.execute("""SELECT a.id,a.snapshot FROM practice_draft d
            JOIN attempt a ON a.id=d.attempt_id WHERE d.total=1 AND a.result IS NULL
            AND a.deadline IS NULL AND a.mode!='exam' ORDER BY d.updated_ns DESC,d.rowid DESC"""):
        saved=json.loads(snapshot)
        if len(saved)!=1:continue
        k=learning.key(saved[0])
        if k in active and j(active[k])==j(saved[0]):found.setdefault(k,aid)
    return found

def start_retry(c,p):
    need(set(p)=={"offset","start","attempt_id","question_id","version","target_version","latest"}
         and ident(p["attempt_id"]) and ident(p["question_id"]) and isinstance(p["start"],str)
         and (p["latest"] is None or ident(p["latest"]))
         and all(type(p[k]) is int and p[k]>0 for k in ("version","target_version")),"请从周报选择题目。")
    # Rebuild the selection under BEGIN IMMEDIATE. Never trust a browser snapshot.
    qs=latest(c)
    results=learning.all_results(c)
    singles=single_drafts(c,qs)
    report=weekly.targets(weekly.report(results,qs,p["offset"]),results,qs,singles)
    row=next((x for x in report["evidence"] if x["status"]=="wrong"
              and all(x[k]==p[k] for k in ("attempt_id","question_id","version"))),None)
    target=row["target"] if row else {}
    if (report["start"]!=p["start"] or target.get("state") not in ("wrong","fresh")
            or target["version"]!=p["target_version"] or target["latest"]!=p["latest"]):
        raise DraftConflict("作答、题版或周次已变化。请回到周报查看最新状态。")
    q=next(q for q in qs if q["id"]==row["question_id"])
    old=singles.get(learning.key(q))
    mode="review" if row["current"] else "practice"
    paper=draft(c,"open",{"attempt_id":old}) if old else create_attempt(c,mode,q["course"],[q],now())
    # The first source stays attached when two devices reuse the same draft.
    c.execute("""INSERT INTO retry_origin VALUES(?,?,?,?) ON CONFLICT(attempt_id) DO NOTHING""",
              (paper["attempt_id"],row["attempt_id"],q["id"],row["version"]))
    return paper|{"reused":bool(old),"retry":True}

def start_application(c,p):
    need(set(p)=={"attempt_id","question_id","version","target_id","target_version"}
         and all(ident(p[k]) for k in ("attempt_id","question_id","target_id"))
         and all(type(p[k]) is int and p[k]>0 for k in ("version","target_version")),
         "请从订正记录选择换题检验。")
    qs=latest(c)
    cards,_=application.choices(c,qs,learning.all_results(c))
    card=next((x for x in cards.values() if x["state"] in ("ready","draft") and application.command(x)==p),None)
    if not card:raise DraftConflict("换题条件已变化，请重新查看学习记录。")
    if card["state"]=="draft":
        return draft(c,"open",{"attempt_id":card["target"]["attempt_id"]})|{"reused":True}
    q=next(q for q in qs if q["id"]==p["target_id"])
    paper=create_attempt(c,"practice",q["course"],[q],now())
    c.execute("INSERT INTO application_origin VALUES(?,?,?,?)",
              (paper["attempt_id"],p["attempt_id"],p["question_id"],p["version"]))
    return paper|{"application":True,"reused":False}

def start_due(c,p):
    need(set(p)=={"question_id","version","attempt_id","plan_id","due_at"}
         and all(ident(p[k]) for k in ("question_id","attempt_id","plan_id"))
         and all(type(p[k]) is int and p[k]>0 for k in ("version","due_at")),
         "请从复习效果中选择到期题目。")
    qs=latest(c)
    report=retention.report(c,qs,learning.all_results(c))
    row=next((x for x in report["rows"] if x["status"]=="due"
              and all(x[k]==p[k] for k in ("question_id","version","plan_id","due_at"))
              and x["latest"]["attempt_id"]==p["attempt_id"]),None)
    if not row:raise DraftConflict("复习计划、题版或作答已变化，已刷新复习效果。")
    q=next(q for q in qs if q["id"]==row["question_id"])
    old=retention.reusable(c,qs,report).get(learning.key(q))
    paper=draft(c,"open",{"attempt_id":old}) if old else create_attempt(c,"adaptive",q["course"],[q],now())
    return paper|{"dueReview":True,"reused":bool(old)}

def begin_guidance(c,p):
    need(set(p)-{"followup"}=={"mentor","task","criterion","action"} and p["mentor"] in ("Dot","指导老师","自主练习")
         and text(p["task"],1000) and text(p["criterion"],600) and isinstance(p["action"],dict),
         "请填写指导来源、练习要求和验收标准。")
    a=p["action"]
    qs=latest(c)
    results=learning.all_results(c)
    options=coaching.options(c,qs,results)
    if a.get("step")=="wait" or not any(j(x["action"])==j(a) for x in options):
        raise DraftConflict("作答或题版已变，请刷新学情再开始。")
    q=next(q for q in qs if q["id"]==a["question_id"])
    k=learning.key(q)
    if a["step"]=="due":
        row=next(x for x in retention.report(c,qs,results)["rows"] if (x["question_id"],x["version"])==k)
        paper=start_due(c,dict(question_id=k[0],version=k[1],attempt_id=a["source_id"],
                               plan_id=row["plan_id"],due_at=row["due_at"]))
    elif a["step"]=="apply":
        cards,_=application.choices(c,qs,results)
        paper=start_application(c,application.command(cards[application.group(q)]))
    else:
        old=single_drafts(c,[q]).get(k)
        paper=draft(c,"open",{"attempt_id":old}) if old else create_attempt(c,
            "review" if a["step"]=="correct" else "practice",q["course"],[q],now())
        if a["step"]=="correct":
            c.execute("INSERT OR IGNORE INTO retry_origin VALUES(?,?,?,?)",
                      (paper["attempt_id"],a["source_id"],*k))
            paper["retry"]=True
    values={key:p[key].strip() for key in ("mentor","task","criterion")}
    aid=paper["attempt_id"]
    old=coaching.for_paper(c,aid)
    if old and not all(old[key]==value for key,value in values.items()):
        raise DraftConflict("这道题已有指导草稿。请从今日学习继续原练习，交卷后再调整指导。")
    if not old:
        c.execute("""INSERT INTO guidance(attempt_id,source_id,source_question,source_version,mentor,task,criterion,step)
                  VALUES(?,?,?,?,?,?,?,?)""",(aid,a["source_id"],*k,values["mentor"],values["task"],values["criterion"],a["step"]))
    if "followup" in p:
        comparison.attach(c,p["followup"],aid,a,values,bool(old),qs,results,DraftConflict)
    return paper|{"guide":coaching.for_paper(c,aid)}

def result_details(c,result):
    out=learning.decorate(c,result)
    confidence.decorate(c,out,latest(c))
    guide=coaching.for_paper(c,result["attempt_id"])
    if guide:out["guide"]=guide|{"inquiry":recall.protect(c,inquiry.get(c,result["attempt_id"]),now())}
    if guide and guide["step"]=="method":out["method"]=methods.origin(c,result["attempt_id"])
    if guide and guide["step"]=="transfer":out["transfer"]=transfer.origin(c,result["attempt_id"])["practice_id"]
    if guide and guide["step"]=="verify":out["trial"]=trial.origin(c,result["attempt_id"])
    outcomes=retention.matched(c,result)
    if outcomes:out["reviews"]=outcomes
    aid=result["attempt_id"]
    if any(x["recovered"] for x in out["items"]) or c.execute(
            "SELECT 1 FROM application_origin WHERE attempt_id=? OR source_id=?",(aid,aid)).fetchone():
        cards,checks=application.choices(c,latest(c),learning.all_results(c))
        if aid in checks:out["application"]=checks[aid]
        for x in out["items"]:
            card=cards.get(application.group(x))
            if not card:continue
            src=card["source"]
            if (src["question_id"],src["version"])==learning.key(x) and (src["attempt_id"]==aid or x["recovered"]):
                x["application"]=card
    source=c.execute("""SELECT a.result,r.question_id,r.source_version FROM retry_origin r
                      JOIN attempt a ON a.id=r.source_id WHERE r.attempt_id=?""",(result["attempt_id"],)).fetchone()
    if source:
        original=json.loads(source[0])
        item=next(x for x in original["items"] if learning.key(x)==(source[1],source[2]))
        origin=dict(attempt_id=original["attempt_id"],submitted=original["submitted"],
                    question_id=source[1],version=source[2],score=item["score"],points=item["points"])
        if source[2]==result["items"][0]["version"]:origin["response"]=item["response"]
        out["origin"]=origin
    return out

def start_recommended(c,p):
    # Re-evaluate under the write transaction. Never accept client-supplied paper content.
    qs=latest(c)
    results=learning.all_results(c)
    snapshot=learning.review_snapshot(c,results)
    path=paths.project(c,qs,results,validate_question,snapshot)
    step=path["next"]
    if (not step or not step["question_id"] or type(p.get("version")) is not int or
            p!={"goal":path["goal"],**{k:step[k] for k in ("question_id","version","action")}}):
        raise DraftConflict("学习建议已变，请刷新后再试。")
    key=(step["question_id"],step["version"])
    if step["action"] in ("错题回忆","换种方法") and key in snapshot["cards"]:
        aid=snapshot["seen"][key]["last_attempt"]
        source=next(r for r in results if r["attempt_id"]==aid)
        review=source
        if step["action"]=="换种方法":
            # The missed review itself can be the second miss, before any retry is linked.
            parents=dict(c.execute("""SELECT r.attempt_id,r.source_id FROM retry_origin r
                JOIN attempt a ON a.id=r.attempt_id WHERE r.question_id=? AND r.source_version=?
                AND a.mode='adaptive' AND a.started>=?""",(*key,snapshot["cards"][key]["due_at"])))
            root=aid
            while root in parents:root=parents.pop(root)
            review=next((r for r in results if r["attempt_id"]==root),None) if root!=aid else source
        if review and any(x["status"]=="wrong" and (x["answer"]["question_id"],x["answer"]["version"])==key
                          for x in retention.matched(c,review)):
            # Starts are second-granular. Resume only the retry linked to this missed review.
            question=next(q for q in qs if learning.key(q)==key)
            saved=c.execute("""SELECT r.attempt_id FROM retry_origin r
                JOIN practice_draft d ON d.attempt_id=r.attempt_id JOIN attempt a ON a.id=r.attempt_id
                WHERE r.source_id=? AND r.question_id=? AND r.source_version=? AND a.snapshot=?
                AND a.started>=? ORDER BY d.updated_ns DESC LIMIT 1""",(aid,*key,j([question]),source["submitted"])).fetchone()
            if saved:return draft(c,"open",{"attempt_id":saved[0]})
            paper=create_attempt(c,"adaptive",question["course"],[question],now())
            c.execute("INSERT INTO retry_origin VALUES(?,?,?,?)",(paper["attempt_id"],aid,*key))
            return paper|{"retry":True}
    q=next(q for q in qs if q["id"]==step["question_id"])
    # A draft opened before this review was due cannot count as delayed recall.
    old=c.execute("""SELECT d.attempt_id FROM practice_draft d JOIN attempt a ON d.attempt_id=a.id
                     WHERE a.snapshot=? AND a.result IS NULL AND a.deadline IS NULL AND a.mode!='exam'
                     AND a.started>=? ORDER BY d.updated_ns DESC LIMIT 1""",(j([q]),step["due_at"] or 0)).fetchone()
    if old:return draft(c,"open",{"attempt_id":old[0]})
    mode="practice" if step["action"] in ("起点诊断","换例应用") else "adaptive"
    return create_attempt(c,mode,q["course"],[q],now())

def checked_answers(qs,answers):
    need(isinstance(answers,dict) and set(answers)<=set(q["id"] for q in qs),"答案格式或题号无效")
    return {q["id"]:safe_answer(q,answers.get(q["id"])) for q in qs}

def draft_list(c):
    # Summaries do not include private free text or the answer-bearing snapshot.
    rows=c.execute("""SELECT d.attempt_id,a.mode,a.course,d.position,d.answered,d.total,
                      d.updated_ns/1000000000 AS updated,d.revision
                      FROM practice_draft d JOIN attempt a ON a.id=d.attempt_id
                      WHERE a.result IS NULL AND a.deadline IS NULL AND a.mode!='exam'
                      ORDER BY d.updated_ns DESC,d.rowid DESC""")
    return [dict(row) for row in rows]

def check_revision(p,revision):
    if type(p.get("revision")) is not int or p["revision"]!=revision:
        raise DraftConflict("另一页面已更新这份练习。当前改动未写入，请先复制需要保留的文字，再重新载入。")

def draft(c,action,p):
    aid=p.get("attempt_id")
    need(ident(aid),"作答标识无效")
    row=c.execute("""SELECT d.*,a.mode,a.snapshot FROM practice_draft d JOIN attempt a ON a.id=d.attempt_id
                     WHERE a.id=? AND a.result IS NULL AND a.mode!='exam' AND a.deadline IS NULL""",(aid,)).fetchone()
    need(row is not None,"练习已交卷、已放弃或不存在，请回到首页刷新。")
    qs=json.loads(row["snapshot"])
    rev=row["revision"]
    if action=="open":
        return {"attempt_id":aid,"mode":row["mode"],"deadline":None,"revision":rev,"guide":coaching.for_paper(c,aid),"predictions":confidence.saved(c,aid),
                "application":bool(c.execute("SELECT 1 FROM application_origin WHERE attempt_id=?",(aid,)).fetchone()),
                "retry":bool(c.execute("SELECT 1 FROM retry_origin WHERE attempt_id=?",(aid,)).fetchone()),
                "position":row["position"],"answers":json.loads(row["answers"]),
                "questions":[public_question(q) for q in qs]}
    if action=="discard":
        check_revision(p,rev)
        trial.remember(c,qs)
        c.execute("DELETE FROM attempt WHERE id=? AND result IS NULL",(aid,))
        return {"discarded":True}
    need(action=="save","未知操作")
    guide=coaching.for_paper(c,aid)
    if "reasoning" in p:
        need(isinstance(p["reasoning"],str) and len(p["reasoning"])<=2000 and guide,
             "学习思路须在指导练习中填写，不超过 2000 字。")
    position=p.get("position")
    need(type(position) is int and 0<=position<len(qs),"当前题号无效")
    clean=checked_answers(qs,p.get("answers"))
    data=j(clean)
    wanted,changed=confidence.prepare(c,p,clean,json.loads(row["answers"]),bool(guide and guide["hint"]))
    # A lost acknowledgement may cause a retry of exactly the same edit.
    if (type(p.get("revision")) is int and p["revision"]==rev-1 and
            not (guide and guide["hint"] and guide["hint"]["revision"]==p["revision"]) and
            not changed and row["position"]==position and row["answers"]==data and
            ("reasoning" not in p or guide["reasoning"]==p["reasoning"])):
        return {"revision":rev,"updated":row["updated_ns"]//10**9}
    check_revision(p,rev)
    if changed:confidence.write(c,aid,qs,wanted)
    if "reasoning" in p:c.execute("UPDATE guidance SET reasoning=? WHERE attempt_id=?",(p["reasoning"],aid))
    updated=time.time_ns()
    answered=sum(learning.actual({"response":v}) for v in clean.values())
    c.execute("""UPDATE practice_draft SET revision=revision+1,position=?,answers=?,
                 answered=?,updated_ns=? WHERE attempt_id=?""",(position,data,answered,updated,aid))
    return {"revision":rev+1,"updated":updated//10**9}

def submit(c,p,lock=True):
    need(isinstance(p,dict) and ident(p.get("attempt_id")) and isinstance(p.get("answers"),dict),"交卷参数无效")
    need("predictions" not in p,"请先在练习中保存把握，不能随交卷补记。")
    # Take a write lock before reading so concurrent duplicate submission cannot overwrite.
    if lock:c.execute("BEGIN IMMEDIATE")
    a=c.execute("SELECT * FROM attempt WHERE id=?",(p["attempt_id"],)).fetchone()
    need(a is not None,"找不到作答记录")
    if a["result"]:return json.loads(a["result"]) | {"duplicate":True}
    need(a["deadline"] is None or now()<=a["deadline"]+3,"考试已超时，未交卷不记分")
    current=c.execute("SELECT revision FROM practice_draft WHERE attempt_id=?",(a["id"],)).fetchone()
    if current and (current[0] or "revision" in p):
        check_revision(p,current[0])
    qs=json.loads(a["snapshot"])
    clean=checked_answers(qs,p["answers"])
    confidence.verify(c,a["id"],clean,DraftConflict)
    items=[]
    for q in qs:
        raw=clean[q["id"]]
        if q["type"]=="short" and not learning.actual({"response":raw}):
            score=0; status="graded"; feedback="未作答，未进入批改。"
        elif q["type"]=="short":
            score=None; status="pending"; feedback="待已授权的教学管理员批改"
        else:
            expected=sorted(q["answer"]) if q["type"]=="multiple" else q["answer"]
            score=q["points"] if raw==expected and type(raw)==type(expected) else 0
            status="graded";feedback=q["explanation"]
        items.append({**public_question(q),"response":raw,"score":score,"status":status,"feedback":feedback,
                      "expected":q["answer"] if q["type"]!="short" else None,
                      "source":q["source"],"review_date":None})
    result=summarize({"attempt_id":a["id"],"mode":a["mode"],"course":a["course"],"submitted":now(),"submitted_at_ns":time.time_ns(),"items":items})
    c.execute("UPDATE attempt SET submission=?,result=? WHERE id=?",(j(clean),j(result),a["id"]))
    # Reveal the agreed criterion only after the answers and reasoning are locked.
    plan=transfer.origin(c,a["id"])
    if plan:c.execute("UPDATE guidance SET criterion=? WHERE attempt_id=?",(plan["criterion"],a["id"]))
    c.execute("""UPDATE guidance SET criterion=(SELECT method FROM method_round WHERE attempt_id=?)
                 WHERE attempt_id=? AND step='method'""",(a["id"],a["id"]))
    c.execute("DELETE FROM practice_draft WHERE attempt_id=?",(a["id"],))
    return result
def create_offline(c,p):
    course,chapter,n,qs=select_questions(c,p)
    need(bool(qs),"当前课程/章节没有题目，请先导入题库")
    lecture=None
    if course!="全部" and qs[0]["id"].startswith(studio.PREFIX):
        book=studio.edition(c,studio.course_id(course),qs[0]["version"])
        lecture=book["lecture"]
    return offline.create(c,course,chapter,qs[:n],public_question,lecture)
def import_offline(c,p):
    need(isinstance(p,dict) and set(p)=={"schema_version","type","batch_id","pack_id","versions","answers"} and type(p.get("schema_version")) is int and p["schema_version"]==1 and p.get("type")=="offline_answers","离线回传格式无效")
    pack_id=p.get("pack_id")
    need(ident(pack_id) and p.get("batch_id")==pack_id and isinstance(p.get("versions"),dict) and isinstance(p.get("answers"),dict),"离线包 ID 或答案无效")
    row=c.execute("SELECT * FROM offline_pack WHERE id=?",(pack_id,)).fetchone()
    need(row is not None,"找不到此离线包；请回到生成它的同一个学习系统")
    qs=json.loads(row["snapshot"])
    versions={q["id"]:q["version"] for q in qs}
    need(j(p["versions"])==j(versions),"题目版本与发包快照不一致")
    need(set(p["answers"])<=set(versions),"回传含有不属于离线包的题目")
    clean={q["id"]:safe_answer(q,p["answers"].get(q["id"])) for q in qs}
    need(any(learning.actual({"response":a}) for a in clean.values()),"至少实际作答一题才可回传")
    digest=hashlib.sha256(j(clean).encode()).hexdigest()
    if row["receipt"]:
        need(digest==row["answer_digest"],"这个离线包已提交不同答案；不会覆盖旧成绩，请新建练习包")
        return json.loads(row["receipt"]) | {"duplicate":True}
    need(not offline.changed(qs,offline.current_versions(c)),"题目已有更新，旧包无法计分。请保留原答案，在「我的离线包」中重新选题。")
    # One DB transaction for idempotency, grades and receipt; never trust client scores or timestamps.
    c.execute("INSERT INTO attempt VALUES(?,?,?,?,?,?,NULL,NULL)",(pack_id,"offline",row["course"],row["created"],None,row["snapshot"]))
    result=submit(c,{"attempt_id":pack_id,"answers":clean},lock=False)
    receipt={"schema_version":1,"batch_id":pack_id,"status":"ok","count":len(qs),"duplicate":False,"errors":[],"attempt_id":result["attempt_id"],"pending":result["pending"]}
    c.execute("UPDATE offline_pack SET answer_digest=?,receipt=? WHERE id=?",(digest,j(receipt),pack_id))
    return receipt
def export(c):
    results=[json.loads(x[0]) for x in c.execute("SELECT result FROM attempt WHERE result IS NOT NULL ORDER BY started DESC")]
    pending=[];wrong=[];rubrics={}
    for r in results:
        for x in r["items"]:
            record=dict(x,attempt_id=r["attempt_id"])
            if x["status"]=="pending":
                # Rubric is only exported for submitted short answers, never exposed before exam.
                key=(x["id"],x["version"])
                if key not in rubrics:
                    q=c.execute("SELECT data FROM question WHERE id=? AND version=?",key).fetchone()
                    rubrics[key]=json.loads(q[0])["rubric"] if q else ""
                record["rubric"]=rubrics[key]
                pending.append(record)
            elif learning.actual(x) and x["score"]<x["points"]:wrong.append(record)
    ratings=[dict(x) for x in c.execute("SELECT attempt_id,question_id,version,rating,rated_at,due_at FROM review_event ORDER BY rated_at")]
    return {"schema_version":1,"type":"learning_records","generated":now(),"results":results,"pending":pending,"wrong":wrong,"review_ratings":ratings}
def dashboard(c,qs=None,results=None):
    if qs is None:qs=latest(c)
    courses={}
    for q in qs:
        x=courses.setdefault(q["course"],{"name":q["course"],"count":0,"chapters":[]})
        x["count"]+=1
        if q["chapter"] not in x["chapters"]:x["chapters"].append(q["chapter"])
    if results is None:results=learning.all_results(c)
    snapshot=learning.review_snapshot(c,results)
    progress=learning.learning_progress(c,qs,results,snapshot)
    route=paths.project(c,qs,results,validate_question,snapshot)
    history=sorted(results,key=learning.stamp,reverse=True)[:50]
    pending=sum(a["pending"] for a in results)
    guide=coaching.overview(c)
    at=now()
    return {"shelf":shelf.overview(c,at),"labs":labs.recent(c),"picture_coach":coach.dashboard(c,at),"picture_cases":scenes.pending(c),"pictures":pictures.dashboard(c,at),"picture_win":pictures.recent(c,at),"today":closing.summary(c,results,at),"methods":methods.dashboard(c,qs,results,at,guide),"transfers":transfer.dashboard(c,qs,results,at),"focus":priority.home(c,qs,results,at),"recall":recall.dashboard(c,at),"inquiries":inquiry.summary(c),"guide":guide,"courses":list(courses.values()),"questions":len(qs),"pending":pending,"wrong":progress["current_wrong"],"attempt_count":len(results),"learning":progress,"path":route,"history":[{k:a[k] for k in ("attempt_id","mode","course","submitted","score","graded_points","max_points","pending")} for a in history]}
def teaching(master,c,me,action,p):
    # The master transaction holds the authorization until the private commit.
    aid=auth.assigned(c,me,p.get("id"))
    path=private_path(master,aid)
    known=c.execute("SELECT marked FROM known_store WHERE learner=?",(aid,)).fetchone()
    need(not known or path.is_file(),"已登记的学员库缺失，请先核对备份。")
    if action=="pending":
        if not path.is_file():return []
        pending=[]
        with db_open(path.resolve().as_uri()+"?mode=ro") as private:
            backup.verify_owner(private,aid,known and known[0])
            for row in private.execute("SELECT id,result,snapshot FROM attempt WHERE result IS NOT NULL"):
                result=json.loads(row["result"])
                if not result["pending"]:continue
                rubric={(q["id"],q["version"]):q["rubric"] for q in json.loads(row["snapshot"]) if q["type"]=="short"}
                for x in result["items"]:
                    if x["type"]=="short" and x["status"]=="pending":
                        pending.append({k:x[k] for k in ("id","version","prompt","points","response")} |
                                       {"attempt_id":row["id"],"rubric":rubric[x["id"],x["version"]]})
        return pending
    auth.guard(action=="grade" and set(p)=={"id","batch"} and path.is_file())
    b=p["batch"]
    auth.guard(isinstance(b,dict) and b.get("type")=="reviews")
    need(ident(b.get("batch_id")),"批次无效")
    scoped=hashlib.sha256((p["id"]+":"+b["batch_id"]).encode()).hexdigest()
    with db_open(path.resolve().as_uri()+"?mode=rw") as private:
        private.execute("BEGIN IMMEDIATE")
        backup.verify_owner(private,aid,known and known[0])
        receipt=import_batch(private,b|{"batch_id":scoped})
    return receipt|{"batch_id":b["batch_id"]}

def operation(master,c,me,path,p):
    role=me["role"]
    if path.startswith("/api/backup/"):
        auth.guard(role=="super")
        return backup.operation(master,path.rsplit("/",1)[1],p,VERSION)
    if path in ("/api/account/list","/api/account/invite","/api/account/revoke","/api/account/change",
                "/api/account/assign","/api/account/unassign"):
        return auth.manage(c,me,path.rsplit("/",1)[1],p)
    if path=="/api/teaching/links":return auth.links(c,me)
    if path=="/api/teaching/consent":return auth.consent(c,me,p)
    if path in ("/api/teaching/pending","/api/teaching/grade"):
        return teaching(master,c,me,path.rsplit("/",1)[1],p)
    if path.startswith("/api/studio/"):
        auth.guard(role=="content")
        return studio.handle(c,me["id"],path.rsplit("/",1)[-1],p,latest,validate_question,import_batch,DraftConflict)
    if path=="/api/edition":
        auth.guard(role in ("learner","content"))
        need(type(p.get("revision")) is int,"请指定讲义版本")
        return studio.edition(c,p.get("id"),p["revision"])
    if path=="/api/courses":
        auth.guard(role in ("content","learner"))
        courses=offline.course_listing(latest(c))
        try:
            sources=paths.read()["sources"]
            for book in courses:
                src=sources.get(book["id"])
                if src and paths.digest(book["lecture"])==src["sha256"]:
                    book.update(file=src["lecture"],revision=src["revision"],extra=src.get("extra",""))
        except (KeyError,ValueError,OSError,AttributeError,TypeError):
            pass
        return courses+studio.listing(c)
    if path=="/api/course/import":
        auth.guard(role=="content")
        need(ident(p.get("course_id")),"课程 ID 无效")
        batch=offline.import_course(p["course_id"])
        auth.guard(batch.get("type")=="questions")
        return import_batch(c,batch)
    if path=="/api/import" and p.get("type")=="questions":
        auth.guard(role=="content")
        studio.check_external(c,p)
        return import_batch(c,p)
    auth.guard(role=="learner")
    if path=="/api/import":auth.guard(p.get("type")=="offline_answers")
    with account_db(master,me) as private:
        if path=="/api/shelf":
            private.execute("BEGIN")
            return shelf.records(private,now())
        if path=="/api/offline/list":
            private.execute("BEGIN")
            return offline.history(private)
        if path=="/api/offline/download":
            need(set(p)=={"pack_id"} and ident(p["pack_id"]),"请选择一个离线包。")
            private.execute("BEGIN")
            return offline.reopen(private,p["pack_id"],public_question)
        if path=="/api/checklist":
            private.execute("BEGIN")
            return audit.report(private,me["id"],VERSION)
        if path=="/api/dashboard":
            private.execute("BEGIN")
            return dashboard(private)|{"drafts":draft_list(private)}
        if path=="/api/guide/compare":
            need(set(p)=={"attempt_id"},"请只选择一次指导练习。")
            private.execute("BEGIN")
            out=comparison.compare(private,latest(private),learning.all_results(private),p["attempt_id"])
            if out.get("attempt_id"):
                linked=trial.origin(private,out["attempt_id"])
                if linked:out["trial"]=linked
                follow=transfer.origin(private,out["attempt_id"])
                if follow:out["transfer_source"]=follow["practice_id"]
            return out
        if path=="/api/picture/lab-open":
            private.execute("BEGIN")
            return labs.open_record(private,p)
        if path=="/api/picture/coach-open":
            private.execute("BEGIN")
            return coach.read(private,p,now())
        if path=="/api/picture/open":
            private.execute("BEGIN")
            return pictures.read(private,p,now())
        if path=="/api/day/open":
            private.execute("BEGIN")
            return closing.read(private,p,now())
        if path=="/api/method/open":
            methods.validate(p,"open")
            private.execute("BEGIN")
            return methods.evaluate(private,p["source_id"],p["round"],latest(private),learning.all_results(private),now())
        if path=="/api/confidence/open":
            confidence.validate(p)
            private.execute("BEGIN")
            return confidence.review(private,p,latest(private))
        if path=="/api/transfer/open":
            transfer.validate(p,"open")
            private.execute("BEGIN")
            return transfer.evaluate(private,p["practice_id"],latest(private),learning.all_results(private),now())
        if path=="/api/guide/trial/open":
            trial.validate(p)
            private.execute("BEGIN")
            return trial.inspect_trial(private,p["attempt_id"],p["round"],latest(private),learning.all_results(private),now())
        if path=="/api/guide/recall/open":
            need(set(p)=={"attempt_id"} and (p["attempt_id"] is None or ident(p["attempt_id"])),"请选择一条追问。")
            private.execute("BEGIN")
            return recall.view(private,p["attempt_id"],now())
        if path=="/api/guide/inquiries":return inquiry.menu(private)
        if path=="/api/guide/options":
            private.execute("BEGIN")
            return coaching.options(private,latest(private),learning.all_results(private))
        if path=="/api/retention":
            private.execute("BEGIN")
            results=learning.all_results(private)
            qs=latest(private)
            report=retention.report(private,qs,results)
            retention.reusable(private,qs,report)
            report["dashboard"]=dashboard(private,qs,results)|{"drafts":draft_list(private)}
            return report
        if path in ("/api/weekly","/api/skills"):
            by_skill=path=="/api/skills"
            need(set(p)==({"weeks"} if by_skill else {"offset"}),"请只指定统计周次。")
            private.execute("BEGIN")
            results=learning.all_results(private)
            qs=latest(private)
            singles=single_drafts(private,qs)
            if by_skill:
                report=weekly.skills(results,qs,singles,p["weeks"])
                if report["groups"]:
                    cards,_=application.choices(private,qs,results)
                    for g in report["groups"]:
                        card=cards.get(application.group(g))
                        if card and any(row["question_id"]==card["source"]["question_id"] for row in g["rows"]):
                            g["application"]=card
            else:
                stamp=now()
                report=weekly.targets(weekly.report(results,qs,p["offset"],stamp),results,qs,singles)
                report["priority"]=priority.report(private,report,qs,results,stamp)
                report["transfers"]=transfer.week(private,report,qs,results,stamp)
                report["confidence"]=confidence.week(private,report,qs,results)
                report["pictures"]=pictures.week(private,report,stamp)
                report["picture_coach"]=coach.week(private,report,stamp)
                report["labs"]=labs.week(private,report)
                report["shelf"]=shelf.week(private,report)
                report["reflections"]=closing.week(private,report)
                report["methods"]=methods.week(private,report,qs,results,stamp)
            # The next action and this week's evidence must share one read snapshot.
            if by_skill or p["offset"]==0:
                report["dashboard"]=dashboard(private,qs,results)|{"drafts":draft_list(private)}
            return report
        if path=="/api/export":return export(private)|{"account_id":me["id"],"username":me["username"]}
        if path.startswith("/api/results/"):
            aid=path.removeprefix("/api/results/")
            need(ident(aid),"作答标识无效")
            row=private.execute("SELECT result FROM attempt WHERE id=?",(aid,)).fetchone()
            need(row and row[0],"找不到已交卷记录")
            return result_details(private,json.loads(row[0]))
        if path=="/api/start":return start(private,p)
        if path=="/api/submit":return result_details(private,submit(private,p))
        private.execute("BEGIN IMMEDIATE")
        if path=="/api/shelf/change":
            return shelf.change(private,p,now(),DraftConflict)
        if path=="/api/picture/lab-save":
            return labs.store(private,p,now(),DraftConflict)
        if path in ("/api/picture/coach-save","/api/picture/coach-commit","/api/picture/coach-pause"):
            return coach.change(private,p,path.rsplit("/",1)[1],now(),DraftConflict)
        if path in ("/api/picture/scene","/api/picture/scene-save","/api/picture/scene-submit","/api/picture/scene-review"):
            return scenes.change(private,p,path.rsplit("/",1)[1],now(),DraftConflict)
        if path in ("/api/picture/plan","/api/picture/cancel","/api/picture/save","/api/picture/submit"):
            return pictures.change(private,p,path.rsplit("/",1)[1],now(),DraftConflict)
        if path in ("/api/day/close","/api/day/resume"):
            return closing.change(private,p,now(),path=="/api/day/close",DraftConflict)
        if path in ("/api/method/plan","/api/method/start","/api/method/stop","/api/method/review"):
            return methods.change(private,p,path.rsplit("/",1)[1],latest(private),learning.all_results(private),now(),create_attempt,draft,DraftConflict)
        if path=="/api/confidence/start":
            return confidence.start(private,p,latest(private),now(),create_attempt,draft,single_drafts,DraftConflict)
        if path in ("/api/transfer/plan","/api/transfer/cancel","/api/transfer/start"):
            return transfer.change(private,p,path.rsplit("/",1)[1],latest(private),learning.all_results(private),now(),create_attempt,draft,DraftConflict)
        if path=="/api/weekly/focus":
            return priority.change(private,p,latest(private),learning.all_results(private),now(),DraftConflict)
        if path=="/api/weekly/focus/start":
            return priority.start(private,p,latest(private),learning.all_results(private),now(),create_attempt,draft,single_drafts,DraftConflict)
        if path=="/api/weekly/retry":return start_retry(private,p)
        if path=="/api/skills/apply":return start_application(private,p)
        if path=="/api/retention/start":return start_due(private,p)
        if path=="/api/guide/start":return begin_guidance(private,p)
        if path=="/api/guide/hint":return hints.reveal(private,p,DraftConflict)
        if path=="/api/guide/trial/start":
            return trial.start(private,p,latest(private),learning.all_results(private),now(),create_attempt,draft,DraftConflict)
        if path=="/api/guide/recall":return recall.save(private,p,now(),DraftConflict)
        if path=="/api/guide/inquiry":return inquiry.save(private,p,DraftConflict,now())
        if path=="/api/guide/check":return comparison.save(private,p,DraftConflict)
        if path=="/api/guide/reflect":return coaching.reflect(private,p,DraftConflict)
        if path=="/api/path/select":return paths.select(private,p)
        if path=="/api/path/start":return start_recommended(private,p)
        if path.startswith("/api/draft/"):return draft(private,path.rsplit("/",1)[-1],p)
        if path=="/api/rate":
            need(type(p.get("version")) is int and 1<=p["version"]<=2**63-1,"题目版本无效")
            if ident(p.get("question_id")):
                private.execute("INSERT OR IGNORE INTO main.question SELECT id,version,data FROM question WHERE id=? AND version=?",(p["question_id"],p["version"]))
            return learning.rate(private,p)
        if path=="/api/offline/create":return create_offline(private,p)
        if path=="/api/import":return import_offline(private,p)
    auth.guard(False)

GET={"/api/shelf","/api/dashboard","/api/export","/api/courses","/api/studio/draft","/api/account/list","/api/teaching/links","/api/account/me"}
GET.update({"/api/guide/inquiries","/api/guide/options","/api/retention","/api/backup/list","/api/checklist","/api/offline/list"})
POST={"/api/shelf/change","/api/start","/api/submit","/api/rate","/api/offline/create","/api/import","/api/course/import",
      "/api/draft/open","/api/draft/save","/api/draft/discard",
      "/api/path/select","/api/path/start",
      "/api/picture/lab-open","/api/picture/lab-save",
      "/api/picture/coach-open","/api/picture/coach-save","/api/picture/coach-commit","/api/picture/coach-pause",
      "/api/picture/scene","/api/picture/scene-save","/api/picture/scene-submit","/api/picture/scene-review",
      "/api/picture/open","/api/picture/plan","/api/picture/cancel","/api/picture/save","/api/picture/submit",
      "/api/day/open","/api/day/close","/api/day/resume","/api/method/open","/api/method/plan","/api/method/start","/api/method/review","/api/method/stop",
      "/api/confidence/open","/api/confidence/start","/api/transfer/open","/api/transfer/start","/api/transfer/plan","/api/transfer/cancel",
      "/api/weekly","/api/weekly/focus","/api/weekly/focus/start","/api/weekly/retry","/api/skills","/api/skills/apply","/api/retention/start","/api/guide/start","/api/guide/reflect","/api/guide/compare","/api/guide/check","/api/guide/trial/open","/api/guide/trial/start","/api/guide/recall","/api/guide/recall/open","/api/guide/inquiry","/api/guide/hint","/api/offline/download","/api/backup/create","/api/backup/verify","/api/backup/restore",
      "/api/studio/inspect","/api/studio/preview","/api/studio/publish","/api/studio/questions","/api/edition",
      "/api/account/invite","/api/account/revoke","/api/account/change","/api/account/assign","/api/account/unassign",
      "/api/teaching/consent","/api/teaching/pending","/api/teaching/grade"}

def make_server(dbpath,port=8877,lan=None):
    dbpath=Path(dbpath).resolve()
    live_uri=dbpath.as_uri()+"?mode=rw"
    recovered=bool(backup.ID.fullmatch(dbpath.parent.name) and dbpath.parent.parent.name=="恢复副本")
    need(not (recovered and lan),"恢复副本只在本机打开。")
    bind=lan.binding.address if lan else "127.0.0.1"
    sessions=auth.Sessions()
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data=None,content_type="application/json; charset=utf-8",cookie=None):
            body=j(data).encode() if content_type.startswith("application/json") else data
            self.send_response(status);self.send_header("Content-Type",content_type);self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            if cookie:self.send_header("Set-Cookie",cookie)
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; connect-src 'self'")
            self.end_headers();self.wfile.write(body)
        def check(self,write=False):
            host=self.headers.get("Host","")
            port=self.server.server_port
            hosts=(f"{bind}:{port}",) if lan else (f"127.0.0.1:{port}",f"localhost:{port}")
            if len(self.headers.get_all("Host",[]))!=1 or host not in hosts or (lan and not lan.permits_peer(self.client_address[0])):return False
            if write:
                origin=self.headers.get("Origin")
                if origin!="http://"+host or self.headers.get("Transfer-Encoding"):return False
                if any(len(self.headers.get_all(h,[]))!=1 for h in ("Origin","Content-Length","X-Learning-Request","Content-Type")):return False
                if self.headers.get("X-Learning-Request")!="1" or self.headers.get("Content-Type","").split(";")[0]!="application/json":return False
            return True
        def protected(self,path,p=None):
            identity=sessions.identity(self.headers.get("Cookie",""))
            if not identity:
                self.reply(401,{"error":"请先登录"});return
            with db_open(live_uri) as c:
                # Serialize permission changes with protected writes across listeners.
                # These reports POST only the selection. Reserving a writer on the master
                # can block a parallel reader attaching that same master to its learner DB.
                reading=p is None or path in ("/api/picture/lab-open","/api/picture/coach-open","/api/picture/open","/api/day/open","/api/method/open","/api/confidence/open","/api/transfer/open","/api/guide/trial/open","/api/guide/recall/open","/api/guide/compare","/api/weekly","/api/skills")
                c.execute("BEGIN" if reading else "BEGIN IMMEDIATE")
                me=auth.profile(c,*identity)
                if not me or (lan and me["role"]!="learner"):
                    self.reply(401,{"error":"会话已失效"},cookie=sessions.clear_cookie());return
                auth.guard(self.headers.get("X-Learning-Account",me["id"])==me["id"])
                if p is None:auth.guard(path in GET or path.startswith("/api/results/"))
                else:auth.guard(path in POST and isinstance(p,dict))
                if path=="/api/account/me":
                    out=me|{"recovery":dbpath.parent.name} if recovered else me
                else:out=operation(dbpath,c,me,path,p)
                # The private transaction has committed. Keep the master reservation through
                # that commit, then release it without trying to commit an empty write while
                # a concurrent dashboard still holds a read lock on the master.
                if not reading and (path.startswith("/api/picture/") or path=="/api/shelf/change") and c.in_transaction and not c.total_changes:
                    c.rollback()
            self.reply(200,out)
        def do_GET(self):
            if not self.check():self.reply(403,{"error":"来源地址或主机无效"});return
            path=urlsplit(self.path).path
            if path=="/api/health" and not lan:
                self.reply(200,{"app":"xiaoy-development","version":VERSION,"status":"ready","recovery":recovered});return
            if path=="/shelf-data.json":
                try:self.reply(200,shelf.catalog())
                except ValueError as error:self.reply(503,{"error":str(error)})
                return
            if path in ("/","/shelf.html","/shelf.css","/shelf.js","/shelf-host.js","/shelf-models.js","/app.js","/drafts.js","/path.js","/style.css","/studio.js","/reader.js","/lecture.js","/course.css","/daily.js","/daily.css","/skills.js","/skills.css","/retention.js","/retention.css","/guide.js","/guide.css","/inquiry.js","/inquiry.css","/recall.js","/recall.css","/trial.js","/trial.css","/priority.js","/priority.css","/transfer.js","/transfer.css","/confidence.js","/confidence.css","/method.js","/method.css","/today.js","/today.css","/visual.js","/visual.css","/picture.js","/picture.css","/coach.js","/coach.css","/lab.js","/lab-data.js","/lab.css","/compare.js","/compare.css","/packages.js","/packages.css"):
                fn="index.html" if path=="/" else path[1:]
                ct=("text/html" if path in ("/","/shelf.html") else "text/css" if path.endswith(".css") else "text/javascript")+"; charset=utf-8"
                self.reply(200,(ROOT/"界面"/fn).read_bytes(),ct);return
            if path=="/api/account/status":
                try:
                    with db_open(live_uri) as c:self.reply(200,{"configured":auth.configured(c)})
                except sqlite3.Error:self.reply(500,{"error":"公共库不可用，请先核对备份。"})
                return
            try:self.protected(path)
            except PermissionError:self.reply(403,{"error":"无权执行此操作"})
            except ValueError as e:self.reply(400,{"error":str(e)})
            except sqlite3.Error:self.reply(500,{"error":"数据库错误"})
        def reject_post(self,status,message):
            # A Windows socket closed with a pending request body can reset
            # before the client receives its 401/403. Never parse rejected data.
            self.close_connection=True
            self.reply(status,{"error":message})
            lengths=self.headers.get_all("Content-Length",[])
            if self.headers.get("Transfer-Encoding") or len(lengths)!=1:return
            if not re.fullmatch(r"[0-9]{1,4}",lengths[0]) or int(lengths[0])>4096:return
            try:
                self.connection.settimeout(0.25)
                self.rfile.read(int(lengths[0]))
            except OSError:pass
        def do_POST(self):
            if not self.check(True):return self.reject_post(403,"仅允许同源请求")
            path=urlsplit(self.path).path
            if path not in ("/api/login","/api/account/setup") and not sessions.identity(self.headers.get("Cookie","")):
                return self.reject_post(401,"请先登录")
            try:
                length=int(self.headers.get("Content-Length",0))
                limit=4096 if path in ("/api/login","/api/account/setup") else 2_000_000
                if path=="/api/studio/inspect" and not lan:limit=17_000_000
                need(0<length<=limit,"文件大小无效")
                p=json.loads(self.rfile.read(length).decode("utf-8-sig"))
                need(isinstance(p,dict),"请求须为对象")
                j(p).encode("utf-8")
                if path=="/api/login":
                    auth.guard(set(p)=={"username","password"})
                    with db_open(live_uri) as c:
                        token,status=sessions.login(c,p,bool(lan))
                        if token:
                            try:
                                aid,epoch=sessions.identity(sessions.make_cookie(token))
                                me=auth.profile(c,aid,epoch)
                                auth.guard(me)
                                if me["role"]=="learner":prepare_store(dbpath,c,aid)
                            except Exception:
                                sessions.logout(sessions.make_cookie(token))
                                raise
                    if not token:
                        errors={401:"账号或密码错误",409:"尚未设置账号，请先用电脑本机模式设置",429:"尝试次数过多，请一分钟后再试"}
                        self.reply(status,{"error":errors[status]});return
                    sessions.logout(self.headers.get("Cookie",""))
                    self.reply(200,{"status":"ok"},cookie=sessions.make_cookie(token));return
                if path=="/api/logout":
                    sessions.logout(self.headers.get("Cookie",""));self.reply(200,{"status":"ok"},cookie=sessions.clear_cookie());return
                if path=="/api/account/setup":
                    with db_open(live_uri) as c:status,out=self.server.activation.register(c,p,bool(lan))
                    self.reply(status,out);return
                self.protected(path,p)
            except DraftConflict as e:self.reply(409,{"error":str(e)})
            except PermissionError:self.reply(403,{"error":"无权执行此操作或授权已失效"})
            except (RecursionError,OverflowError,UnicodeError):self.reply(400,{"error":"数据编码或范围无效"})
            except ValueError as e:
                receipt={"error":str(e)}
                if urlsplit(self.path).path=="/api/import":
                    receipt.update(schema_version=1,batch_id=p.get("batch_id") if isinstance(locals().get("p"),dict) else None,status="error",count=0,errors=[str(e)])
                self.reply(400,receipt)
            except sqlite3.Error:self.reply(500,{"error":"数据库错误"})
        def log_message(self,format,*args):pass
    class StudyServer(ThreadingHTTPServer):
        # A browser may open several connections at once for deferred modules and styles.
        request_queue_size=32
    server=StudyServer((bind,port),Handler)
    server.sessions=sessions
    try:
        init_db(dbpath)
        with db_open(live_uri) as c:server.activation=auth.Activation(not lan and not auth.configured(c))
    except BaseException:
        server.server_close()
        raise
    return server
if __name__=="__main__":
    parser=argparse.ArgumentParser(description="学习助手学习系统")
    parser.add_argument("--port",type=int,default=8877)
    parser.add_argument("--db",type=Path,default=ROOT/"数据"/"xiaoy.sqlite3")
    parser.add_argument("--lan-interface",help="明确指定当前私有物理 Wi-Fi 网卡名")
    parser.add_argument("--lan-ip",help="明确指定当前 Wi-Fi 私有 IPv4")
    args=parser.parse_args()
    lan=None
    if bool(args.lan_interface)!=bool(args.lan_ip):parser.error("LAN 模式必须同时提供 --lan-interface 与 --lan-ip")
    if args.lan_ip:
        if not 1024<=args.port<=65535:parser.error("LAN 端口必须为 1024–65535")
        try:lan=LanAccess(verify_wifi(args.lan_interface,args.lan_ip))
        except ValueError as e:parser.error(str(e))
    try:server=make_server(args.db,args.port,lan)
    except OSError:parser.error("无法绑定指定地址或端口；未开启服务，请检查地址、端口")
    if lan:
        print(f"学习助手学习系统（仅同一可信私有 Wi-Fi）：http://{lan.binding.address}:{server.server_port}",flush=True)
        print("HTTP 未加密，请勿使用公共、访客或不可信 Wi-Fi；不要开启端口转发。",flush=True)
        print("登录使用本机已设置的账号密码；会话最长8小时；Ctrl+C停止。",flush=True)
    else:print(f"学习助手学习系统：http://127.0.0.1:{server.server_port} （Ctrl+C 停止）",flush=True)
    code=server.activation.take_display_code()
    if code:print("首次注册激活码（10分钟有效，仅本窗口显示）：",code,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

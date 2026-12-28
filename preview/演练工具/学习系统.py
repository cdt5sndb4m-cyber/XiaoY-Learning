"""学习助手学习系统 v0.5.0 — 多学科学习与便携离线练习。"""
import hashlib, json, sqlite3, time, uuid, re
from pathlib import Path
from contextlib import contextmanager
import 账号 as auth
import 学习反馈 as learning
import 课程离线 as offline
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parent
COMMON_SCHEMA = """
CREATE TABLE IF NOT EXISTS question(id TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(id,version));
CREATE TABLE IF NOT EXISTS batch(id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL);
"""
SCHEMA = COMMON_SCHEMA + "CREATE TABLE IF NOT EXISTS attempt(id TEXT PRIMARY KEY, mode TEXT NOT NULL, course TEXT NOT NULL, started INTEGER NOT NULL, deadline INTEGER, snapshot TEXT NOT NULL, submission TEXT, result TEXT);"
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
    """仅检查迁移候选。绝不读示例、建新库或补种。"""
    with db_open(path.resolve(strict=True).as_uri()+"?mode=ro") as c:
        need(c.execute("PRAGMA application_id").fetchone()[0]==MIGRATED, "不是迁移候选")
        need(c.execute("SELECT singleton FROM isolation_v1").fetchone()[0]==1 and auth.configured(c),"候选未就绪")

MIGRATED=0x594D4731

def private_path(master,aid):
    folder=master.parent/(master.name+"-private")
    path=folder/(auth.check_id(aid)+".sqlite3")
    auth.guard(folder.resolve().parent==master.parent.resolve() and path.resolve()==master.parent.resolve()/folder.name/path.name)
    return path

@contextmanager
def account_db(master,profile):
    auth.guard(profile["role"]=="learner")
    path=private_path(master,profile["id"])
    path.parent.mkdir(exist_ok=True)
    # No request value is used as a filesystem path. Private tables for each learner.
    with db_open(path) as c:
        c.executescript("BEGIN IMMEDIATE;\n"+SCHEMA+learning.SCHEMA+offline.SCHEMA+"\nCOMMIT;")
        c.execute("ATTACH DATABASE ? AS common",(master.resolve().as_uri()+"?mode=ro",))
        c.execute("CREATE TEMP VIEW question AS SELECT id,version,data FROM common.question")
        def authorize(action,arg1,arg2,db,source):
            if db=="common":
                if action==sqlite3.SQLITE_READ and arg1=="question":return sqlite3.SQLITE_OK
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
    return [json.loads(r[0]) for r in c.execute("SELECT data FROM question q WHERE version=(SELECT max(version) FROM question WHERE id=q.id) ORDER BY id")]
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
    aid=uuid.uuid4().hex
    c.execute("INSERT INTO attempt VALUES(?,?,?,?,?,?,NULL,NULL)",(aid,mode,course,started,deadline,j(qs)))
    return {"attempt_id":aid,"mode":mode,"deadline":deadline,"questions":[public_question(q) for q in qs]}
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
def submit(c,p,lock=True):
    need(isinstance(p,dict) and ident(p.get("attempt_id")) and isinstance(p.get("answers"),dict),"交卷参数无效")
    # Take a write lock before reading so concurrent duplicate submission cannot overwrite.
    if lock:c.execute("BEGIN IMMEDIATE")
    a=c.execute("SELECT * FROM attempt WHERE id=?",(p["attempt_id"],)).fetchone()
    need(a is not None,"找不到作答记录")
    if a["result"]:return json.loads(a["result"]) | {"duplicate":True}
    need(a["deadline"] is None or now()<=a["deadline"]+3,"考试已超时，未交卷不记分")
    qs=json.loads(a["snapshot"])
    need(set(p["answers"])<=set(q["id"] for q in qs),"包含不属于本试卷的题目")
    clean={q["id"]:safe_answer(q,p["answers"].get(q["id"])) for q in qs}
    items=[]
    for q in qs:
        raw=clean[q["id"]]
        if q["type"]=="short":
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
    return result
def create_offline(c,p):
    course,chapter,n,qs=select_questions(c,p)
    need(bool(qs),"当前课程/章节没有题目，请先导入题库")
    return offline.create(c,course,chapter,qs[:n],public_question)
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
    for q in qs:
        newest=c.execute("SELECT max(version) FROM question WHERE id=?",(q["id"],)).fetchone()[0]
        need(newest==q["version"],"题库版本已有更新；本离线包暂不计分，请下载新版，原答题文件可保留")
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
            elif x["score"]<x["points"]:wrong.append(record)
    ratings=[dict(x) for x in c.execute("SELECT attempt_id,question_id,version,rating,rated_at,due_at FROM review_event ORDER BY rated_at")]
    return {"schema_version":1,"type":"learning_records","generated":now(),"results":results,"pending":pending,"wrong":wrong,"review_ratings":ratings}
def dashboard(c):
    qs=latest(c); courses={}
    for q in qs:
        x=courses.setdefault(q["course"],{"name":q["course"],"count":0,"chapters":[]})
        x["count"]+=1
        if q["chapter"] not in x["chapters"]:x["chapters"].append(q["chapter"])
    results=learning.all_results(c)
    progress=learning.learning_progress(c,qs,results)
    history=sorted(results,key=learning.stamp,reverse=True)[:50]
    pending=sum(a["pending"] for a in results)
    return {"courses":list(courses.values()),"questions":len(qs),"pending":pending,"wrong":progress["current_wrong"],"attempt_count":len(results),"learning":progress,"history":[{k:a[k] for k in ("attempt_id","mode","course","submitted","score","graded_points","max_points","pending")} for a in history]}
def teaching(master,c,me,action,p):
    # The master transaction holds the authorization until the private commit.
    aid=auth.assigned(c,me,p.get("id"))
    path=private_path(master,aid)
    if action=="pending":
        if not path.is_file():return []
        pending=[]
        with db_open(path.resolve().as_uri()+"?mode=ro") as private:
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
        receipt=import_batch(private,b|{"batch_id":scoped})
    return receipt|{"batch_id":b["batch_id"]}

def operation(master,c,me,path,p):
    role=me["role"]
    if path in ("/api/account/list","/api/account/invite","/api/account/revoke","/api/account/change",
                "/api/account/assign","/api/account/unassign"):
        return auth.manage(c,me,path.rsplit("/",1)[1],p)
    if path=="/api/teaching/links":return auth.links(c,me)
    if path=="/api/teaching/consent":return auth.consent(c,me,p)
    if path in ("/api/teaching/pending","/api/teaching/grade"):
        return teaching(master,c,me,path.rsplit("/",1)[1],p)
    if path=="/api/courses":
        auth.guard(role in ("content","learner"))
        return offline.course_listing(latest(c))
    if path=="/api/course/import":
        auth.guard(role=="content")
        need(ident(p.get("course_id")),"课程 ID 无效")
        batch=offline.import_course(p["course_id"])
        auth.guard(batch.get("type")=="questions")
        return import_batch(c,batch)
    if path=="/api/import" and p.get("type")=="questions":
        auth.guard(role=="content")
        return import_batch(c,p)
    auth.guard(role=="learner")
    if path=="/api/import":auth.guard(p.get("type")=="offline_answers")
    with account_db(master,me) as private:
        if path=="/api/dashboard":return dashboard(private)
        if path=="/api/export":return export(private)|{"account_id":me["id"],"username":me["username"]}
        if path.startswith("/api/results/"):
            aid=path.removeprefix("/api/results/")
            need(ident(aid),"作答标识无效")
            row=private.execute("SELECT result FROM attempt WHERE id=?",(aid,)).fetchone()
            need(row and row[0],"找不到已交卷记录")
            return learning.decorate(private,json.loads(row[0]))
        if path=="/api/start":return start(private,p)
        if path=="/api/submit":return learning.decorate(private,submit(private,p))
        private.execute("BEGIN IMMEDIATE")
        if path=="/api/rate":
            need(type(p.get("version")) is int and 1<=p["version"]<=2**63-1,"题目版本无效")
            if ident(p.get("question_id")):
                private.execute("INSERT OR IGNORE INTO main.question SELECT id,version,data FROM question WHERE id=? AND version=?",(p["question_id"],p["version"]))
            return learning.rate(private,p)
        if path=="/api/offline/create":return create_offline(private,p)
        if path=="/api/import":return import_offline(private,p)
    auth.guard(False)

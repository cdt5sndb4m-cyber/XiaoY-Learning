"""学习助手学习系统 v0.5.0 — 多学科学习与便携离线练习。"""
import argparse, hashlib, json, sqlite3, time, uuid, re
from pathlib import Path
from contextlib import contextmanager
from 局域网 import verify_wifi, LanAccess
import 账号 as auth
import 学习反馈 as learning
import 课程离线 as offline
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parent
SCHEMA = """
CREATE TABLE IF NOT EXISTS question(id TEXT NOT NULL, version INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY(id,version));
CREATE TABLE IF NOT EXISTS attempt(id TEXT PRIMARY KEY, mode TEXT NOT NULL, course TEXT NOT NULL, started INTEGER NOT NULL, deadline INTEGER, snapshot TEXT NOT NULL, submission TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS batch(id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL);
"""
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
    with db_open(path) as c:
        c.executescript("BEGIN IMMEDIATE;\n"+SCHEMA+learning.SCHEMA+offline.SCHEMA+auth.SCHEMA)
        auth.migrate(c)
        seed=json.loads((ROOT/"内容"/"示例题库.json").read_text(encoding="utf-8-sig"))
        import_batch(c,seed)
@contextmanager
def account_db(master,profile):
    if profile["role"]=="admin":
        with db_open(master) as c:yield c
        return
    aid=profile["id"]
    need(bool(re.fullmatch("[0-9a-f]{32}",aid)),"账户标识无效")
    folder=master.parent/(master.stem+"-accounts")
    folder.mkdir(exist_ok=True)
    path=folder/(aid+".sqlite3")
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
    need(ident(q.get("id")) and type(q.get("version")) is int and q["version"]>=1,"题目 ID 或 version 无效")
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
            need(type(review.get("question_version")) is int,"question_version 无效")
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
            score=None; status="pending"; feedback="待学习助手按评分要点批改"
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
def make_server(dbpath,port=8765,lan=None):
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
            if host not in hosts or (lan and not lan.permits_peer(self.client_address[0])):return False
            if write:
                origin=self.headers.get("Origin")
                allowed=tuple("http://"+h for h in hosts)
                if origin not in allowed:return False
                if self.headers.get("X-Learning-Request")!="1" or self.headers.get("Content-Type","").split(";")[0]!="application/json":return False
            return True
        def require_session(self):
            aid=sessions.account_id(self.headers.get("Cookie",""))
            if aid:
                with db_open(dbpath) as c:self.profile=auth.profile(c,aid)
                if self.profile:return True
            self.reply(401,{"error":"请使用个人账号密码登录"});return False
        def do_GET(self):
            if not self.check():self.reply(403,{"error":"仅允许本机访问"});return
            path=urlsplit(self.path).path
            if path=="/api/health" and not lan:
                self.reply(200,{"app":"ylearn-local","version":"0.5.0","status":"ready"});return
            if path in ("/","/app.js","/style.css"):
                fn={"/":"index.html","/app.js":"app.js","/style.css":"style.css"}[path]
                ct={"/":"text/html","/app.js":"text/javascript","/style.css":"text/css"}[path]+"; charset=utf-8"
                self.reply(200,(ROOT/"界面"/fn).read_bytes(),ct);return
            if path=="/api/account/status":
                with db_open(dbpath) as c: self.reply(200,{"configured":auth.configured(c)})
                return
            if not self.require_session():return
            try:
                if path=="/api/account/me":self.reply(200,self.profile);return
                with account_db(dbpath,self.profile) as c:
                    if path=="/api/dashboard":out=dashboard(c)
                    elif path=="/api/export":out=export(c)|{"account_id":self.profile["id"],"username":self.profile["username"]}
                    elif path=="/api/courses":out=offline.course_listing(latest(c))
                    elif path.startswith("/api/results/"):
                        aid=path.rsplit("/",1)[1]
                        row=c.execute("SELECT result FROM attempt WHERE id=?",(aid,)).fetchone()
                        need(row and row[0],"找不到已交卷记录")
                        out=learning.decorate(c,json.loads(row[0]))
                    else:self.reply(404,{"error":"不存在"});return
                self.reply(200,out)
            except ValueError as e:self.reply(400,{"error":str(e)})
            except sqlite3.Error:self.reply(500,{"error":"数据库错误"})
        def do_POST(self):
            if not self.check(True):self.reply(403,{"error":"不允许非本机/非同源请求"});return
            path=urlsplit(self.path).path
            if path=="/api/account/setup":
                if self.headers.get("Origin")!="http://"+self.headers.get("Host",""):
                    self.reply(403,{"error":"仅允许同源界面首次注册"});return
            if path not in ("/api/login","/api/account/setup") and not self.require_session():return
            try:
                length=int(self.headers.get("Content-Length",0))
                need(0<length<=(4096 if path in ("/api/login","/api/account/setup") else 2_000_000),"文件大小无效")
                p=json.loads(self.rfile.read(length).decode("utf-8-sig"))
                if path=="/api/login":
                    with db_open(dbpath) as c:token,status=sessions.login(c,p)
                    if not token:
                        errors={401:"账号或密码错误",409:"尚未设置账号，请先用电脑本机模式设置",429:"尝试次数过多，请一分钟后再试"}
                        self.reply(status,{"error":errors[status]});return
                    self.reply(200,{"status":"ok"},cookie=sessions.make_cookie(token));return
                if path=="/api/logout":
                    sessions.logout(self.headers.get("Cookie",""));self.reply(200,{"status":"ok"},cookie=sessions.clear_cookie());return
                if path=="/api/account/setup":
                    with db_open(dbpath) as c:status,out=self.server.activation.register(c,p)
                    self.reply(status,out);return
                if path=="/api/account/invite":
                    if self.profile["role"]!="admin":self.reply(403,{"error":"仅管理员可创建邀请码"});return
                    with db_open(dbpath) as c:out=auth.invite(c,self.profile["id"])
                    self.reply(200,out);return
                if self.profile["role"]!="admin" and (path=="/api/course/import" or (path=="/api/import" and isinstance(p,dict) and p.get("type")=="questions")):
                    self.reply(403,{"error":"仅管理员可维护公共题库"});return
                with account_db(dbpath,self.profile) as c:
                    if path=="/api/start":out=start(c,p)
                    elif path=="/api/submit":out=learning.decorate(c,submit(c,p))
                    elif path=="/api/rate":
                        c.execute("BEGIN IMMEDIATE")
                        # The existing FSRS foreign keys reference the local question table.
                        # Cache only that immutable version, not another account's state.
                        if self.profile["role"]!="admin" and isinstance(p,dict) and ident(p.get("question_id")) and type(p.get("version")) is int:
                            c.execute("INSERT OR IGNORE INTO main.question SELECT id,version,data FROM question WHERE id=? AND version=?",(p["question_id"],p["version"]))
                        out=learning.rate(c,p)
                    elif path=="/api/course/import":
                        c.execute("BEGIN IMMEDIATE")
                        need(isinstance(p,dict) and ident(p.get("course_id")),"课程 ID 无效")
                        out=import_batch(c,offline.import_course(p["course_id"]))
                    elif path=="/api/offline/create":
                        c.execute("BEGIN IMMEDIATE")
                        out=create_offline(c,p)
                    elif path=="/api/import":
                        c.execute("BEGIN IMMEDIATE")
                        out=import_offline(c,p) if isinstance(p,dict) and p.get("type")=="offline_answers" else import_batch(c,p)
                    else:self.reply(404,{"error":"不存在"});return
                self.reply(200,out)
            except (ValueError, UnicodeError) as e:
                receipt={"error":str(e)}
                if urlsplit(self.path).path=="/api/import":
                    receipt.update(schema_version=1,batch_id=p.get("batch_id") if isinstance(locals().get("p"),dict) else None,status="error",count=0,errors=[str(e)])
                self.reply(400,receipt)
            except sqlite3.Error:self.reply(500,{"error":"数据库错误"})
        def log_message(self,format,*args):pass
    server=ThreadingHTTPServer((bind,port),Handler)
    server.sessions=sessions
    try:
        init_db(dbpath)
        with db_open(dbpath) as c:server.activation=auth.Activation(not auth.configured(c))
    except BaseException:
        server.server_close()
        raise
    return server
if __name__=="__main__":
    parser=argparse.ArgumentParser(description="学习助手学习系统")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--db",type=Path,default=ROOT/"数据"/"learning.sqlite3")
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

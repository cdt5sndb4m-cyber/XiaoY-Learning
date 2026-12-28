"""Dedicated roles, single-use scoped invitations and per-session account epochs."""
import hashlib,hmac,secrets,time,threading,re
from http.cookies import SimpleCookie,CookieError

STAFF=("content","teacher")
INVITABLE=(*STAFF,"learner")
SCHEMA="""
CREATE TABLE IF NOT EXISTS isolation_v1(singleton INTEGER PRIMARY KEY CHECK(singleton=1));
INSERT OR IGNORE INTO isolation_v1 VALUES(1);
CREATE TABLE IF NOT EXISTS account(
 id TEXT PRIMARY KEY,username TEXT COLLATE NOCASE UNIQUE NOT NULL,
 salt BLOB NOT NULL,verifier BLOB NOT NULL,iterations INTEGER NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('super','content','teacher','learner')),created INTEGER NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),epoch INTEGER NOT NULL DEFAULT 1,
 CHECK(role!='super' OR enabled=1));
CREATE UNIQUE INDEX IF NOT EXISTS one_super ON account(role) WHERE role='super';
CREATE TABLE IF NOT EXISTS invitation(
 id TEXT UNIQUE NOT NULL,digest BLOB PRIMARY KEY,expires INTEGER NOT NULL,
 created_by TEXT NOT NULL REFERENCES account(id),used_by TEXT REFERENCES account(id),
 role TEXT NOT NULL CHECK(role IN ('content','teacher','learner')),revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS teaching(
 id TEXT PRIMARY KEY, teacher TEXT NOT NULL REFERENCES account(id),
 learner TEXT NOT NULL REFERENCES account(id), accepted INTEGER NOT NULL DEFAULT 0,
 UNIQUE(teacher,learner),CHECK(teacher!=learner));
"""
ITERATIONS=600000
SESSION_SECONDS=28800
def derive(p,s,i=ITERATIONS):return hashlib.pbkdf2_hmac("sha256",p.encode("utf-8"),s,i)
def configured(c):
    return c.execute("SELECT 1 FROM account WHERE role='super'").fetchone() is not None

def profile(c,aid,epoch):
    row=c.execute("SELECT id,username,role,created FROM account WHERE id=? AND enabled=1 AND epoch=?",(aid,epoch)).fetchone()
    return dict(row) if row else None

def guard(ok):
    if not ok: raise PermissionError("无此权限或授权已失效")

def check_id(value):
    if not isinstance(value,str) or not re.fullmatch("[0-9a-f]{32}",value):
        raise ValueError("标识无效")
    return value

def fields(p):
    u,w=(p.get("username"),p.get("password")) if isinstance(p,dict) else (None,None)
    if not isinstance(u,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}",u):raise ValueError("账号须为3–32位英文字母、数字、下划线、点或短横线")
    if not isinstance(w,str) or not 12<=len(w)<=128:raise ValueError("密码须为12–128个字符")
    try:w.encode("utf-8")
    except UnicodeError:raise ValueError("密码编码无效") from None
    return u,w
def new_code():
    raw=secrets.token_hex(16).upper()
    return "-".join(raw[i:i+4] for i in range(0,32,4)),hashlib.sha256(raw.encode("ascii")).digest()
def code_digest(code):
    norm=code.replace("-","").upper() if isinstance(code,str) and len(code)<=40 else ""
    return hashlib.sha256(norm.encode("ascii")).digest() if re.fullmatch("[0-9A-F]{32}",norm) else None
def manage(c,me,action,p):
    guard(me["role"]=="super")
    if action=="list":
        accounts=c.execute("SELECT id,username,role,enabled FROM account ORDER BY username")
        invites=c.execute("SELECT id,role,expires FROM invitation WHERE used_by IS NULL AND revoked=0 AND expires>?",(int(time.time()),))
        return {"accounts":list(map(dict,accounts)),"invites":list(map(dict,invites)),
                "links":list(map(dict,c.execute("SELECT * FROM teaching")))}
    if action=="invite":
        role=p.get("role")
        guard(role in INVITABLE and set(p)=={"role"})
        now=int(time.time())
        if c.execute("SELECT count(*) FROM invitation WHERE used_by IS NULL AND revoked=0 AND expires>?",(now,)).fetchone()[0]>=10:
            raise ValueError("有效邀请码已达10个，请先撤销或等待过期")
        display,digest=new_code()
        iid=secrets.token_hex(16)
        c.execute("INSERT INTO invitation(id,digest,expires,created_by,role) VALUES(?,?,?,?,?)",
                  (iid,digest,now+600,me["id"],role))
        return {"id":iid,"activation":display,"expires":now+600,"role":role}
    if action=="revoke":
        guard(c.execute("UPDATE invitation SET revoked=1 WHERE id=? AND used_by IS NULL AND revoked=0",
                        (check_id(p.get("id")),)).rowcount==1)
    elif action=="change":
        aid=check_id(p.get("id"))
        guard(aid!=me["id"])
        if set(p)=={"id","enabled"} and type(p["enabled"]) is bool:
            guard(c.execute("UPDATE account SET enabled=?,epoch=epoch+1 WHERE id=? AND role!='super' AND enabled!=?",
                            (p["enabled"],aid,p["enabled"])).rowcount==1)
        elif set(p)=={"id","role"} and p["role"] in STAFF:
            guard(c.execute("UPDATE account SET role=?,epoch=epoch+1 WHERE id=? AND role IN ('teacher','content') AND role!=?",
                            (p["role"],aid,p["role"])).rowcount==1)
        else:guard(False)
        c.execute("DELETE FROM teaching WHERE teacher=? OR learner=?",(aid,aid))
    elif action=="assign":
        teacher,learner=check_id(p.get("teacher")),check_id(p.get("learner"))
        for aid,role in ((teacher,"teacher"),(learner,"learner")):
            guard(c.execute("SELECT 1 FROM account WHERE id=? AND role=? AND enabled=1",(aid,role)).fetchone())
        gid=secrets.token_hex(16)
        if not c.execute("INSERT OR IGNORE INTO teaching(id,teacher,learner) VALUES(?,?,?)",(gid,teacher,learner)).rowcount:
            raise ValueError("已有该师生关系")
        return {"id":gid}
    elif action=="unassign":
        guard(c.execute("DELETE FROM teaching WHERE id=?",(check_id(p.get("id")),)).rowcount==1)
    else:guard(False)
    return {"status":"ok"}

def links(c,me):
    if me["role"]=="learner":
        rows=c.execute("""SELECT t.id,a.username,t.accepted FROM teaching t JOIN account a ON t.teacher=a.id
                          WHERE t.learner=? AND a.role='teacher' AND a.enabled=1""",(me["id"],))
    else:
        guard(me["role"]=="teacher")
        rows=c.execute("""SELECT t.id,a.username FROM teaching t JOIN account a ON t.learner=a.id
                          WHERE t.teacher=? AND t.accepted=1 AND a.role='learner' AND a.enabled=1""",(me["id"],))
    return list(map(dict,rows))

def consent(c,me,p):
    guard(me["role"]=="learner" and type(p.get("accept")) is bool)
    sql=("UPDATE teaching SET accepted=1 WHERE id=? AND learner=? AND accepted=0"
         if p["accept"] else "DELETE FROM teaching WHERE id=? AND learner=?")
    guard(c.execute(sql,(check_id(p.get("id")),me["id"])).rowcount==1)
    return {"status":"ok"}

def assigned(c,me,gid):
    guard(me["role"]=="teacher")
    row=c.execute("""SELECT a.id FROM teaching t JOIN account a ON a.id=t.learner
                     WHERE t.id=? AND t.teacher=? AND t.accepted=1 AND a.role='learner' AND a.enabled=1""",
                  (check_id(gid),me["id"])).fetchone()
    guard(row)
    return row[0]

class Sessions:
    def __init__(self):self.lock=threading.Lock();self.tokens={};self.failures=[];self.dummy=secrets.token_bytes(32)
    def login(self,c,p,lan=False):
        with self.lock:
            t=time.monotonic();self.failures=[x for x in self.failures if t-x<60]
            if len(self.failures)>=5:return None,429
            u,w=(p.get("username"),p.get("password")) if isinstance(p,dict) else (None,None)
            if not isinstance(u,str) or len(u)>32 or not isinstance(w,str) or not 12<=len(w)<=128:
                self.failures.append(t);return None,401
            row=c.execute("SELECT id,salt,verifier,iterations,role,enabled,epoch FROM account WHERE username=?",(u,)).fetchone()
            try:computed=derive(w,row[1] if row else self.dummy,row[3] if row else ITERATIONS)
            except UnicodeError:self.failures.append(t);return None,401
            ok=hmac.compare_digest(computed,row[2] if row else self.dummy)
            if not row or not ok or not row[5] or (lan and row[4]!="learner"):self.failures.append(t);return None,401
            self.tokens={k:v for k,v in self.tokens.items() if v[1]>t}
            if len(self.tokens)>=128:self.tokens.pop(min(self.tokens,key=lambda k:self.tokens[k][1]))
            token=secrets.token_urlsafe(32);self.tokens[self.key(token)]=(row[0],t+SESSION_SECONDS,row[6])
            return token,200
    @staticmethod
    def key(t):return hashlib.sha256(t.encode("ascii")).digest()
    def cookie_key(self,h):
        try:
            c=SimpleCookie();c.load(h);t=c["xiaoy_development"].value
            return self.key(t) if 40<=len(t)<=50 else None
        except (CookieError,KeyError,UnicodeError):return None
    def identity(self,h):
        k=self.cookie_key(h)
        with self.lock:
            pair=self.tokens.get(k)
            return (pair[0],pair[2]) if pair and pair[1]>time.monotonic() else None
    def logout(self,h):
        k=self.cookie_key(h)
        with self.lock:self.tokens.pop(k,None)
    @staticmethod
    def make_cookie(t):return f"xiaoy_development={t}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_SECONDS}"
    @staticmethod
    def clear_cookie():return "xiaoy_development=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
class Activation:
    def __init__(self,enabled):
        self.lock=threading.Lock();self.failures=[]
        self.display,self.verifier=new_code() if enabled else (None,None)
        self.until=time.monotonic()+600
    def take_display_code(self):
        with self.lock:
            code=self.display;self.display=None;return code
    def register(self,c,p,lan=False):
        with self.lock:
            t=time.monotonic()
            self.failures=[x for x in self.failures if t-x<60]
            if len(self.failures)>=5:return 429,{"error":"尝试次数过多，请一分钟后再试"}
            digest=code_digest(p.get("activation") if isinstance(p,dict) else None)
            c.execute("BEGIN IMMEDIATE")
            admin_exists=configured(c)
            invitation=None
            if admin_exists and digest:
                invitation=c.execute("SELECT role FROM invitation WHERE digest=? AND expires>? AND used_by IS NULL AND revoked=0",(digest,int(time.time()))).fetchone()
            if not admin_exists:
                allowed=bool(not lan and digest and self.verifier and t<self.until and hmac.compare_digest(digest,self.verifier))
                role="super"
            else:
                role=invitation[0] if invitation else None
                allowed=role in INVITABLE and (not lan or role=="learner")
            if not allowed:
                self.failures.append(t);return 401,{"error":"激活码无效、过期或已使用"}
            guard(set(p)=={"activation","username","password"})
            u,w=fields(p)
            if c.execute("SELECT 1 FROM account WHERE username=?",(u,)).fetchone():raise ValueError("账号已存在")
            aid=secrets.token_hex(16);salt=secrets.token_bytes(32)
            c.execute("INSERT INTO account(id,username,salt,verifier,iterations,role,created) VALUES(?,?,?,?,?,?,?)",(aid,u,salt,derive(w,salt),ITERATIONS,role,int(time.time())))
            if invitation:
                guard(c.execute("UPDATE invitation SET used_by=? WHERE digest=? AND used_by IS NULL AND revoked=0 AND expires>?",
                                (aid,digest,int(time.time()))).rowcount==1)
            c.commit()
            if role=="super":self.verifier=None;self.display=None
            return 200,{"configured":True,"role":role}

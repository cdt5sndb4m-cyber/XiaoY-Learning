"""Single-admin multi-account authentication; no plaintext credentials persisted."""
import hashlib,hmac,secrets,time,threading,re
from http.cookies import SimpleCookie,CookieError
SCHEMA="""CREATE TABLE IF NOT EXISTS local_account(singleton INTEGER PRIMARY KEY CHECK(singleton=1),username TEXT NOT NULL,salt BLOB NOT NULL,verifier BLOB NOT NULL,iterations INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS account(id TEXT PRIMARY KEY,username TEXT COLLATE NOCASE UNIQUE NOT NULL,salt BLOB NOT NULL,verifier BLOB NOT NULL,iterations INTEGER NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','learner')),created INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS one_admin ON account(role) WHERE role='admin';
CREATE TABLE IF NOT EXISTS invitation(digest BLOB PRIMARY KEY,expires INTEGER NOT NULL,created_by TEXT NOT NULL REFERENCES account(id),used_by TEXT REFERENCES account(id));"""
ITERATIONS=600000
SESSION_SECONDS=28800
def derive(p,s,i=ITERATIONS):return hashlib.pbkdf2_hmac("sha256",p.encode("utf-8"),s,i)
def configured(c):return c.execute("SELECT 1 FROM account WHERE role='admin'").fetchone() is not None
def migrate(c):
    if not configured(c):
        old=c.execute("SELECT username,salt,verifier,iterations FROM local_account WHERE singleton=1").fetchone()
        if old:c.execute("INSERT INTO account VALUES(?,?,?,?,?,'admin',?)",(secrets.token_hex(16),*old,int(time.time())))
def profile(c,aid):
    row=c.execute("SELECT id,username,role,created FROM account WHERE id=?",(aid,)).fetchone()
    return dict(row) if row else None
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
def invite(c,aid):
    c.execute("BEGIN IMMEDIATE")
    now=int(time.time())
    if c.execute("SELECT count(*) FROM invitation WHERE used_by IS NULL AND expires>?",(now,)).fetchone()[0]>=10:raise ValueError("有效邀请码已达10个，请等待过期")
    display,digest=new_code()
    c.execute("INSERT INTO invitation(digest,expires,created_by) VALUES(?,?,?)",(digest,now+600,aid))
    return {"activation":display,"expires":now+600}
class Sessions:
    def __init__(self):self.lock=threading.Lock();self.tokens={};self.failures=[];self.dummy=secrets.token_bytes(32)
    def login(self,c,p):
        with self.lock:
            t=time.monotonic();self.failures=[x for x in self.failures if t-x<60]
            if len(self.failures)>=5:return None,429
            u,w=(p.get("username"),p.get("password")) if isinstance(p,dict) else (None,None)
            if not isinstance(u,str) or len(u)>32 or not isinstance(w,str) or not 12<=len(w)<=128:
                self.failures.append(t);return None,401
            row=c.execute("SELECT id,salt,verifier,iterations FROM account WHERE username=?",(u,)).fetchone()
            try:computed=derive(w,row[1] if row else self.dummy,row[3] if row else ITERATIONS)
            except UnicodeError:self.failures.append(t);return None,401
            ok=hmac.compare_digest(computed,row[2] if row else self.dummy)
            if not row or not ok:self.failures.append(t);return None,401
            self.tokens={k:v for k,v in self.tokens.items() if v[1]>t}
            if len(self.tokens)>=128:self.tokens.pop(min(self.tokens,key=lambda k:self.tokens[k][1]))
            token=secrets.token_urlsafe(32);self.tokens[self.key(token)]=(row[0],t+SESSION_SECONDS)
            return token,200
    @staticmethod
    def key(t):return hashlib.sha256(t.encode("ascii")).digest()
    def cookie_key(self,h):
        try:
            c=SimpleCookie();c.load(h);t=c["ylearn_session"].value
            return self.key(t) if 40<=len(t)<=50 else None
        except (CookieError,KeyError,UnicodeError):return None
    def account_id(self,h):
        k=self.cookie_key(h)
        with self.lock:
            pair=self.tokens.get(k)
            return pair[0] if pair and pair[1]>time.monotonic() else None
    def logout(self,h):
        k=self.cookie_key(h)
        with self.lock:self.tokens.pop(k,None)
    @staticmethod
    def make_cookie(t):return f"ylearn_session={t}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_SECONDS}"
    @staticmethod
    def clear_cookie():return "ylearn_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"
class Activation:
    def __init__(self,enabled):
        self.lock=threading.Lock();self.failures=[]
        self.display,self.verifier=new_code() if enabled else (None,None)
        self.until=time.monotonic()+600
    def take_display_code(self):
        with self.lock:
            code=self.display;self.display=None;return code
    def register(self,c,p):
        with self.lock:
            t=time.monotonic()
            self.failures=[x for x in self.failures if t-x<60]
            if len(self.failures)>=5:return 429,{"error":"尝试次数过多，请一分钟后再试"}
            digest=code_digest(p.get("activation") if isinstance(p,dict) else None)
            c.execute("BEGIN IMMEDIATE")
            admin_exists=configured(c)
            invitation=None
            if admin_exists and digest:
                invitation=c.execute("SELECT digest FROM invitation WHERE digest=? AND expires>? AND used_by IS NULL",(digest,int(time.time()))).fetchone()
            if not admin_exists:
                allowed=bool(digest and self.verifier and t<self.until and hmac.compare_digest(digest,self.verifier))
                role="admin"
            else:
                allowed=bool(invitation);role="learner"
            if not allowed:
                self.failures.append(t);return 401,{"error":"激活码无效、过期或已使用"}
            u,w=fields(p)
            if c.execute("SELECT 1 FROM account WHERE username=?",(u,)).fetchone():raise ValueError("账号已存在")
            aid=secrets.token_hex(16);salt=secrets.token_bytes(32)
            c.execute("INSERT INTO account VALUES(?,?,?,?,?,?,?)",(aid,u,salt,derive(w,salt),ITERATIONS,role,int(time.time())))
            if invitation:c.execute("UPDATE invitation SET used_by=? WHERE digest=?",(aid,digest))
            c.commit()
            if role=="admin":self.verifier=None;self.display=None
            return 200,{"configured":True,"role":role}

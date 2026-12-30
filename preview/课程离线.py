"""Course catalogue and portable, non-PWA offline practice. No network runtime."""
import hashlib, html, json, re, uuid, time
from pathlib import Path

SCHEMA="""
CREATE TABLE IF NOT EXISTS offline_pack(id TEXT PRIMARY KEY, created INTEGER NOT NULL, course TEXT NOT NULL, chapter TEXT NOT NULL, snapshot TEXT NOT NULL, answer_digest TEXT, receipt TEXT);
CREATE TABLE IF NOT EXISTS offline_lecture(digest TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS offline_source(pack_id TEXT PRIMARY KEY REFERENCES offline_pack(id), digest TEXT NOT NULL REFERENCES offline_lecture(digest));
"""
ROOT=Path(__file__).resolve().parent/"内容"
def read_local(name,ext,max_bytes=1_000_000):
    if not isinstance(name,str) or not name.endswith(ext) or any(x in name for x in ("/","\\",":")) or Path(name).name!=name:
        raise ValueError("课程资料路径无效")
    p=(ROOT/name).resolve()
    if p.parent!=ROOT.resolve() or not p.is_file() or p.stat().st_size>max_bytes:raise ValueError("课程资料不存在或过大")
    try:return p.read_text(encoding="utf-8-sig")
    except (UnicodeError,OSError):raise ValueError("课程资料须为 UTF-8") from None
def catalogue():
    try:d=json.loads(read_local("课程目录.json",".json",100_000))
    except (OSError,ValueError):raise ValueError("课程目录无效") from None
    if not isinstance(d,dict) or d.get("schema_version")!=1 or not isinstance(d.get("courses"),list) or len(d["courses"])>50:raise ValueError("课程目录格式错误")
    ids=set();titles=set();out=[]
    for c in d["courses"]:
        if not isinstance(c,dict):raise ValueError("课程目录条目格式错误")
        ident=c.get("id");title=c.get("title")
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,80}",ident) or ident in ids or not isinstance(title,str) or not 0<len(title)<=200 or title in titles:raise ValueError("课程 ID 或名称无效/重复")
        ids.add(ident);titles.add(title)
        file=c.get("lecture")
        lecture=read_local(file,".txt" if isinstance(file,str) and file.endswith(".txt") else ".md",100_000)
        bank=json.loads(read_local(c.get("question_bank"),".json"))
        if not isinstance(bank,dict) or bank.get("schema_version")!=1 or bank.get("type")!="questions" or not isinstance(bank.get("records"),list) or not bank["records"] or len(bank["records"])>1000:raise ValueError("配套题库格式错误")
        if not all(isinstance(q,dict) and q.get("course")==title and isinstance(q.get("chapter"),str) and isinstance(q.get("id"),str) and type(q.get("version")) is int and q["version"]>=1 for q in bank["records"]):raise ValueError("配套题库课程不匹配")
        chapters=list(dict.fromkeys(q["chapter"] for q in bank["records"]))
        out.append(dict(id=ident,title=title,lecture=lecture,bank=bank,chapters=chapters))
    return out
def course_listing(questions):
    out=[]
    for c in catalogue():
        # Ready means the actual current bank has the intended version, or a later version.
        actual={q["id"]:q["version"] for q in questions if q["course"]==c["title"]}
        prepared=c["bank"]["records"]
        ready=sum(1 for q in prepared if actual.get(q.get("id"),0)>=q.get("version",1))
        out.append({k:c[k] for k in ("id","title","lecture","chapters")}|{"prepared":len(prepared),"ready":ready})
    return out
def import_course(ident):
    if ident=="delayed_transfer":
        batch=json.loads(read_local("隔天换题补充题.json",".json",100_000))
        if (not isinstance(batch,dict) or batch.get("batch_id")!="xiaoy-delayed-transfer-v1"
            or not isinstance(batch.get("records"),list) or len(batch["records"])!=21
            or not all(isinstance(q,dict) and isinstance(q.get("id"),str) and q["id"].startswith("yxwide.")
                       for q in batch["records"])):
            raise ValueError("请核对隔天换题补充题文件。")
        return batch
    if ident=="retell_trials":
        batch=json.loads(read_local("再讲验证补充题.json",".json",100_000))
        if (not isinstance(batch,dict) or batch.get("batch_id")!="xiaoy-retell-transfer-v1"
            or not isinstance(batch.get("records"),list) or len(batch["records"])!=21
            or not all(isinstance(q,dict) and isinstance(q.get("id"),str) and q["id"].startswith("yxverify.")
                       for q in batch["records"])):
            raise ValueError("请核对再讲验证补充题文件。")
        return batch
    if ident=="apply_basics":
        batch=json.loads(read_local("举一反三补充题.json",".json",100_000))
        if not isinstance(batch,dict) or batch.get("batch_id")!="xiaoy-application-basic-v1":
            raise ValueError("请核对举一反三补充题文件。")
        return batch
    c=next((x for x in catalogue() if x["id"]==ident),None)
    if not c:raise ValueError("找不到课程")
    return c["bank"]
def course_lecture(title):
    # Free-form user-created question-bank courses may not have a curated lecture.
    c=next((x for x in catalogue() if x["title"]==title),None)
    return c["lecture"] if c else ""
def template(pack_id,qs):
    return {"schema_version":1,"type":"offline_answers","batch_id":pack_id,"pack_id":pack_id,
            "versions":{q["id"]:q["version"] for q in qs},"answers":{q["id"]:None for q in qs}}
def worksheet(pack_id,course,chapter,lecture,qs,archive=False):
    parts=["学习助手离线学习包（练习，不是监考考试）",f"包号：{pack_id}",course+(" / "+chapter if chapter else ""),
           "离线期间可看讲义、纸笔或备忘录作答；回到网站后填写配套 JSON 回传模板中的 answers，再导入。",
           "题目 ID 和版本不得修改。单选从 0 开始填选项序号；多选填数组，例如 [0,2]；判断填 true/false；简答填带引号的文本；未答保留 null。至少答一题才可计分。",
           "",lecture or "暂无配套讲义。","", "=== 练习题 ==="]
    if archive:
        parts=["小小Y · 历史题面（只供回看，题目已更新，不能回传计分）",*parts[1:3],*parts[5:]]
    for i,q in enumerate(qs,1):
        parts.append(f"{i}. [{q['id']} v{q['version']}] {q['prompt']}")
        if q["type"] in ("single","multiple"):
            parts.extend(f"  {j}: {v}" for j,v in enumerate(q["options"]))
        elif q["type"]=="boolean":parts.append("  true：正确；false：错误")
        parts.append("  答案：")
    if not archive:
        parts.extend(["","=== 回传 JSON 模板：复制下方完整内容到备忘录，填写 answers ===",json.dumps(template(pack_id,qs),ensure_ascii=False,indent=2)])
    return "\n".join(parts)
def safe_script_json(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026").replace("\u2028","\\u2028").replace("\u2029","\\u2029")
ESC=html.escape
def render(pack_id,course,chapter,lecture,qs):
    payload=template(pack_id,qs)
    # Static text and controls survive preview without script. No answer keys/source/rubrics exported.
    blocks=[]
    for i,q in enumerate(qs):
        head=f'<fieldset><legend>{i+1}. {ESC(q["prompt"])}</legend><p class="muted">{ESC(q["id"])} · v{q["version"]}</p>'
        if q["type"]=="short":
            head+=f'<label>你的答案<textarea name="q{i}" rows="4" maxlength="10000"></textarea></label>'
        else:
            opts=q["options"] if q["type"]!="boolean" else ["正确","错误"]
            kind="checkbox" if q["type"]=="multiple" else "radio"
            for k,o in enumerate(opts):
                value=("true" if k==0 else "false") if q["type"]=="boolean" else str(k)
                head+=f'<label class="option"><input type="{kind}" name="q{i}" value="{value}"> {ESC(o)}</label>'
        blocks.append(head+"</fieldset>")
    data={"template":payload,"types":[q["type"] for q in qs],"ids":[q["id"] for q in qs]}
    script=r"""
"use strict";
const pack=JSON.parse(document.getElementById("pack").textContent),form=document.getElementById("answers"),key="ylearn-offline-"+pack.template.pack_id;
function collect(){const a=Object.create(null);pack.ids.forEach((id,i)=>{const t=pack.types[i],els=Array.from(form.querySelectorAll('[name="q'+i+'"]'));
if(t==="short"){a[id]=els[0].value.trim()?els[0].value:null;return}
const checked=els.filter(x=>x.checked);
a[id]=t==="multiple"?checked.map(x=>Number(x.value)):!checked.length?null:t==="boolean"?checked[0].value==="true":Number(checked[0].value);
});return {...pack.template,answers:a};}
const status=document.getElementById("status");
const summary=document.getElementById("restoreStatus"),resume=document.getElementById("resumeFile");
function answered(a){return Object.values(a).filter(v=>v!=null&&(!Array.isArray(v)||v.length>0)&&(typeof v!=="string"||v.trim())).length}
function counter(a){return "已答 "+answered(a)+" / "+pack.ids.length+" 题"}
function save(){
 const a=collect().answers;
 document.getElementById("payload").value="";
 summary.textContent=counter(a);
 let message;
 try{localStorage.setItem(key,JSON.stringify(a));message="已在此浏览器暂存。离开前请导出答案 JSON。"}
 catch(e){message="当前预览不支持暂存。请及时导出或复制答案。"}
 status.textContent="本页未回传。"+message+"改答后请重新导出，旧文件不会更新。";
}
function restore(a,ask){
 if(!a||typeof a!=="object"||Array.isArray(a)||Object.keys(a).some(k=>!pack.ids.includes(k)))throw Error("答案题号不匹配。");
 const fields=pack.ids.map((id,i)=>{
  const v=Object.hasOwn(a,id)?a[id]:null,t=pack.types[i],els=Array.from(form.querySelectorAll('[name="q'+i+'"]'));
  const option=x=>Number.isInteger(x)&&x>=0&&x<els.length;
  if(v!==null&&!(t==="boolean"?typeof v==="boolean":t==="short"?typeof v==="string"&&v.length<=10000:
      t==="single"?option(v):Array.isArray(v)&&v.every(option)&&new Set(v).size===v.length))throw Error("第 "+(i+1)+" 题的答案格式不正确。");
  return {v,t,els};
 });
 if(ask&&!answered(a))throw Error("文件里还没有答案，请选择已导出的答案 JSON。");
 if(ask&&answered(collect().answers)&&!confirm("用所选文件替换当前页的答案？如需保留，请先取消并导出。"))return false;
 for(const {v,t,els} of fields){
  if(t==="short")els[0].value=v??"";
  else els.forEach(e=>{e.checked=t==="multiple"?!!v&&v.includes(Number(e.value)):v!==null&&String(v)===e.value});
 }
 return true;
}
try{const old=JSON.parse(localStorage.getItem(key)||"null");if(old)restore(old,false)}catch(e){}
summary.textContent=counter(collect().answers);
resume.addEventListener("change",async()=>{
 const file=resume.files[0];if(!file)return;
 resume.disabled=true;
 try{
  if(file.size>2000000)throw Error("请选择小于 2 MB 的答案 JSON。");
  const d=JSON.parse((await file.text()).replace(/^\uFEFF/,"")),t=pack.template;
  if(d?.type!==t.type||d.schema_version!==1||d.pack_id!==t.pack_id||d.batch_id!==t.batch_id)
   throw Error("离线包编号不匹配，请打开对应的练习。");
  if(!d.versions||Object.keys(d.versions).length!==pack.ids.length||pack.ids.some(id=>d.versions[id]!==t.versions[id]))
   throw Error("题目版本不匹配。");
  if(restore(d.answers,true)){save();summary.textContent="已载入 · "+counter(collect().answers)+"，尚未回传。"}
  else summary.textContent="已取消，当前答案保留。";
 }catch(e){summary.textContent=(e instanceof SyntaxError?"无法读取 JSON。":e.message)+" 当前答案保留。"}
 finally{resume.value="";resume.disabled=false}
});
form.addEventListener("input",save);
function show(){const payload=JSON.stringify(collect(),null,2);document.getElementById("payload").value=payload;return payload}
document.getElementById("make").addEventListener("click",()=>{const p=show();const url=URL.createObjectURL(new Blob([p],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="答案-"+pack.template.pack_id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);status.textContent="已尝试下载答案 JSON，本页未回传。请到「我的离线包」回传最新文件。若未下载，请复制下方完整文本。"});
document.getElementById("text").addEventListener("click",()=>{show();const p=document.getElementById("payload");p.focus();p.select();status.textContent="本页未回传。请手动复制完整 JSON，联网后到学习系统「数据与备份」粘贴回传。"});
"""
    css="""
*{box-sizing:border-box}body{font:16px/1.65 system-ui,sans-serif;background:#f2f6f9;color:#173049;margin:0;padding:16px;overflow-wrap:anywhere}
main{max-width:850px;margin:auto}section,fieldset,details{background:white;border:1px solid #d6e2e9;border-radius:16px;margin:0 0 18px;padding:22px;min-width:0}
summary{font-weight:bold;cursor:pointer;color:#115b56}legend{font-weight:650;max-width:100%;white-space:normal;padding:0 5px;font-size:18px}
.muted{color:#536b83;font-size:14px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}label{display:block;margin:8px 0}
.option{cursor:pointer;padding:11px;background:#f2f6fa;border-radius:8px;display:flex;align-items:center;gap:8px;border:1px solid transparent}
.option:has(:checked){background:#e2f3ed;border-color:#77b7a8;color:#0a534d}
input{accent-color:#106a62;min-width:20px;min-height:20px}textarea{width:100%;font:inherit;padding:10px;border-radius:8px;border:1px solid #b6c4d0}
button,input::file-selector-button{font:inherit;min-height:44px;margin:4px 6px 4px 0;padding:8px 15px;border:0;border-radius:9px;color:white;background:#13675f;cursor:pointer}
h1,h2,p{margin:0 0 10px}h1{font-size:26px}h2{font-size:21px}#status{min-height:1em}
.cover{background:linear-gradient(125deg,#163754,#105d57);color:white;padding:24px;border-radius:17px 17px 0 0}
.cover p{font-size:14px;color:#d6efed}.cover small{font-size:13px;display:block;color:#bfdbdd}.strip{display:flex;flex-wrap:wrap;gap:8px 22px;align-items:center}
.strip a{color:#aaf0db;font-weight:600;text-underline-offset:4px}
#restoreStatus{color:#fff;font-weight:bold;margin:0;flex:1 1 155px}
.loadFile{border-radius:0 0 17px 17px;padding:14px 22px}.loadFile label{margin:0}
#resumeFile{display:block;width:100%;margin-top:4px;font-size:14px}
@media(max-width:540px){body{padding:10px}section,fieldset,details,.cover,.loadFile{padding:14px}button{font-size:15px}legend{font-size:16px}}
"""
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; connect-src \'none\'; base-uri \'none\'; form-action \'none\'">'
      '<title>小小Y · 离线练习</title><style>'+css+'</style></head><body><main><div class="cover"><p>小小Y · 离线练习 / '+ESC(chapter or "全部章节")+'</p><h1>'+ESC(course)+'</h1>'
      '<p>可断网答题，本页不会自动回传。请到学习系统「我的离线包」回传答案、查看交卷状态和评分。换设备前请导出答案 JSON，文件预览可能无法保留暂存。</p>'
      '<div class="strip"><span id="restoreStatus" role="status"></span><a href="#answers">去答题</a><a href="#finish">保存答案</a></div><small>包号 '+ESC(pack_id)+'</small></div>'
      '<section class="loadFile"><label>继续上次答题，选择同一包的答案 JSON<input type="file" id="resumeFile" accept=".json,application/json"></label></section>'
      +('<details><summary>查看讲义</summary><pre>'+ESC(lecture)+'</pre></details>' if lecture else '')+
      '<form id="answers">'+''.join(blocks)+'</form>'
      '<section id="finish"><h2>保存本次答案</h2><p>导出文件后，登录原账号，在「我的离线包」找到相同包号并回传。也可以在「资料与备份」中粘贴完整答案。</p><button id="make" type="button">导出答案 JSON</button><button id="text" type="button">显示并选中答案文本</button><p id="status" role="status"></p>'
      '<textarea id="payload" rows="10" readonly aria-label="回传答案 JSON"></textarea><noscript>当前文件预览不支持脚本。可直接阅读讲义和题目，请用备忘录记录答案，并在联网后手动填写配套 JSON 回传模板。</noscript></section>'
      '<script type="application/json" id="pack">'+safe_script_json(data)+'</script><script>'+script+'</script></main></body></html>')
def create(c,course,chapter,qs,public,lecture=None):
    pack_id=uuid.uuid4().hex
    c.execute("INSERT INTO offline_pack(id,created,course,chapter,snapshot) VALUES(?,?,?,?,?)",(pack_id,int(time.time()),course,chapter,json.dumps(qs,ensure_ascii=False,separators=(",",":"))))
    if lecture is None:lecture=course_lecture(course)
    key=hashlib.sha256(lecture.encode()).hexdigest()
    c.execute("INSERT OR IGNORE INTO offline_lecture VALUES(?,?)",(key,lecture))
    c.execute("INSERT INTO offline_source VALUES(?,?)",(pack_id,key))
    return documents(pack_id,course,chapter,lecture,[public(q) for q in qs])


def documents(pid,course,chapter,lecture,qs,archive=False):
    # Only public projections may enter a downloadable file.
    missing=lecture is None
    if missing:lecture="旧包未保存原讲义，以下仅保留发包时的题目。"
    data=dict(pack_id=pid,count=len(qs),archive=archive,missing_lecture=missing,
              worksheet=worksheet(pid,course,chapter,lecture,qs,archive))
    if not archive:
        data.update(html=render(pid,course,chapter,lecture,qs),template=template(pid,qs))
    return data


def current_versions(c):
    # Use the same view as grading, including retired questions from edited courses.
    return dict(c.execute("SELECT id,max(version) FROM question GROUP BY id"))


def changed(questions,current):
    return sum(current.get(q["id"])!=q["version"] for q in questions)


def history(c):
    current=current_versions(c)
    out=[]
    for pid,created,course,chapter,snapshot,returned in c.execute(
            """SELECT id,created,course,chapter,snapshot,receipt IS NOT NULL
               FROM offline_pack ORDER BY created DESC,rowid DESC"""):
        qs=json.loads(snapshot)
        count=changed(qs,current)
        out.append(dict(pack_id=pid,created=created,course=course,chapter=chapter,count=len(qs),
                        changed=count,state="returned" if returned else "outdated" if count else "ready"))
    return out


def reopen(c,pid,public):
    row=c.execute("""SELECT p.course,p.chapter,p.snapshot,p.receipt,s.digest,l.body
                     FROM offline_pack p LEFT JOIN offline_source s ON s.pack_id=p.id
                     LEFT JOIN offline_lecture l ON l.digest=s.digest WHERE p.id=?""",(pid,)).fetchone()
    if row is None:raise ValueError("当前账号中找不到这个离线包。")
    course,chapter,snapshot,receipt,key,lecture=row
    if receipt is not None:raise ValueError("该包已回传，请刷新后查看答卷。")
    if key is not None and (lecture is None or hashlib.sha256(lecture.encode()).hexdigest()!=key):
        raise ValueError("原讲义不完整，请核对备份。")
    qs=json.loads(snapshot)
    return documents(pid,course,chapter,lecture,[public(q) for q in qs],bool(changed(qs,current_versions(c))))

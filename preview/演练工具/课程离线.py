"""Course catalogue and portable, non-PWA offline practice. No network runtime."""
import html, json, re, uuid, time
from pathlib import Path

SCHEMA="""
CREATE TABLE IF NOT EXISTS offline_pack(id TEXT PRIMARY KEY, created INTEGER NOT NULL, course TEXT NOT NULL, chapter TEXT NOT NULL, snapshot TEXT NOT NULL, answer_digest TEXT, receipt TEXT);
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
        lecture=read_local(c.get("lecture"),".md",100_000)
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
def worksheet(pack_id,course,chapter,lecture,qs):
    parts=["学习助手离线学习包（练习，不是监考考试）",f"包号：{pack_id}",course+(" / "+chapter if chapter else ""),
           "离线期间可看讲义、纸笔或备忘录作答；回到网站后填写配套 JSON 回传模板中的 answers，再导入。",
           "题目 ID 和版本不得修改。单选从 0 开始填选项序号；多选填数组，例如 [0,2]；判断填 true/false；简答填带引号的文本；未答保留 null。至少答一题才可计分。",
           "",lecture or "暂无配套讲义。","", "=== 练习题 ==="]
    for i,q in enumerate(qs,1):
        parts.append(f"{i}. [{q['id']} v{q['version']}] {q['prompt']}")
        if q["type"] in ("single","multiple"):
            parts.extend(f"  {j}: {v}" for j,v in enumerate(q["options"]))
        elif q["type"]=="boolean":parts.append("  true：正确；false：错误")
        parts.append("  答案：")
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
function collect(){const a={};pack.ids.forEach((id,i)=>{const t=pack.types[i],els=Array.from(form.querySelectorAll('[name="q'+i+'"]'));
if(t==="short"){a[id]=els[0].value.trim()?els[0].value:null;return}
const checked=els.filter(x=>x.checked);
a[id]=t==="multiple"?checked.map(x=>Number(x.value)):!checked.length?null:t==="boolean"?checked[0].value==="true":Number(checked[0].value);
});return {...pack.template,answers:a};}
const status=document.getElementById("status");
function save(){try{localStorage.setItem(key,JSON.stringify(collect().answers));status.textContent="本浏览器暂存已保存（请仍导出 JSON，文件预览可能不支持持久化）。"}catch(e){status.textContent="当前预览不保证暂存；请及时导出或复制答案。"}}
try{const old=JSON.parse(localStorage.getItem(key)||"null");if(old&&typeof old==="object"){pack.ids.forEach((id,i)=>{const v=old[id],t=pack.types[i],els=Array.from(form.querySelectorAll('[name="q'+i+'"]'));if(t==="short"){els[0].value=typeof v==="string"?v:"";return}els.forEach(e=>{e.checked=t==="multiple"?Array.isArray(v)&&v.includes(Number(e.value)):v!==null&&v!==undefined&&String(v)===e.value})});}}catch(e){}
form.addEventListener("input",save);
function show(){const payload=JSON.stringify(collect(),null,2);document.getElementById("payload").value=payload;return payload}
document.getElementById("make").addEventListener("click",()=>{const p=show();const url=URL.createObjectURL(new Blob([p],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="答案-"+pack.template.pack_id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);status.textContent="已尝试保存答案 JSON。若设备未下载，请手动选中下方文本复制。"});
document.getElementById("text").addEventListener("click",()=>{show();const p=document.getElementById("payload");p.focus();p.select();status.textContent="请手动复制选中的完整 JSON，联网后回到学习系统导入。"});
"""
    css="""*{box-sizing:border-box}body{font:17px/1.7 system-ui,sans-serif;background:#edf3f7;color:#24364b;margin:0;padding:16px}main{max-width:850px;margin:auto}section,fieldset{background:white;border:1px solid #cbdbe8;border-radius:14px;margin:14px 0;padding:16px;min-width:0}legend{font-weight:bold;max-width:100%;white-space:normal}.muted{color:#51657a;font-size:14px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}label{display:block;margin:8px 0}.option{padding:10px;background:#f2f6fa;border-radius:8px}input{accent-color:#3c7195;min-width:20px;min-height:20px}textarea{width:100%;font:inherit;padding:10px;border-radius:8px;border:1px solid #b6c4d0}button{font:inherit;min-height:44px;margin:6px;padding:9px 15px;border:0;border-radius:9px;color:white;background:#365f87}h1{font-size:26px}#status{min-height:1em}"""
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; connect-src \'none\'; base-uri \'none\'; form-action \'none\'">'
      '<title>学习助手离线练习</title><style>'+css+'</style></head><body><main><section><h1>'+ESC(course)+'</h1><p>离线学习包 · '+ESC(chapter or "全部章节")+'</p>'
      '<p class="muted">无需联网；这不是 PWA。文件预览可能禁用脚本或下载，请使用配套 TXT 和手工 JSON 回传模板作为备用。答案在服务器回传后评分。</p><p>包号 '+ESC(pack_id)+'</p></section>'
      '<section><h2>讲义</h2><pre>'+ESC(lecture or "暂无单独讲义。")+'</pre></section><form id="answers">'+''.join(blocks)+'</form>'
      '<section><h2>保存本次答案</h2><p>在兼容浏览器中下载或复制 JSON。暂存与下载取决于设备，不保证跨文件预览保留。</p><button id="make" type="button">导出答案 JSON</button><button id="text" type="button">显示并选中答案文本</button><p id="status" role="status"></p>'
      '<textarea id="payload" rows="10" readonly aria-label="回传答案 JSON"></textarea><noscript>当前文件预览不支持脚本。可直接阅读讲义和题目，请用备忘录记录答案，并在联网后手动填写配套 JSON 回传模板。</noscript></section>'
      '<script type="application/json" id="pack">'+safe_script_json(data)+'</script><script>'+script+'</script></main></body></html>')
def create(c,course,chapter,qs,public):
    pack_id=uuid.uuid4().hex
    c.execute("INSERT INTO offline_pack(id,created,course,chapter,snapshot) VALUES(?,?,?,?,?)",(pack_id,int(time.time()),course,chapter,json.dumps(qs,ensure_ascii=False,separators=(",",":"))))
    public_qs=[public(q) for q in qs];lecture=course_lecture(course)
    return {"pack_id":pack_id,"html":render(pack_id,course,chapter,lecture,public_qs),"worksheet":worksheet(pack_id,course,chapter,lecture,public_qs),"template":template(pack_id,public_qs),"count":len(qs)}

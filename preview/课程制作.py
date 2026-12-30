"""Content-only review drafts and atomic, immutable editions in the shared store."""
import base64
import hashlib
import json
import re
import secrets
import time
from 课程工具 import formats
from 课程工具.import_text import convert
import 课程离线 as offline

SCHEMA="""
CREATE TABLE IF NOT EXISTS studio_draft(
    owner TEXT PRIMARY KEY, ref TEXT NOT NULL, draft TEXT NOT NULL, ticket TEXT, preview TEXT
);
CREATE TABLE IF NOT EXISTS course_release(
    id TEXT NOT NULL, title TEXT NOT NULL, revision INTEGER NOT NULL, book TEXT NOT NULL,
    published_at INTEGER NOT NULL, PRIMARY KEY(id,revision), UNIQUE(title,revision)
);
"""
PREFIX="book."
FIELDS={"prompt","options","type","answer","explanation","points"}
# Layout warnings can be reviewed against the original. Missing material cannot.
BLOCK={"formula","object","hidden","field","revision","no_layer","sparse","pdf_objects","pdf_extra",
       "block","attachment","nested","table_wrap","encoding","merged","external","wrapped","row_layout"}


def require(ok,message):
    if not ok:raise ValueError(message)


def pack(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def revisions(c):
    return {r[0]:r[1] for r in c.execute("SELECT id,max(revision) FROM course_release GROUP BY id")}


def goals(c):
    return [dict(id=r[0],title=r[1]) for r in c.execute(
        "SELECT id,title FROM course_release GROUP BY id,title ORDER BY title")]


def edition(c,cid,revision=None):
    require(isinstance(cid,str) and cid.startswith(PREFIX),"课程标识无效")
    if revision is None:revision=revisions(c).get(cid)
    require(type(revision) is int and 1<=revision<2**63,"课程版本无效")
    row=c.execute("SELECT book FROM course_release WHERE id=? AND revision=?",(cid,revision)).fetchone()
    require(row,"未找到此版本的课程")
    book=json.loads(row[0])
    require(book["id"]==cid and book["revision"]==revision and sha(book["lecture"])==book["sourceSha256"],
            "讲义版本或摘要不一致")
    return book


def listing(c):
    return [edition(c,cid,v) for cid,v in revisions(c).items()]


def course_id(title):
    return PREFIX+sha(title)[:24]


def check_external(c,batch):
    # Raw JSON imports cannot edit versioned studio material outside the release path.
    titles={row["title"] for row in goals(c)}
    if isinstance(batch.get("records"),list):
        for q in batch["records"]:
            if isinstance(q,dict):
                require(not str(q.get("id","")).startswith(PREFIX) and str(q.get("course")) not in titles,
                        "已发布的课程请在课程制作中修订，不能用普通题库导入覆盖。")


def canonical_questions(pair,validate):
    require(isinstance(pair,list) and len(pair)==2,"请为每个核心知识点提供一道诊断题和一道应用题")
    items=[]
    for row in pair:
        require(isinstance(row,dict) and row.get("type") in ("single","boolean","multiple"),"仅支持单选、判断和全对多选")
        q={k:row.get(k) for k in FIELDS}
        q["points"]=row.get("points",1)
        q["options"]=row.get("options",[])
        for field in ("prompt","explanation"):
            require(isinstance(q[field],str) and formats.printable(q[field]),"请提供纯文本题干和解析")
            q[field]=formats.clean(q[field],field)
        check=validate(dict(q,id="draft",version=1,difficulty="基础",chapter="章节",skill="知识点",course="试读",source="待核"))
        opts=check["options"]
        require(all(formats.printable(x) for x in opts) and len(set(formats.key(x) for x in opts))==len(opts),
                "选项重复或含不可见字符")
        items.append({k:check[k] for k in FIELDS})
    require(formats.key(items[0]["prompt"])!=formats.key(items[1]["prompt"]),"两道题的题干必须不同，请用新情境考查应用")
    return items


def questions(p,validate):
    fmt=p.get("format")
    text=p.get("text")
    require(fmt in ("json","gift","aiken") and isinstance(text,str) and 0<len(text)<=100000,"请选择题库格式并提供两道题")
    text=text.removeprefix("\ufeff").replace("\r\n","\n").replace("\r","\n")
    require(formats.printable(text),"题库含不可见字符")
    if fmt=="json":
        data=json.loads(text)
        if isinstance(data,dict):
            require(data.get("type")=="questions","请选择 questions 题库")
            data=data.get("records")
        return canonical_questions(data,validate)
    pair=[]
    for group in formats.blocks(text):
        try:
            parsed=(formats.aiken if fmt=="aiken" else formats.gift)(group)
            if not parsed:continue
            prompt,kind,opts,answer,explanation,_=parsed
            pair.append(dict(prompt=prompt,type=kind,options=opts,answer=answer,points=1,explanation=explanation))
        except ValueError as e:
            raise ValueError(f"第 {group[0][0]} 行起的题目有误。{e}") from None
    return canonical_questions(pair,validate)


def analyze(material):
    doc=material["lecture"]
    report=material["report"]
    rows=doc["rows"]
    errors=[f'{issue["at"]} · {issue["message"]}' for issue in report["issues"] if issue["code"] in BLOCK]
    errors.extend(f'L{r["line"]} · {r["reason"]}' for r in rows if r["status"]=="pending")
    separators=sum(r["kind"]=="compare" and r["reason"]=="Markdown 对比表头" for r in rows)
    if doc["skipped"]>separators:
        lines=doc["source"].split("\n")
        # word_reader 仅给未按对比表解析的物理表行添加四格缩进。
        table_lines=[o["line"] for o in material["origins"]
                     if o["kind"]=="table_row" and lines[o["line"]-1].startswith("    ")]
        if table_lines:
            locations="、".join(f"L{i}" for i in table_lines[:6])+("…" if len(table_lines)>6 else "")
            errors.append(f"{locations} · DOCX 表格共 {len(table_lines)} 行仅按物理行列转写，未参与结构解析。"
                          "请对照原件逐行核对表头与单元格，在副本中按原义写成正文，保留单位和空缺，再重新导入。")
        if doc["skipped"]>separators+len(table_lines):
            errors.append("讲义含跳过的结构，请核对缩进、代码块或注释，保留原意整理为正文后重新解析。")
    sections={r["line"]:r["parts"][0] for r in rows if r["kind"]=="section"}
    targets={r["line"]:r for r in rows if r["kind"]=="goal" and r["status"]=="supported"}
    units={}
    for r in rows:
        if r["kind"]!="concept" or r["status"]!="supported":continue
        name=r["parts"][0]
        line=r["line"]
        goal=next((targets[i] for i in r["refs"] if i in targets and name in targets[i]["parts"]),None)
        if not goal or r["section"] not in sections or len(r["parts"])<2 or not r["parts"][1].strip():
            errors.append(f"L{line} · 请给「{name}」补齐章节、同节同名学习目标和定义。")
            continue
        if name in units:
            errors.append(f"L{line} · 知识点名称「{name}」重复，请按情境区分。")
            continue
        end=next((i-1 for i in sections if i>r["section"]),report["lines"])
        units[name]=dict(name=name,chapter=sections[r["section"]],section=r["section"],end=end,
                         goal_line=goal["line"],level=r["level"],line=line,quote=r["quote"],parents=[])
    for r in targets.values():
        for name in r["parts"]:
            if name not in units or units[name]["section"]!=r["section"]:
                errors.append(f'L{r["line"]} · 目标「{name}」缺少同节定义。')
    core={n:u for n,u in units.items() if u["level"] in ("must","understand")}
    if not core:
        hint="请按示例写入章节、学习目标和同名定义。"
        if any(r["status"]=="pending" and "否定" in r["reason"] and "不" in r["quote"] for r in rows):
            hint="术语中的「不」也可能触发否定提示。请按行号核对原文，若用词准确，请保留原词、暂缓发布。"
        errors.append("未找到可练习的知识点。"+hint)
    if len(core)>30:errors.append("一次最多发布 30 个核心知识点，请拆分课程。")
    if any(len(u["chapter"])>200 for u in core.values()):errors.append("章节名称超过 200 字，请缩短标题。")
    for r in rows:
        if r["kind"]!="prerequisite" or r["status"]!="supported":continue
        a,b=r["parts"]
        if a not in core or b not in core:
            errors.append(f'L{r["line"]} · 先修关系两端都要有可练习的知识点。')
        elif a not in core[b]["parents"]:core[b]["parents"].append(a)
    done=set()
    while True:
        new={n for n,u in core.items() if set(u["parents"])<=done}-done
        if not new:break
        done.update(new)
    if len(done)!=len(core):errors.append("先修关系成环，请核对 "+"、".join(n for n in core if n not in done))
    return list(units.values()),errors


def check_title(c,title,latest):
    require(isinstance(title,str) and title==title.strip() and 1<=len(title)<=100 and title!="全部" and
            formats.printable(title) and "\n" not in title and "\t" not in title,"请输入 1 至 100 字的单行课程名")
    cid=course_id(title)
    require(title not in {x["title"] for x in offline.catalogue()},"该名称属于内置课程，请换一个课程名。")
    base=revisions(c).get(cid,0)
    if not base:require(all(q["course"]!=title for q in latest(c)),"课程名与独立题库重名，请更换名称。")
    return cid,base


def inspect(c,owner,p,latest):
    cid,base=check_title(c,p.get("title"),latest)
    name=p.get("file")
    require(isinstance(name,str) and re.fullmatch(r'[^/\\:\x00-\x1f]{1,150}',name) and formats.printable(name),
            "请输入不含路径的讲义文件名")
    require(isinstance(p.get("data"),str),"请选择文件或粘贴讲义")
    try:raw=base64.b64decode(p["data"],validate=True)
    except ValueError:raise ValueError("文件编码错误，请重新选择") from None
    material=convert(name,raw)
    report=material["report"]
    if "failure" in report:raise ValueError(report["failure"]["message"])
    units,errors=analyze(material)
    # Only an exact, reviewed definition can reuse a prior pair as editable draft input.
    if base and not errors:
        previous={s["name"]:s for s in edition(c,cid,base)["skills"]}
        bank={q["id"]:q for q in latest(c) if q["course"]==p["title"]}
        for u in units:
            old=previous.get(u["name"])
            if old and all(old[k]==u[k] for k in ("quote","level","parents","chapter")):
                u["suggested"]=[{k:bank[x["id"]][k] for k in FIELDS} for x in old["questions"]]
    ref=secrets.token_hex(16)
    draft=dict(title=p["title"],id=cid,base=base,ref=ref,units=units,errors=errors,**material)
    c.execute("INSERT OR REPLACE INTO studio_draft(owner,ref,draft) VALUES(?,?,?)",(owner,ref,pack(draft)))
    return draft


def build(draft,p,validate):
    require(not draft["errors"],"仍有未解决的讲义错误，请修正原件并重新解析。")
    report=draft["report"]
    require(p.get("sha256")==report["sha256"] and sha(draft["lecture"]["source"])==report["sourceSha256"],
            "讲义摘要变化，请重新解析")
    require(p.get("checked") is True,"请先核对全文、来源和待核清单")
    submitted=p.get("units")
    require(isinstance(submitted,list) and len(submitted)==len(draft["units"]),"请逐项核对知识点")
    rev=draft["base"]+1
    cid=draft["id"]
    title=draft["title"]
    skills=[]
    ids={u["name"]:cid+"."+sha(u["name"])[:16] for u in draft["units"]}
    questions=[]
    prompts=set()
    for item,u in zip(submitted,draft["units"]):
        require(isinstance(item,dict) and item.get("checked") is True and
                all(pack(item.get(k))==pack(u[k]) for k in ("line","goal_line","quote","level")),
                f'L{u["line"]} · 请重新核对目标、定义和教学重点。')
        name=u["name"]
        if u["level"]=="know":
            require(not item.get("questions"),"了解项只供阅读")
            continue
        pair=canonical_questions(item.get("questions"),validate)
        sid=ids[name]
        parents=[ids[n] for n in u["parents"]]
        refs=[]
        for key,q in zip(("1.check","2.apply"),pair):
            prompt=formats.key(q["prompt"])
            require(prompt not in prompts and q["explanation"]!=formats.FALLBACK,"题干不能重复，且必须为每道题填写解析。")
            prompts.add(prompt)
            origin=draft["origins"][u["line"]-1]["at"]
            source=f'{report["file"]} v{rev} L{u["line"]} · {origin} · {report["sha256"][:12]}'
            row=validate(dict(q,id=sid+"."+key,version=rev,course=title,chapter=u["chapter"],skill=name,
                              source=source,prerequisites=[x+".2.apply" for x in parents],difficulty="基础" if key=="1.check" else "进阶"))
            questions.append(row)
            refs.append(dict(id=row["id"],version=rev))
        public={k:u[k] for k in ("name","chapter","section","end","level","line","goal_line","quote","parents")}
        skills.append(dict(public,id=sid,course=cid,questions=refs,prerequisites=parents,day=len(skills)+1,
                           hint="先合上讲义，用自己的话解释「"+name+"」，再核对定义和例子。",
                           task="给「"+name+"」另举一个例子，解释它为什么符合定义。"))
    require(bool(questions),"需要至少一组诊断题和应用题")
    book=dict(id=cid,title=title,lecture=draft["lecture"]["source"],file=report["file"],
              sha256=report["sha256"],sourceSha256=report["sourceSha256"],revision=rev,
              origins=draft["origins"],skills=skills,bankSha256=sha(pack(questions)),
              chapters=list(dict.fromkeys(s["chapter"] for s in skills)),prepared=len(questions),ready=len(questions))
    return book,questions


def handle(c,owner,op,p,latest,validate,insert,conflict):
    if op=="questions":return questions(p,validate)
    if op=="inspect":return inspect(c,owner,p,latest)
    row=c.execute("SELECT * FROM studio_draft WHERE owner=?",(owner,)).fetchone()
    if op=="draft":
        if not row:return {}
        return dict(draft=json.loads(row["draft"]),review=json.loads(row["preview"]) if row["preview"] else None)
    if not row or p.get("ref")!=row["ref"]:raise conflict("讲义草稿已变，请重新载入当前草稿。")
    draft=json.loads(row["draft"])
    cid,base=check_title(c,draft["title"],latest)
    if base!=draft["base"]:raise conflict("已有新版本发布，请重新解析、核对版本差异。")
    if op=="preview":
        book,bank=build(draft,p,validate)
        previous=edition(c,cid,base) if base else None
        old={s["name"]:s for s in previous["skills"]} if previous else {}
        new={s["name"]:s for s in book["skills"]}
        added=[n for n in new if n not in old]
        removed=[n for n in old if n not in new]
        changed=[n for n in new if n in old and any(new[n][k]!=old[n][k]
                 for k in ("line","goal_line","quote","level","parents","chapter"))]
        ticket=secrets.token_hex(16)
        c.execute("UPDATE studio_draft SET ticket=?,preview=? WHERE owner=?",(ticket,pack(p),owner))
        return dict(ticket=ticket,title=book["title"],base=base,revision=book["revision"],sha256=book["sha256"],
                    sourceChanged=not previous or previous["sourceSha256"]!=book["sourceSha256"],
                    previousCount=previous["prepared"] if previous else 0,questions=bank,
                    added=added,removed=removed,changed=changed)
    require(op=="publish" and set(p)=={"ref","ticket","confirm"} and p["confirm"] is True,"请确认发布审核结果")
    if not row["ticket"] or p["ticket"]!=row["ticket"]:raise conflict("预览已失效，请重新核对后发布。")
    book,bank=build(draft,json.loads(row["preview"]),validate)
    rev=book["revision"]
    insert(c,dict(schema_version=1,type="questions",batch_id=cid+".v"+str(rev),records=bank))
    c.execute("INSERT INTO course_release VALUES(?,?,?,?,?)",(cid,book["title"],rev,pack(book),int(time.time())))
    c.execute("DELETE FROM studio_draft WHERE owner=?",(owner,))
    return dict(id=cid,title=book["title"],revision=rev,count=len(bank))

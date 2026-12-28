"use strict";
// Staff only. The server owns the parsed record, version number, review and question IDs.
const Studio=(()=>{
 const example="# 纸桥试验\n学习目标：掌握 桥面\n定义：桥面：纸桥上承载物品的部分。\n流程：折纸 → 架桥 → 加载\n把一个纸团放在桥面中间，观察纸桥的形状。";
 const examplePair=[
   {type:"single",prompt:"纸桥上直接承载物品的部分叫什么？",options:["桥面","桥脚"],answer:0,points:1,explanation:"桥面是纸桥上用来承载物品的部分。"},
   {type:"single",prompt:"小禾想观察纸桥承重时的变化，纸团应该放在哪里？",options:["桌面上","桥面中间","桥下的空隙里"],answer:1,points:1,explanation:"放在桥面中间，纸团的重量才会作用在桥面上。"}
 ];
 const field=(label,control)=>{const box=node("label",label,"studioField");box.append(control);return box};
 const input=(id,type="text")=>{const e=node("input");e.type=type;if(id)e.id=id;return e};
 const button=(label,fn,cls="quiet",id="")=>{
   const e=node("button",label,cls);e.type="button";if(id)e.id=id;
   e.onclick=async()=>{
     if(e.disabled)return;
     e.disabled=true;
     try{await fn()}catch(err){message(err.message,true);$("studioStatus").scrollIntoView({block:"center"})}
     finally{e.disabled=false}
   };
   return e;
 };
 const check=(label,id)=>{
   const x=input(id,"checkbox"),wrap=node("label",undefined,"studioCheck");
   wrap.append(x,node("span",label));return {wrap,x};
 };
 function message(s,err=false){
   const e=$("studioStatus");e.textContent=s;e.className=err?"incorrect":"muted";
 }
 function encode(bytes){
   let s="";
   for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));
   return btoa(s);
 }
 function editor(i){
   const box=node("fieldset",undefined,"pairEditor"),type=node("select"),prompt=node("textarea"),opts=node("textarea");
   const key=input(),explain=node("textarea"),points=input(null,"number");
   type.append(new Option("单选","single"),new Option("判断","boolean"),new Option("全对多选","multiple"));
   prompt.rows=2;opts.rows=3;explain.rows=2;
   points.min="1";points.max="100";points.value="1";
   const top=node("div",undefined,"editorRow"),choice=field("选项 · 按 A、B、C 顺序，每行一项",opts);
   key.placeholder="例如 A";opts.placeholder="第一项\n第二项";explain.placeholder="交卷后显示，解释为什么";
   const answer=field("正确选项",key);
   const sync=()=>{
     choice.hidden=type.value==="boolean";
     answer.firstChild.textContent=type.value==="boolean"?"判断 · 填对或错":type.value==="multiple"?"正确选项 · 例如 A,C":"正确选项 · 例如 B";
   };
   type.onchange=sync;sync();
   top.append(field("题型",type),field("分数",points),answer);
   box.append(node("legend",i?"应用题 · 换个情境":"诊断题 · 检查理解"),field("题干",prompt),choice,top,field("解析",explain));
   const letter=n=>String.fromCharCode(65+n);
   function fill(q){
     type.value=q.type;sync();points.value=q.points;prompt.value=q.prompt;
     opts.value=(q.options||[]).join("\n");
     key.value=q.type==="boolean"?(q.answer?"对":"错"):q.type==="single"?letter(q.answer):q.answer.map(letter).join(",");
     explain.value=q.explanation==="原题未提供解析，请结合原题来源复核。"?"":q.explanation;
   }
   function value(){
     const kind=type.value,a=key.value.trim().toUpperCase();
     const options=kind==="boolean"?[]:opts.value.split("\n").map(x=>x.trim());
     const answers=a.split(/[，,、\s]+/);
     if(!prompt.value.trim()||!explain.value.trim())throw Error("请为每道题填写题干和解析。");
     if(kind==="boolean"&&!["对","错"].includes(a))throw Error("判断题请填写对或错。");
     if(kind!=="boolean"&&(!answers.every(s=>/^[A-J]$/.test(s))||kind==="single"&&answers.length!==1))
       throw Error("请用字母标明正确选项，例如 A 或 A,C。");
     const indexes=answers.map(x=>x.charCodeAt(0)-65);
     return {type:kind,prompt:prompt.value.trim(),options,explanation:explain.value.trim(),
       answer:kind==="boolean"?a==="对":kind==="single"?indexes[0]:indexes,points:Number(points.value)};
   }
   return {box,fill,value};
 }
 function mount(host){
   const shell=node("section",undefined,"studio");shell.id="studio";
   const top=node("div",undefined,"studioTop"),area=node("div",undefined,"studioInput"),status=node("p"),review=node("section"),preview=node("section");
   let draft=null,proof=null,editors=[],change=0;
   const title=input("courseTitle"),source=node("textarea"),file=input("lectureFile","file");
   source.id="lectureInput";source.rows=6;source.placeholder=example;title.placeholder="例如  纸桥试验";title.maxLength=100;
   file.accept=".md,.markdown,.txt,.docx,.pdf";
   status.id="studioStatus";status.setAttribute("role","status");review.id="studioReview";preview.id="studioPreview";
   const rawCheck=check("已核对原件、全文及所有提示，确认没有遗漏或错误。","reviewSource");
   function invalidate(){
     change++;proof=null;preview.replaceChildren();
   }
   function clear(){
     invalidate();draft=null;editors=[];review.replaceChildren();
   }
   function importPair(pair){
     const details=node("details"),fmt=node("select"),text=node("textarea"),upload=input(null,"file");
     fmt.append(new Option("Aiken","aiken"),new Option("GIFT","gift"),new Option("题库 JSON","json"));
     text.rows=5;text.placeholder="按诊断、应用顺序放入两道题。Aiken 和 GIFT 题目之间空一行。";
     upload.accept=".txt,.json,.aiken,.gift";
     upload.onchange=async()=>{
       const f=upload.files[0];if(!f)return;
       try{
         if(f.size>400000)throw Error("题目文件过大，请只选两道题。");
         text.value=new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer());
         const ext=f.name.split(".").pop().toLowerCase();
         if(["aiken","gift","json"].includes(ext))fmt.value=ext;
       }catch(e){message(e.message,true)}
     };
     const fill=button("转换并填入下方两题",async()=>{
       const rows=await api("/api/studio/questions",{format:fmt.value,text:text.value});
       invalidate();pair.forEach((e,i)=>e.fill(rows[i]));details.open=false;
       message("已填入题目。请检查选项和答案，补齐解析后预览。");
     });
     details.append(node("summary","从题库填入两题 · Aiken / GIFT / JSON"),field("格式",fmt),upload,text,fill);
     return details;
   }
   function reviewUnit(u,i,saved){
     const box=node("article",undefined,"reviewUnit"),pair=[],confirm=check(
       "已核对「"+u.name+"」的教学重点、原句"+(u.level==="know"?"":"和两道题的依据"),"reviewUnit"+i);
     box.append(node("small",u.chapter+" · "+Lecture.tier[u.level]+" · 目标 L"+u.goal_line+" / 定义 L"+u.line),
       node("h3",u.name),node("p",u.quote,"unitQuote"));
     if(u.parents.length)box.append(node("small","先修 · "+u.parents.join("、")));
     if(u.level!=="know"){
       pair.push(editor(0),editor(1));
       const group=node("div",undefined,"questionPair");
       const auto=saved?.questions||u.suggested||(draft.lecture.source===example?examplePair:null);
       if(u.suggested&&!saved)box.append(node("small","已带入上一版题目。请结合新讲义重新核对并修改。"));
       pair.forEach((e,k)=>{if(auto)e.fill(auto[k]);group.append(e.box)});
       box.append(importPair(pair),group);
     }
     box.append(confirm.wrap);review.append(box);
     return ()=>{
       if(!confirm.x.checked)throw Error("请先核对「"+u.name+"」。");
       return {line:u.line,goal_line:u.goal_line,level:u.level,quote:u.quote,checked:true,questions:pair.map(e=>e.value())};
     };
   }
   function missingGoals(d,rowMap){
     const concepts=d.lecture.rows.filter(r=>r.kind==="concept");
     const candidates=concepts.filter(r=>r.status==="supported"&&r.section&&r.parts[1]&&!r.refs.length&&
       concepts.every(other=>other===r||other.parts[0]!==r.parts[0]));
     if(!candidates.length)return;
     const editable=()=>!file.files.length&&source.value.replace(/^\uFEFF/,"")===d.lecture.source;
     const box=node("details"),selected=new Map();
     box.open=true;
     box.append(node("summary","有定义、缺同节目标 · "+candidates.length+" 条"),
       node("p","请核对原句，再逐项选择教学等级。全课至少有一个掌握或理解项。"+
         (editable()?"插入后请重新解析。":"请将选好的目标行复制到原件对应定义前，再重新导入。")));
     for(const r of candidates){
       const level=node("select"),goal=node("p"),origin=d.origins[r.line-1].at;
       level.append(new Option("待选择",""),...["掌握","理解","了解"].map(v=>new Option(v,v)));
       level.onchange=()=>{
         selected.delete(r.line);goal.textContent="";
         if(!level.value)return;
         const text="学习目标："+level.value+" "+r.parts[0];
         const [parsed]=Lecture.parse(text).rows;
         if(parsed?.kind!=="goal"||parsed.parts.length!==1||parsed.parts[0]!==r.parts[0]){
           goal.textContent="当前规则无法识别这个目标，请人工调整术语和定义。";return;
         }
         selected.set(r.line,text);goal.textContent=text;
       };
       box.append(node("small",rowMap.get(r.section).parts[0]+" · L"+r.line+(origin==="L"+r.line?"":" · "+origin)),
         node("p",r.quote,"unitQuote"),field("「"+r.parts[0]+"」的教学目标",level),goal);
     }
     if(editable())box.append(button("将所选目标插入粘贴区",()=>{
       if(!selected.size)throw Error("请先核对定义并选择教学等级。");
       if(!editable())throw Error("讲义已变，请重新解析。");
       const parts=source.value.split("\n");
       for(const [line,goal] of selected)parts[line-1]=goal+"\n"+parts[line-1];
       const next=parts.join("\n");
       if(next.length>Lecture.limits.chars||parts.length+selected.size>Lecture.limits.lines||
          d.lecture.rows.length+selected.size>Lecture.limits.records)
         throw Error("插入后讲义过长，请分章处理。");
       source.value=next;clear();source.focus();
       message("已插入 "+selected.size+" 条目标。请核对粘贴区并重新解析，尚未更新草稿。");
     },"quiet","insertGoals"));
     review.append(box);
   }
   function display(d,saved){
     clear();draft=d;
     const r=d.report,summary=node("div",undefined,"reviewSummary");
     summary.append(node("h3","02　核对讲义和练习"),node("p",d.title+" · "+r.file+" · "+r.lines+" 行 · "+
       d.units.length+" 个知识点 · "+(d.base?"修订 v"+d.base+" → v"+(d.base+1):"首次发布")),
       node("small","原件 SHA-256  "+r.sha256));
     const lines=node("details"),code=node("pre",undefined,"studioSource");
     lines.append(node("summary","查看全文与原始位置 · "+r.records+" 条结构记录"));
     const rowMap=new Map(d.lecture.rows.map(x=>[x.line,x]));
     d.lecture.source.split("\n").forEach((v,i)=>{
       const info=rowMap.get(i+1),origin=d.origins[i].at;
       const row=node("div","L"+(i+1)+"　"+(info?Lecture.labels[info.kind]+"　":"")+v);
       if(origin!=="L"+(i+1))row.append(node("small",origin,"physicalOrigin"));
       if(info?.status==="pending")row.className="incorrect";
       code.append(row);
     });
     lines.append(code);summary.append(lines);
     if(r.issues.length){
       const warnings=node("details");warnings.open=true;
       warnings.append(node("summary","需要人工核对 · "+r.issues.length+" 项"));
       for(const issue of r.issues)if(issue.code!=="coverage")warnings.append(node("p",issue.at+" · "+issue.message,"muted"));
       if(r.skipped)warnings.append(node("p",r.skipped+" 行未参与结构解析，请对照原件确认。"));
       if(r.pendingLines.length)warnings.append(node("p","待确认的原文行号　"+r.pendingLines.join("、")));
       if(r.ignored)warnings.append(node("p",r.ignored+" 行保留为普通原文，请确认是否有漏掉的知识点。"));
       summary.append(warnings);
     }
     review.append(summary);
     if(d.errors.length){
       missingGoals(d,rowMap);
       for(const s of d.errors)review.append(node("p",s,"incorrect"));
       message("暂不能发布。请修正原件后重新解析。",true);lines.open=true;return;
     }
     rawCheck.x.checked=false;
     review.append(rawCheck.wrap);
     editors=d.units.map((u,i)=>reviewUnit(u,i,saved?.units[i]));
     review.append(button("生成发布预览",async()=>{
       if(!rawCheck.x.checked)throw Error("请核对全文和原始位置。");
       invalidate();
       const version=change;
       const data=await api("/api/studio/preview",{ref:d.ref,sha256:r.sha256,checked:true,units:editors.map(f=>f())});
       if(change!==version)return;
       proof=data;showPreview(data);
     },"primary","previewCourse"));
     message("结构检查通过。核对来源后为每个核心知识点填写两道题。");
   }
   function showPreview(v){
     preview.replaceChildren(node("h3","03　发布预览"),node("strong",v.title+" · v"+v.revision),
       node("p",v.base?"修订已发布的 v"+v.base+"。"+(v.sourceChanged?"讲义有改动。":"讲义正文未变。")+
         "题目从 "+v.previousCount+" 道变为 "+v.questions.length+" 道。旧答卷会保留，新版本需重新作答。":
         "本次将新增一门课程、一个学习目标和 "+v.questions.length+" 道题。"));
     for(const [key,label] of [["added","新增知识点"],["changed","调整或移动知识点"],["removed","移除知识点"]]){
       if(v[key].length)preview.append(node("p",label+"　"+v[key].join("、"),key==="removed"?"incorrect":"muted"));
     }
     v.questions.forEach((q,i)=>{
       const row=node("article",undefined,"previewItem");
       const key=q.type==="boolean"?(q.answer?"对":"错"):[q.answer].flat().map(k=>q.options[k]).join("、");
       row.append(node("strong",(i%2?"应用":"诊断")+" · "+q.skill+" · "+q.prompt),node("p","参考答案　"+key+"　·　"+q.points+" 分"),
         node("p",q.explanation),node("small",q.source));preview.append(row);
     });
     const agree=check("已核对以上内容，确认发布给本机所有学员。","publishConfirm");
     preview.append(agree.wrap,button("发布课程",async()=>{
       if(!agree.x.checked||v!==proof)throw Error("请先确认当前发布预览。");
       const data=await api("/api/studio/publish",{ref:draft.ref,ticket:v.ticket,confirm:true});
       clear();source.value="";file.value="";title.value="";
       message("已发布「"+data.title+"」v"+data.revision+"，共 "+data.count+" 道题。学员刷新后可在「学习目标」中选择。");
       await loadCatalogue();status.scrollIntoView({block:"center"});
     },"primary","publishCourse"));
     message("预览已保存，修改任何知识点或题目后需重新预览。");preview.scrollIntoView({block:"start"});
   }
   const sample=button("填入纸桥样课",()=>{
     if((source.value||file.files.length||draft)&&!confirm("用样课替换本页尚未发布的内容？"))return;
     clear();file.value="";source.value=example;title.value="纸桥试验";message("已填入讲义。点击「解析讲义」查看示范题和核对项。");
   },"quiet","fillExample");
   const restore=button("恢复最近草稿",async()=>{
     const r=await api("/api/studio/draft");
     if(!r.draft){message("尚无未发布的课程。");return}
     file.value="";source.value="";title.value=r.draft.title;
     if(["md","markdown","txt"].includes(r.draft.report.format))source.value=r.draft.lecture.source;
     display(r.draft,r.review);
     review.scrollIntoView({block:"start"});
   },"quiet","restoreCourse");
   const inspect=button("解析讲义",async()=>{
     const f=file.files[0];
     if(!title.value.trim()||(!f&&!source.value.trim()))throw Error("请填写课程名称，并选择文件或粘贴文本。");
     if(f&&f.size>12*1024*1024)throw Error("请分章导入，单文件不得超过 12 MiB。");
     clear();const version=change;message("正在本机解析并核对原文位置…");
     const bytes=f?new Uint8Array(await f.arrayBuffer()):new TextEncoder().encode(source.value);
     const d=await api("/api/studio/inspect",{file:f?f.name:"讲义.md",title:title.value.trim(),data:encode(bytes)});
     if(change!==version)return;
     display(d,null);review.scrollIntoView({block:"start"});
   },"primary","inspectCourse");
   const menu=node("div",undefined,"actions");menu.append(sample,restore);
   top.append(node("h2","课程制作"),menu);
   area.append(node("h3","01　导入讲义"),field("课程名称 · 同名发布将生成新版本",title),
     field("选择文件 · UTF-8 TXT / Markdown / DOCX / 文字 PDF",file),
     field("或粘贴讲义 · 每个知识点都要有同名目标和定义",source),
     node("small","解析会更新本账号的课程草稿。生成预览后才保存题目，未发布的内容学员不可见。"),inspect);
   title.oninput=clear;
   source.oninput=()=>{file.value="";clear()};
   file.onchange=()=>{if(file.files.length)source.value="";clear()};
   review.addEventListener("input",invalidate);
   shell.append(top,area,status,review,preview);host.prepend(shell);
 }
 return {mount};
})();

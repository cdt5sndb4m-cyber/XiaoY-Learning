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
 function editor(i,name){
   const box=node("fieldset",undefined,"pairEditor"),type=node("select"),prompt=node("textarea"),opts=node("textarea");
   const key=input(),explain=node("textarea"),points=input(null,"number");
   type.append(new Option("单选","single"),new Option("判断","boolean"),new Option("全对多选","multiple"));
   if(i===1)type.append(new Option("简答 · 教师批改","short"));
   prompt.rows=2;opts.rows=3;explain.rows=2;
   points.min="1";points.max="100";points.value="1";
   const top=node("div",undefined,"editorRow"),choice=field("选项 · 按 A、B、C 顺序，每行一项",opts);
   key.placeholder="例如 A";opts.placeholder="第一项\n第二项";
   const answer=field("正确选项",key);
   const rubric=node("textarea"),criteria=field("评分要点 · 有效作答提交后需等待教师人工批改",rubric);
   rubric.placeholder="逐项写明得分条件和分值，供老师批改时核对。";
   const sync=()=>{
     const short=type.value==="short";
     choice.hidden=short||type.value==="boolean";
     answer.hidden=short;criteria.hidden=!short;
     explain.placeholder=short?"说明解题思路，批改时由老师另写评语。":"交卷后显示，解释为什么";
     answer.firstChild.textContent=type.value==="boolean"?"判断 · 填对或错":type.value==="multiple"?"正确选项 · 例如 A,C":"正确选项 · 例如 B";
   };
   type.onchange=sync;sync();
   top.append(field("题型",type),field("分数",points),answer);
   box.append(node("legend",i?"应用题 · 换个情境":"诊断题 · 检查理解"),field("题干",prompt),choice,top,field("解析",explain));
   if(i===1)box.append(criteria);
   const letter=n=>String.fromCharCode(65+n);
   function fill(q){
     type.value=q.type;sync();points.value=q.points;prompt.value=q.prompt;
     opts.value=(q.options||[]).join("\n");
     rubric.value=q.type==="short"?q.rubric:"";
     key.value=q.type==="short"?"":q.type==="boolean"?(q.answer?"对":"错"):q.type==="single"?letter(q.answer):q.answer.map(letter).join(",");
     explain.value=q.explanation==="原题未提供解析，请结合原题来源复核。"?"":q.explanation;
   }
   function value(){
     if(type.value==="short"){
       if(!prompt.value.trim()||!explain.value.trim()||!rubric.value.trim())
         throw Error("「"+name+"」应用题 · 请填写简答题的题干、解析和评分要点。");
       return {type:"short",prompt:prompt.value.trim(),explanation:explain.value.trim(),
         rubric:rubric.value.trim(),points:Number(points.value)};
     }
     const kind=type.value,a=key.value.trim().toUpperCase();
     const options=kind==="boolean"?[]:opts.value.split("\n").map(x=>x.trim());
     const answers=a.split(/[，,、\s]+/);
     const at="「"+name+"」"+(i?"应用题":"诊断题")+" · ";
     if(!prompt.value.trim()||!explain.value.trim())throw Error(at+"请填写题干和解析。");
     if(kind==="boolean"&&!["对","错"].includes(a))throw Error(at+"判断题请填写对或错。");
     if(kind!=="boolean"&&(!answers.every(s=>/^[A-J]$/.test(s))||kind==="single"&&answers.length!==1))
       throw Error(at+"请用字母标明正确选项，例如 A 或 A,C。");
     const indexes=answers.map(x=>x.charCodeAt(0)-65);
     return {type:kind,prompt:prompt.value.trim(),options,explanation:explain.value.trim(),
       answer:kind==="boolean"?a==="对":kind==="single"?indexes[0]:indexes,points:Number(points.value)};
   }
   // Count filled fields only. Preview still owns validation.
   const filled=()=>[prompt,points,explain].every(x=>x.value.trim())&&
     (type.value==="short"?!!rubric.value.trim():!!key.value.trim()&&(type.value==="boolean"||!!opts.value.trim()));
   return {box,fill,value,filled};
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
   function importPair(pair,name,group,track){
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
     const update=track(name,pair,group,details);
     const fill=button("转换并填入下方两题",async()=>{
       const rows=await api("/api/studio/questions",{format:fmt.value,text:text.value});
       if(!review.contains(details))return;
       invalidate();pair.forEach((e,i)=>e.fill(rows[i]));details.open=false;update();
       message("已填入「"+name+"」的两题。"+(rows.some(q=>q.type==="short")?
         "请核对诊断题的答案、简答题的评分要点及两题解析，再生成预览。":"请检查选项和答案，补齐解析后预览。"));
     });
     details.append(node("summary","从题库填入两题 · Aiken / GIFT / JSON"),field("格式",fmt),upload,text,fill);
     return details;
   }
   function questionProgress(summary,total){
     const count=node("strong"),links=node("div",undefined,"actions");
     count.textContent="练习已填 0 / "+total+" 组";
     count.id="pairProgress";count.setAttribute("role","status");
     summary.append(count,node("small","每组含诊断题和应用题。选文件后还需点「转换并填入下方两题」。这里只统计填写情况，仍需核对并生成预览。"),links);
     return (name,pair,group,details)=>{
       const jump=button("待补 · "+name,()=>{
         details.querySelector("summary").focus({preventScroll:true});
         details.scrollIntoView({block:"start"});
       });
       links.append(jump);
       function update(){
         const complete=pair.every(e=>e.filled());
         if(complete===jump.hidden)return;
         jump.hidden=complete;
         const done=links.querySelectorAll("button[hidden]").length;
         links.hidden=done===total;
         count.textContent="练习已填 "+done+" / "+total+" 组";
       }
       group.addEventListener("input",update);
       update();
       return update;
     };
   }
   function reviewUnit(u,i,saved,track){
     const box=node("article",undefined,"reviewUnit"),pair=[],confirm=check(
       "已核对「"+u.name+"」的教学重点、原句"+(u.level==="know"?"":"和两道题的依据"),"reviewUnit"+i);
     box.append(node("small",u.chapter+" · "+Lecture.tier[u.level]+" · 目标 L"+u.goal_line+" / 定义 L"+u.line),
       node("h3",u.name),node("p",u.quote,"unitQuote"));
     if(u.parents.length)box.append(node("small","先修 · "+u.parents.join("、")));
     if(u.level!=="know"){
       pair.push(editor(0,u.name),editor(1,u.name));
       const group=node("div",undefined,"questionPair");
       const auto=saved?.questions||u.suggested||(draft.lecture.source===example?examplePair:null);
       if(u.suggested&&!saved)box.append(node("small","已带入上一版题目。请结合新讲义重新核对并修改。"));
       pair.forEach((e,k)=>{if(auto)e.fill(auto[k]);group.append(e.box)});
       box.append(importPair(pair,u.name,group,track),group);
     }
     box.append(confirm.wrap);review.append(box);
     return ()=>{
       if(!confirm.x.checked)throw Error("请先核对「"+u.name+"」。");
       return {line:u.line,goal_line:u.goal_line,level:u.level,quote:u.quote,checked:true,questions:pair.map(e=>e.value())};
     };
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
       for(const s of d.errors)review.append(node("p",s,"incorrect"));
       message("暂不能发布。请修正原件后重新解析。",true);lines.open=true;return;
     }
     rawCheck.x.checked=false;
     review.append(rawCheck.wrap);
     const track=questionProgress(summary,d.units.filter(u=>u.level!=="know").length);
     editors=d.units.map((u,i)=>reviewUnit(u,i,saved?.units[i],track));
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
       const key=q.type==="short"?"简答 · 等待教师批改 · 评分要点　"+q.rubric:
         "参考答案　"+(q.type==="boolean"?(q.answer?"对":"错"):[q.answer].flat().map(k=>q.options[k]).join("、"));
       row.append(node("strong",(i%2?"应用":"诊断")+" · "+q.skill+" · "+q.prompt),node("p",key+"　·　"+q.points+" 分"),
         node("p",q.explanation),node("small",q.source));preview.append(row);
     });
     preview.append(node("p","请逐题对照原文核对题干、所有选项、答案和解析，简答题逐项核对评分要点。删除无依据的内容。原文冲突、依据不足或单选题答案不唯一时，先留待确认，暂不发布为评分题。","muted"));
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
     display(r.draft,r.review);
     if(r.draft.report.format==="md"||r.draft.report.format==="txt")source.value=r.draft.lecture.source;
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

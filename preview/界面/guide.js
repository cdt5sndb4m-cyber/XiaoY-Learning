"use strict";
const Guide=(()=>{
 const steps={diagnose:"起点诊断",correct:"订正原题",apply:"换题检验",verify:"再讲后验证",focus:"周报同题复练",transfer:"隔天换题",calibrate:"同题自查",method:"新题练习",explain:"复练并解释",due:"到期复习",wait:"等待核对"};
 const habits={
   "概念没分清":"并排写出两个容易混淆的概念，各举一个例子。",
   "读题漏条件":"用自己的话复述题目条件，再检查每个条件用在了哪一步。",
   "步骤卡住":"写出能确定的第一步，再说说下一步还缺什么。",
   "解释不清":"试着用“因为……所以……”把证据和结论连起来。",
   "能独立讲清":"过一段时间再合上笔记，用新例子讲一遍。",
   "其他":"标出最不确定的一步，请指导者从这里追问。"
 };
 const statuses={correct:"答对",wrong:"未得满分",pending:"待老师批改",blank:"未作答",passed:"首答正确",failed:"首答失分",tied:"时间待核"};
 const btn=(label,fn,cls="quiet")=>{const b=action(label,fn);b.className=cls;return b};
 const line=(label,text)=>{
   const box=node("div",undefined,"guideLine");box.append(node("small",label),node("p",text));return box;
 };
 function habit(focus,support){
   return (["看过提示","对照示范"].includes(support)?"下次先收起提示，独立试一步。":"")+(habits[focus]||"");
 }
 function badge(text){return node("span",text,"guideBadge")}
 function result(x){return x?statuses[x.status]+(x.score==null||x.status==="blank"?"":" · "+x.score+"/"+x.points+" 分"):"尚未测过"}
 let latest=null;
 function home(d,retell=false){
   Priority.home(d.focus);
   Transfer.home(d.transfers);
   Method.home(d.methods);
   latest=d.guide;
   Recall.home(d.recall,retell);
   const g=d.guide,desk=$("guideDesk"),copy=node("div",undefined,"guideIntro"),actions=node("div",undefined,"guideButtons");
   const available=d.drafts.find(x=>x.attempt_id===g?.attempt_id);
   copy.append(badge(g?g.mentor+" · "+steps[g.step]:"Dot / 指导老师"));
   if(g){
     copy.append(node("h2",g.skill+" · "+(g.outcome?result(g.outcome):"正在练习")),line("练习要求",g.task),line("验收标准",g.criterion));
     if(g.focus)copy.append(line("我的自评",g.focus+" · "+g.support+"。"+habit(g.focus,g.support)));
     if(g.hinted)copy.append(line("系统提示","这次请求过提示。下次先合上提示，试着自己说出第一步。"));
     if(g.outcome&&d.recall?.due){
       const notes=node("details",undefined,"rcNotes");
       notes.append(node("summary","展开练习要求和复盘"),...copy.querySelectorAll(".guideLine"));
       copy.append(notes);
     }
     if(available)actions.append(btn("继续指导练习",()=>Drafts.resume(available),"guideMain"));
     else actions.append(btn("看思路与结果",()=>Daily.evidence(g.attempt_id,g),"guideMain"));
     if(g.step==="calibrate"&&g.outcome?.status==="correct"&&!g.method_hidden)
       actions.append(btn("自主检查",()=>Method.open(g.attempt_id),"quiet mdOffer"));
     if(g.outcome)actions.append(btn("对照指导前后",()=>Compare.open(g.attempt_id),"quiet viewCompare"));
     const n=d.inquiries?.pending||0;
     if(g.outcome||d.inquiries?.total)actions.append(btn(n?"我的追问 · "+n+" 条待继续":"我的追问",()=>Inquiry.open(d.inquiries?.total?null:g.attempt_id),"quiet openInquiry"));
     actions.append(btn("请教下一步",()=>open(g)));
   }else{
     copy.append(node("h2","把卡住的一步讲清楚"),node("p","选一个知识点，整理学情单给 Dot 或老师。收到建议后，带着明确的标准练一道题。"));
     actions.append(btn("请教与训练",()=>open(),"guideMain"));
   }
   actions.append(btn("查看复习效果",()=>{choosePanel("records",false);$("retentionView").click();window.scrollTo(0,0)},"quiet viewMemory"));
   desk.replaceChildren(copy,actions);
 }
 function hintLabel(h){return h.level==="method"?"约定的提醒":h.level==="light"?"轻提示":"一步提示"}
 function hintDesk(data){
   const box=$("hintDesk"),g=data.guide;
   box.hidden=!g;box.replaceChildren();
   if(!g)return;
   const intro=node("div",undefined,"cueIntro"),copy=node("div"),panel=node("div",undefined,"cueOpen");
   const status=node("small","","cueStatus");
   status.setAttribute("role","status");panel.hidden=true;
   const toggle=btn("",async()=>{
     if(active!==data||busy)return;
     if(!panel.hidden){render(false);$("reasoning").focus();return}
     if(g.hint){render(true);return}
     busy=true;Drafts.lock(true);status.textContent="正在保存你的第一步…";
     try{
       if(!await Drafts.flush()){status.textContent="草稿还没保存，请先处理保存提示。";return}
       const saved=await api("/api/guide/hint",{attempt_id:data.attempt_id,revision:data.revision});
       if(active!==data)return;
       data.revision=saved.revision;g.hint=saved.hint;Confidence.paint(data,0);render(true);
     }catch(error){
       status.textContent=error.message;
       if(error.status===409)Drafts.conflict(error.message);
     }finally{busy=false;Drafts.lock(false)}
   },"quiet cueToggle");
   toggle.setAttribute("aria-controls","hintPanel");panel.id="hintPanel";panel.setAttribute("aria-live","polite");
   intro.append(copy,toggle);box.append(intro,panel,status);
   function render(expanded){
     const h=g.hint;
     copy.replaceChildren(node("strong",h?"已保留提示前的尝试":"先自己试一步"),
       node("small",h?"可以修改作答，交卷后可以对照提示前的答案。":"可以直接交卷。卡住时，先作答或写依据，再请求提示。"));
     toggle.textContent=expanded?"收起，自己再试":h?"再看同一条提示":g.step==="method"?"我需要提醒":"给我一步提示";
     toggle.setAttribute("aria-expanded",String(expanded));
     status.textContent="";panel.hidden=!expanded;panel.replaceChildren();
     if(expanded){
       panel.append(node("strong",h.level==="method"?"上次约定的检查动作":h.level==="light"?"轻提示 · 上次在提示或示范后答对，这次只提醒方向":"一步提示 · 试试这个方法"),
                    node("p",h.cue),node("small","试着收起提示，用自己的话补充判断依据。"));
     }
   }
   render(false);
 }
 function hintReview(h,q,reason){
   const wrap=node("section",undefined,"cueReview"),pair=node("div",undefined,"cuePair");
   const stage=(name,answer,text)=>{
     const part=node("div");part.append(node("strong",name),node("p",display(answer,q)),node("small",text||"未记录判断依据"));return part;
   };
   pair.append(stage("请求提示前",h.response,h.reasoning),stage("交卷时",q.response,reason));
   wrap.append(pair,node("p",hintLabel(h)+"　"+h.cue,"cueText"),
     node("small","只对交卷答案评分。系统记录了提示请求，无法判断你是否使用了它。"));
   return wrap;
 }
 function quiz(data){
   const g=data.guide,brief=$("guideBrief"),input=$("reasoning");
   input.value=g?.reasoning||"";input.oninput=()=>Drafts.changed(280);
   brief.hidden=$("reasonBox").hidden=!g;hintDesk(data);
   brief.replaceChildren();
   if(!g)return;
   $("quizTitle").textContent="指导练习 · "+steps[g.step];
   brief.append(badge(g.mentor+" · 本次训练"),line("先做什么",g.task),line("怎样算做到",g.criterion));
 }
 function reflect(block,r){
   const g=r.guide,box=node("div",undefined,"guideReflect");
   const focus=input("select","reflectionFocus"),detail=input("textarea","reflectionDetail",2,800);
   const support=input("select","reflectionSupport");
   for(const key of ["未记录","独立完成","看过提示","对照示范"])support.append(new Option(key,key));
   support.value=g.reflection?.support||"未记录";
   focus.append(new Option("选择本次自评",""));
   for(const key of Object.keys(habits))focus.append(new Option(key,key));
   focus.value=g.reflection?.focus||"";detail.value=g.reflection?.detail||"";
   detail.placeholder="例如，我会数整格，还说不清为什么不能把两个半格合起来算。";
   const first=node("div"),second=node("div"),status=node("p",undefined,"reflectionStatus");
   status.setAttribute("role","status");
   const how=node("div");
   field(first,"对照标准，我现在的情况",focus);
   field(how,"这次怎样完成",support);
   field(second,"还想请教哪一步（选填）",detail);
   const dirty=()=>support.value!==(g.reflection?.support||"未记录")||focus.value!==(g.reflection?.focus||"")||detail.value!==(g.reflection?.detail||"");
   const update=()=>{
     status.textContent=(dirty()?"尚未保存。":g.reflection?"自评已保存。":"")+habit(focus.value,support.value);
   };
   focus.onchange=support.onchange=detail.oninput=update;update();
   const save=async()=>{
     if(!focus.value){status.textContent="请先选择本次自评。";focus.focus();return false}
     if(focus.disabled)return false;
     focus.disabled=detail.disabled=support.disabled=true;
     try{
       g.reflection=await api("/api/guide/reflect",{attempt_id:r.attempt_id,revision:g.reflection?.revision||0,
         focus:focus.value,detail:detail.value,support:support.value});
       update();
       await refresh();
       return true;
     }catch(e){status.textContent=e.message;return false}
     finally{focus.disabled=detail.disabled=support.disabled=false}
   };
   box.append(first,how,second,btn("保存自评",save,"quiet saveReflection"),status);
   block.append(box);
   return async()=>!focus.disabled&&(!dirty()||await save());
 }
 function report(panel,r){
   const g=r.guide;if(!g)return;
   const block=node("section",undefined,"guideReport");
   block.append(badge(g.mentor+" · "+steps[g.step]),node("h3","对照标准，检查自己的思路"),
     line("验收标准",g.criterion),g.hint?hintReview(g.hint,r.items[0],g.reasoning):line("交卷前的思路",g.reasoning||"这次没有记录判断依据。"));
   block.append(node("small","题目分数只反映作答结果。能否解释清楚，需要结合思路再核对。"));
   const ready=reflect(block,r),tools=node("div",undefined,"guideTools");
   if(r.method||g.step==="calibrate")Method.result(block,r,ready);
   if(r.trial)Trial.report(block,r,ready);
   if(r.guide?.step==="focus")Priority.result(block,r,ready);
   if(r.transfer||g.step==="focus")Transfer.result(block,r,ready);
   tools.append(btn("把结果带给指导者",async()=>{
     if(await ready())await open({question_id:r.items[0].id,version:r.items[0].version,report_id:r.attempt_id});
   },"guideMain"));
   tools.append(btn("对照指导前后",async()=>{if(await ready())Compare.open(r.attempt_id)},"quiet viewCompare"));
   tools.append(btn("追问与验证",async()=>{if(await ready())await Inquiry.open(r.attempt_id)},"quiet openInquiry"));
   if(g.source_id)tools.append(btn("查看指导前答卷",()=>Daily.evidence(g.source_id,{question_id:g.source_question,version:g.source_version})));
   block.append(tools);panel.append(block);
   return ready;
 }
 function consult(article,r,q){
   if(r.guide)return;
   article.append(btn("就这道题请教",()=>open({question_id:q.id,version:q.version,report_id:r.attempt_id}),"quiet askGuide"));
 }
 function field(parent,title,input){
   const label=node("label",title);label.htmlFor=input.id;
   parent.append(label,input);
 }
 function input(tag,id,rows,max){
   const el=node(tag);el.id=id;if(rows)el.rows=rows;if(max)el.maxLength=max;return el;
 }
 function appendix(r,q){
   const lines=["题目："+q.prompt];
   if(q.options?.length)lines.push("选项："+q.options.join(" / "));
   if(r.guide?.hint){
     const h=r.guide.hint;
     lines.push("提示前的作答："+display(h.response,q),"提示前的依据："+(h.reasoning||"未记录"),hintLabel(h)+"："+h.cue);
   }
   lines.push("我的作答："+display(q.response,q));
   if(r.guide?.reasoning)lines.push("我当时的思路："+r.guide.reasoning);
   if(r.guide?.reflection?.detail)lines.push("我的复盘说明："+r.guide.reflection.detail);
   if(q.type==="short"&&q.status==="graded"&&q.feedback)lines.push("老师评语："+q.feedback);
   return "\n\n"+lines.join("\n");
 }
 function message(x,r,q){
   const t=x.timeline,a=x.latest,history=x.periods||[];
   const lines=["学习指导请求","课程："+x.course+" / "+x.chapter,"知识点："+x.skill,
     "下一步："+steps[x.action.step]];
   if(a){
     lines.push("最近作答："+(x.status==="tied"?"先后顺序待核对":result(a))+"，本版累计失分 "+x.errors+" 次。");
     if(t?.correction)lines.push("原题已订正。"+(t.application?"换题情况："+result(t.application)+(t.application.hinted?"（已请求系统提示）":""):"尚无关联的换题首答。"));
     const measured=history.find(p=>["correct","wrong"].includes(p.status));
     if(measured)lines.push("最近一次可核对的到期首答："+result(measured.answer)+"，间隔 "+Retention.gap(measured.gap)+(measured.hinted?"（已请求系统提示）":"")+"。");
     else lines.push("暂时没有能核对的到期首答。");
     if(q&&r.attempt_id!==a.attempt_id){
       lines.push("这次请教的是 "+Retention.date(r.submitted)+" 的答卷，"+(q.status==="pending"?"待批改":q.score+"/"+q.points+" 分")+"。下一步按最近作答推荐。");
     }
     if(r?.guide?.hint)lines.push("这次请求过"+hintLabel(r.guide.hint)+"。请先让我不看提示解释一遍。");
     if(r?.guide)lines.push("上次的练习要求："+r.guide.task,"验收标准："+r.guide.criterion);
   }else lines.push("暂时没有这道题的有效作答。");
   const focus=r?.guide?.reflection?.focus;
   lines.push(focus?"我的自评："+focus+"。完成方式（自报）："+r.guide.reflection.support+"。请帮我核对。":"我卡在：____","请先追问我的思路，帮我区分概念、步骤或检查上的困难。不要直接给出答案。结合上面的下一步，给一个可执行的练习要求和一个可观察的验收标准。",
     '可以回复两段文字，也可以返回 JSON 文件，格式为 {"task":"练习要求","criterion":"验收标准"}。');
   return lines.join("\n");
 }
 async function open(chosen=null,context=null){
   if(active||busy)return;
   const dialog=$("guideDialog");
   const header=node("header"),intro=node("div");
   const title=node("h2","和 Dot 或老师一起练习");title.id="guideHeading";
   intro.append(node("small","学习指导"),title);
   header.append(intro,btn("关闭",()=>dialog.close()));
   const layout=node("div",undefined,"guideLayout"),left=node("section"),right=node("section");
   const status=node("p","正在核对最近答卷…","guideStatus");status.setAttribute("role","status");
   dialog.replaceChildren(header,layout,status);dialog.showModal();
   const warn=(msg,bad=false)=>{status.textContent=msg;status.classList.toggle("incorrect",bad)};
   try{
     const data=await api("/api/guide/options");
     if(!dialog.open)return;
     if(!data.length){warn("题库还没有可练习的题目，请先导入课程。");return}
     const group=x=>JSON.stringify([x.course,x.chapter,x.skill]);
     const known=new Set(data.filter(x=>x.prompt).map(group));
     const list=data.filter(x=>{
       if(x.prompt)return true;
       if(known.has(group(x)))return false;
       known.add(group(x));return true;
     });
     const picker=input("select","guidePick"),brief=input("textarea","guideText",10),include=input("input","guideInclude");
     include.type="checkbox";
     for(const [i,x] of list.entries()){
       picker.append(new Option(x.course+" · "+x.chapter+" · "+x.skill+" / "+steps[x.action.step]+(x.prompt?" · "+x.prompt.slice(0,24):""),String(i)));
     }
     const idx=chosen?list.findIndex(x=>x.action.question_id===chosen.question_id&&x.action.version===chosen.version):-1;
     if(chosen&&idx<0){warn("此题已改版、下架或没有有效作答。请关闭后从当前题版进入。",true);return}
     if(idx>=0)picker.value=String(idx);
     left.append(node("h3","01　整理学情"));field(left,"选择这次想练的内容",picker);
     const permission=node("label",undefined,"includeAnswer");
     permission.append(include,node("span","附上题目、提示前后作答与思路、提示、复盘说明和评语"));
     left.append(permission);field(left,"给指导者的内容，可直接编辑",brief);
     const clip=btn("复制学情单",async()=>{
       try{await navigator.clipboard.writeText(brief.value);warn("已复制，请自行粘贴给 Dot 或指导老师。")}
       catch{brief.focus();brief.select();warn("已选中文本，可按 Ctrl+C 复制。")}
     });
     const download=btn("保存为文本",()=>{
       const a=node("a");a.href=URL.createObjectURL(new Blob([brief.value],{type:"text/plain;charset=utf-8"}));
       a.download="小小Y学习指导单.txt";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
       warn("请检查下载文件，确认内容后再分享。");
     });
     const tools=node("div",undefined,"guideTools");tools.append(clip,download);
     left.append(tools,node("small","只在本机整理，不自动发送。复制或分享前请检查个人信息。"));
     const mentor=input("select","mentor");
     for(const name of ["Dot","指导老师","自主练习"])mentor.append(new Option(name,name));
     if(latest?.mentor)mentor.value=latest.mentor;
     const task=input("textarea","guideTask",3,1000),criterion=input("textarea","guideCriterion",2,600);
     task.placeholder="例如，先说出判断依据，再圈出完全被覆盖的方格。";
     criterion.placeholder="例如，能解释半格为什么不计入整格。";
     const tip=node("p",undefined,"guideSuggestion");
     right.append(node("h3","02　按建议练习"),tip);field(right,"这次的指导来自",mentor);
     const upload=input("input","guideFile");upload.type="file";upload.accept=".json,.txt,application/json,text/plain";
     field(right,"导入建议文件（可选）",upload);
     field(right,"练习要求",task);field(right,"怎样算做到",criterion);
     const importReply=text=>{
       const s=text.replace(/^\uFEFF/,"").trim().replace(/^```(?:json)?\s*/i,"").replace(/\s*```$/,"");
       let obj;
       try{obj=JSON.parse(s)}catch{throw Error("请导入包含 task 和 criterion 的 JSON，或将建议分别粘贴到两个文本框。")}
       if(!obj||typeof obj.task!=="string"||typeof obj.criterion!=="string"||!obj.task.trim()||
           !obj.criterion.trim()||obj.task.length>1000||obj.criterion.length>600)throw Error("练习要求和验收标准不能为空，分别最多 1000 和 600 字。");
       task.value=obj.task;criterion.value=obj.criterion;
       warn("建议已填入。核对任务、标准和知识点后再开始。");
     };
     upload.onchange=async()=>{
       const f=upload.files[0];if(!f)return;
       try{
         if(f.size>32768)throw Error("建议文件过大，请只保留本次练习要求和验收标准。");
         const text=await f.text();
         if(text.trim().startsWith("{")||/\.json$/i.test(f.name))importReply(text);
         else if(text.trim().length<=1000){task.value=text.trim();criterion.value="";warn("文字已读入，请补上验收标准。")}
         else throw Error("请把要求精简到 1000 字以内。");
       }catch(e){warn(e.message,true)}
       finally{upload.value=""}
     };
     task.addEventListener("paste",e=>{
       const text=e.clipboardData?.getData("text")?.trim();
       if(text&&/^(?:\{|```json)/i.test(text)){
         e.preventDefault();try{importReply(text)}catch(err){warn(err.message,true)}
       }
     });
     let req=0,current=null,r=null,q=null,plain="",extra="";
     const teacher=btn("带入这道简答题的老师评语",()=>{
       task.value=q.feedback.slice(0,1000);mentor.value="指导老师";warn("请把评语整理成下一次能执行的任务，并写出标准。");
     });
     teacher.hidden=true;
     const go=btn("开始指导练习",async()=>{
       if(!current||busy||active)return;
       if(!task.value.trim()||!criterion.value.trim()){warn("请先填写练习要求和验收标准。",true);return}
       busy=true;
       try{
         const payload={action:current.action,mentor:mentor.value,task:task.value,criterion:criterion.value};
         if(context?.followup&&Number(picker.value)===idx){
           if(mentor.value===context.mentor&&task.value.trim()===context.task&&criterion.value.trim()===context.criterion){
             payload.followup=context.followup;
           }else if(!confirm("来源、要求或标准已调整。这次会单独记录，不计入原反馈的后续练习。继续吗？"))return;
         }
         const paper=await api("/api/guide/start",payload);
         dialog.close();showQuiz(paper);note("指导练习已保存。请先独立判断，再记录你的理由。");
       }catch(e){warn(e.message,true)}finally{busy=false}
     },"guideMain beginGuide");
     right.append(teacher,go);
     layout.append(left,right);
     async function change(){
       const id=++req,x=list[Number(picker.value)];
       current=null;go.disabled=true;teacher.hidden=true;include.checked=false;include.disabled=true;
       brief.value="";task.value="";criterion.value="";
       tip.textContent="本次训练 · "+steps[x.action.step]+" · "+x.skill;
       r=null;q=null;
       try{
         const from=Number(picker.value)===idx&&chosen?.report_id||x.action.source_id;
         const a=from?await api("/api/results/"+encodeURIComponent(from)):null;
         if(id!==req||!dialog.open)return;
         r=a;q=r?.items.find(item=>item.id===x.action.question_id&&item.version===x.action.version);
         current=x;include.disabled=!q;
         teacher.hidden=!(q?.type==="short"&&q.status==="graded"&&q.feedback);
         const linked=context&&Number(picker.value)===idx;
         brief.value=plain=(linked?context.summary+"\n\n":"")+message(current,r,q);
         if(linked&&context.task){
           mentor.value=context.mentor;task.value=context.task;criterion.value=context.criterion;
         }else if(context)mentor.value=latest?.mentor||"Dot";
         go.disabled=x.action.step==="wait";
         warn(go.disabled?"此题正在等待评分或时间核对，可以先请教老师。":linked&&context.task?
           (context.fromInquiry?"已带入新例的核对标准。请核对它是否适合本题，再开始独立练习。":"已带入要求和标准。保持原内容开始，结果会关联到这条反馈。"):"可以先带着学情单去请教，也可以直接填入已有指导。");
       }catch(e){warn(e.message,true)}
     }
     picker.onchange=change;
     include.onchange=()=>{
       if(!current||!q)return;
       if(include.checked){
         plain=brief.value;extra=appendix(r,q).replace(/\r\n?/g,"\n");brief.value+=extra;
         warn("已在学情单末尾附上个人内容，分享前请检查。");
       }else{
         const intact=brief.value.endsWith(extra);
         brief.value=intact?brief.value.slice(0,-extra.length):plain;
         warn(intact?"已移除附加内容。":"附加内容有改动，已恢复到勾选前的文本。");
       }
     };
     await change();
   }catch(e){warn(e.message,true)}
 }
 return {home,open,quiz,report,consult,steps,result,hintLabel};
})();

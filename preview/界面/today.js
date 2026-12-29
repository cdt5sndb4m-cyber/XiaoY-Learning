"use strict";
const Today=(()=>{
 const box=cls=>node("div",undefined,cls),btn=(label,run,cls="quiet")=>{const b=action(label,run);b.className=cls;return b};
 const formal=d=>d&&(d.answers||d.retells);
 const has=d=>formal(d)||Object.values(d?.practice||{}).some(Boolean);
 const key=d=>({day:d.day,revision:d.revision,answers:d.answers,retells:d.retells,practice:d.practice});
 const count=d=>[d.answers?"作答 "+d.answers+" 次":"",d.pending?d.pending+" 次待批":"",d.retells?"再讲 "+d.retells+" 次":"",
   ...Object.entries({picture:"图解还原",scene:"新情境",retry:"指导再练",checked:"核对",lab:"实验足迹",shelf:"资料库自查与订正"}).map(([key,name])=>
      d.practice?.[key]?name+" "+d.practice[key]+" 次":"")].filter(Boolean).join("　·　");
 let choice=null,scope=null,data=null,timer,submitted=null;
 function tasks(d){
   const list=[],p=d.learning,f=d.focus,r=d.recall,path=d.path,g=d.guide;
   const add=(id,label,title,hint,stop,button,go,read)=>list.push({id,label,title,hint,stop,button,go,read});
   for(const draft of d.drafts){
     const link=d.methods.find(x=>x.attempt_id===draft.attempt_id);
     const guided=g?.attempt_id===draft.attempt_id;
     add("draft-"+draft.attempt_id,"接着上次 · "+names[draft.mode],draft.course==="全部"?"综合练习":draft.course,
       Drafts.summary(draft)+"。已保存的答案可以继续修改。",
       link||guided?"写清判断依据再交卷。看完结果，指出自己最想核对的一步。":"完成这份练习，交卷后挑一道题，说说你为什么这样答。",
       "继续练习",()=>Drafts.resume(draft));
   }
   for(const x of d.picture_cases||[]){
     add("scene-"+x.id,"新情境 · 接着上次",x.skill+" · 写出你的判断和理由",
       "这道题已经打开。先试着自己判断，提交后再对照图解。",
       "写下你依据的条件，再和示例核对。不计入试卷分数。","继续新情境",()=>PictureRecall.open(x.id,true));
   }
   PictureCoach.tasks(d.picture_coach,add);
   if(path.goal!=="free"&&path.next&&!path.error){
     const n=path.next,s=path.steps.find(v=>v.id===n.skill);
     add("path-"+n.skill+"-"+n.action,"下一步 · "+n.action+Paths.timeHint(n),s.name,Paths.explain(n),
       n.question_id?"做完这道题，试着不看讲义讲清自己的理由。":n.action==="迁移自查"?"另举一个例子，检查方法是否还适用。":"看看目标进度，也可以换一项先做。",
       Paths.startLabel(n),Paths.start,()=>Paths.read(s));
   }
   if(f?.state==="retell")add("retell-focus","周报重点 · 先回忆","再讲一遍，再做同题复练","上次的问题到了再讲时间。先合上笔记。",
     "说出记得的条件和理由，再对照上次的说法。","开始再讲",()=>Recall.open(f.origin));
   for(const m of d.methods.filter(x=>["correct","wrong","blank"].includes(x.state))){
     add("check-"+m.source_id+"-"+m.round,"自主检查 · 等你核对",m.skill+" · 回看自己的思路",
       m.state==="blank"?"这次没有交出答案，先保留证据不足。":"新题已交卷。看看理由里有没有留下检查的依据。",
       "找到一句原话，或说明哪里还看不出来，再决定要不要继续。","核对依据",()=>Method.open(m.source_id,m.round));
   }
   const ready=[...d.methods,...d.transfers].filter(x=>x.state==="ready").sort((a,b)=>a.due-b.due);
   for(const x of ready){
     const method=!!x.source_id&&!x.practice_id;
     add(method?"method-"+x.source_id+"-"+x.round:"transfer-"+x.practice_id,method?"约定已到期 · 新题练习":"约定已到期 · 隔天换题",
       x.skill+" · 换个情境","到了约好的时间。先合上旧答卷，试一道没做过的题。",
       "写下这次的判断依据，交卷后再回看之前的约定。",method?"去做新题":"去换题",()=>method?Method.open(x.source_id,x.round):Transfer.open(x.practice_id));
   }
   if(d.shelf?.next)add("shelf-"+d.shelf.next.id,"资料库 · 到时换题",d.shelf.next.title,
     "先凭记忆选一次，再回到例子里找理由。","完成一道换题就好。","做一道换题",()=>window.XYShelfHost.jump(d.shelf.next,1));
   for(const x of d.pictures||[]){
     if(!["waiting","clock"].includes(x.stage))add("picture-"+x.id,"隔天还原 · "+x.skill,PictureRecall.title(x),
       x.stage==="first"?"距离约定已满 24 小时。先不看图，也不看选项。":"上一步已保存。接着上次的位置，完成这一幅图。",
       x.stage==="first"?"先写下自己还记得的关系，再展开图核对。":"对照第一遍和订正，用另一组例子说说为什么。",
       x.stage==="first"?"开始还原":"继续还原",()=>PictureRecall.open(x.id));
   }
   function focus(){
     add("focus-"+f.id,"周报重点 · "+f.due+" 起",f.skill+" · 同题复练",
       (f.scheduled?"已经到了约好的日期。":"还没到约定日期，也可以提前试试。")+f.task,
       "独立完成这一题，再对照两次作答，找出发生变化的一步。",f.scheduled?"开始同题复练":"提前复练",()=>Priority.launch(f));
   }
   if(f?.state==="planned"&&(f.scheduled||!p.due))focus();
   if(p.due||p.unrated_wrong||(p.scheduler==="unavailable"&&p.current_wrong)){
     add("review","今日建议 · 复习",p.due?"回顾已到期的题":"再做一次错题",
       p.due?"已有 "+p.due+" 道题到期。先凭记忆试一遍，再看讲解。":"还有没订正的题。先找出上次遗漏的条件。",
       "一次最多 5 题。做完后选一道，说出这次用了什么依据。","开始复习",()=>startMode("adaptive",{course:"全部",chapter:"",count:5}));
   }
   if((r?.due||r?.checks)&&f?.state!=="retell")add("recall","今日建议 · 隔天再讲",r.due?"上次的问题，今天能讲清吗？":"核对刚才的解释",
     r.due?"有 "+r.due+" 个问题到了再讲时间。先合上笔记。":"有 "+r.checks+" 次解释待核对。",
     "先讲清一个问题，核对后只补上一个遗漏的条件。",r.due?"开始再讲":"去核对",()=>Recall.open());
   if(f?.state==="planned"&&!f.scheduled&&p.due)focus();
   if(d.inquiries?.pending)add("ask","指导反馈 · 继续追问","把卡住的一步说明白","有 "+d.inquiries.pending+" 条追问还没完成。",
     "选一条追问，换一个例子解释，卡住的地方可以留给老师。","继续追问",()=>Inquiry.open());
   if(path.error&&path.goal!=="free")add("refresh","当前目标","推荐已暂停","目标资料暂时不可用，可以切换目标或自行选题。",
     "刷新后检查目标的题目和讲义是否可用。","刷新进度",()=>Paths.update());
   if(d.picture_win&&!list.length&&!formal(d.today)){
     const win=d.picture_win;
     add("pictureWin","隔天还原 · 今天已完成","你为「"+win.skill+"」写下了新例子的解释",
       "第一遍、看图后的订正和换例解释都已保存。可以和 Dot 或老师一起回看。",
       "说说哪一步你第一遍就记得，哪一步是看图后补上的。今天可以先到这里。","看两次填写",()=>PictureRecall.open(win.id));
   }
   if(d.courses.length){
     const first=d.courses.find(x=>x.name==="基础英语")||d.courses[0],size=Math.min(2,first.count);
     add("practice",d.attempt_count?"自由学习 · 每日练习":"自由学习 · 从"+(size===1?"一":"两")+"道题开始",
       d.attempt_count?"做一组今日练习":"先试试"+first.name,
       d.attempt_count?"想换个内容，可以从现有课程中做一小组题。":"用一小组题找到起点。不会的先跳过，交卷后再看讲解。",
       "挑一道题，说出你为什么这样选。说不清的地方，记下来问老师。","开始练习",()=>d.attempt_count?
         startMode("daily",{course:"全部",chapter:"",count:5}):startMode("practice",{course:first.name,chapter:"",count:size}));
   }else add("books","准备学习","当前还没有可练习的题目","可以先读讲义，请内容管理员导入配套题目。",
     "读一段，合上讲义，用自己的话说清一个概念。","看讲义",()=>choosePanel("courses"));
   return list;
 }
 function select(id){
   choice=id;
   render(data);Recall.home(data.recall,featured());
   $("taskTitle").focus({preventScroll:true});$("todayHero").scrollIntoView({block:"nearest"});
 }
 const featured=()=>["retell-focus","recall"].includes($("todayHero").dataset.task);
 function paint(d){
   const a=d.today,all=tasks(d),root=$("taskList"),toggle=$("taskSwitch"),primary=$("taskAction"),bar=$("resumeBar");
   const stamp=[currentAccount.id,a.day,d.path.goal,d.drafts[0]?.attempt_id,a.revision,d.attempt_count].join("/");
   if(scope!==stamp||!all.some(x=>x.id===choice))choice=null;
   scope=stamp;
   const current=all.find(x=>x.id===choice)||all[0];
   const paused=a.paused;
   const item=paused?{id:"paused",label:"今日收尾 · 已保存",title:"今天先到这里",hint:count(a)+"。草稿和约定都保留着。",
     stop:"休息一下。想再练时，随时可以继续。",button:"继续学习",go:async()=>{
       await api("/api/day/resume",key(a));await refresh();
     }}:current;
   $("todayHero").dataset.task=item.id;
   $("taskLabel").textContent=(choice?"我选的 · ":"")+item.label;
   $("taskTitle").textContent=item.title;$("taskTitle").tabIndex=-1;
   $("taskHint").textContent=item.hint;$("focusSkill").textContent=item.stop;
   $("stopLabel").textContent=paused?"下次再来":"做到这里就好";
   primary.textContent=item.button;
   primary.onclick=async()=>{
     if(active||busy)return;
     primary.disabled=true;
     try{await item.go()}catch(e){note(e.message,true);if(e.status===409)await refresh().catch(()=>{})}
     finally{primary.disabled=false}
   };
   const draft=d.drafts.find(x=>item.id==="draft-"+x.attempt_id);
   bar.hidden=!draft;if(draft){bar.max=draft.total;bar.value=draft.answered}
   const read=$("taskRead");read.hidden=!item.read;read.onclick=item.read||null;
   root.hidden=true;root.replaceChildren();toggle.setAttribute("aria-expanded","false");
   toggle.hidden=paused;toggle.textContent="换一项";
   toggle.onclick=()=>{
     root.hidden=!root.hidden;toggle.setAttribute("aria-expanded",String(!root.hidden));
     if(!root.hidden)root.scrollIntoView({block:"nearest"});
   };
   const head=box("tdLine");
   head.append(node("h3","这次想先做什么？"),btn("收起",()=>{toggle.click();toggle.focus()}));root.append(head);
   root.append(node("small","选择只改变本页的顺序，不会取消原来的安排。"));
   for(const [i,t] of all.entries()){
     const b=node("button",undefined,"tdOption");b.type="button";b.dataset.task=t.id;
     b.setAttribute("aria-pressed",String(t===current));b.onclick=()=>select(i?t.id:null);
     const text=box("tdCopy");
     text.append(node("small",(i===0?"推荐先做　":"")+t.label),node("strong",t.title),node("span",t.hint));
     b.append(text,node("span",t===current?"已选":"选这项","tdPick"));root.append(b);
   }
   const more=box("tdTools");more.append(btn("去练习区自行选题",()=>choosePanel("practice")),btn("与 Dot 或老师商量",()=>Guide.open()));root.append(more);
 }
 function strip(d){
   const a=d.today,root=$("dayStrip"),left=box("tdCopy"),tools=box("tdTools");
   $("studyDate").textContent=a.day.replaceAll("-"," / ")+"　·　北京时间";
   const picture=d.picture_win,coachWin=d.picture_coach?.win,featuredPicture=$("todayHero").dataset.task==="pictureWin";
   if(featuredPicture&&Object.values(a.practice||{}).reduce((n,x)=>n+x,0)===1)left.append(node("small","这次还原已存入学习周报，图解练习单独记录，不计分。"));
   else left.append(node("strong",has(a)?count(a):coachWin?"今天完成了图解再练核对":picture?"今天完成了隔天还原":"今天还没提交作答或再讲"),
     node("small",has(a)?Object.values(a.practice||{}).some(Boolean)?"自练单独记录，保存的操作和原话都能回看。":"只计有内容的作答，重做另计。":coachWin?"判断、理由和核对都留下了，可以和指导者一起回看。":picture?"你还换了个例子，写下了自己的解释。":"先试一小步。看图和练习草稿都不计分。"));
   if(a.previous)tools.append(btn("上次留言",()=>open(a.previous)));
   if(has(a))tools.append(btn(a.paused?"查看收尾":"今日收尾",()=>open(a.day),"quiet tdEnd"));
   if(a.gain){
     const win=a.gain;
     const proof=btn("今天改对了「"+win.skill+"」　"+win.before+" → "+win.after+" 分　›",()=>Daily.evidence(win.attempt_id,win),"quiet tdWin");
     proof.title="对照同题同一版本的连续两次作答，点击看这次答卷";left.append(proof);
   }
   if(picture&&!featuredPicture)left.append(btn("回看「"+picture.skill+"」的两次填写　›",()=>PictureRecall.open(picture.id),"quiet tdWin picToday"));
   PictureCoach.win(left,coachWin);
   TinyLab.win(left,a.day,d.labs);
   root.replaceChildren(left,tools);
   const coach=$("todayCoach"),g=d.guide,pending=d.inquiries?.pending;
   coach.replaceChildren(node("small","Dot  /  指导老师"),node("h3",pending?"还有 "+pending+" 条追问":"想请老师看哪一步？"),
     node("p",pending?"接着上次的问题，用新例子再解释一遍。":"带上一句话、一道题，和指导者约定下一次怎么练。"));
   const actions=box("tdTools");
   actions.append(btn(pending?"继续追问":g?"请教下一步":"请教与训练",()=>pending?Inquiry.open():Guide.open(g||null),"quiet tdAsk"));
   if(g?.step==="calibrate"&&g.outcome?.status==="correct"&&!g.method_hidden)actions.append(btn("自主检查",()=>Method.open(g.attempt_id)));
   coach.append(actions);PictureCoach.home(coach,d.picture_coach);
   const plan=[...d.methods,...d.transfers].filter(x=>!x.submitted);
   const waiting=plan.filter(x=>x.state==="waiting").map(x=>x.due);
   if(d.recall?.upcoming)waiting.push(d.recall.upcoming);
   const next=waiting.length?new Date(Math.min(...waiting)*1000).toLocaleString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false}):"";
   const countPlans=plan.length+(d.focus?1:0)+(d.recall?.due||0)+(d.recall?.checks||0);
   $("detailLabel").textContent="指导记录与约定"+(countPlans?"　·　"+countPlans+" 项":"")+(next?"　·　下次 "+next:"");
   Visual.home($("mapTeaser"),d);
   TinyLab.home($("mapTeaser").querySelector(".tdTools")||$("mapTeaser"),d.labs);
   PictureRecall.home($("mapTeaser"),d.pictures);
 }
 function render(d){
   data=d;paint(d);strip(d);drawFinish();
   clearTimeout(timer);
   const stamp=Math.floor(Date.now()/1000),user=currentAccount.id,midnight=(Math.floor((stamp+28800)/86400)+1)*86400-28800;
   const times=[midnight,d.shelf?.upcoming,...(d.picture_coach?.items||[]).filter(x=>!x.paused).map(x=>x.due),...(d.pictures||[]).map(x=>x.due),d.learning.next_due,d.recall?.upcoming,...d.methods.map(m=>m.due),...d.transfers.map(m=>m.due)].filter(x=>x>stamp);
   timer=setTimeout(async()=>{
     if(currentAccount?.id!==user||active)return;
     try{const fresh=await api("/api/dashboard");if(!busy&&!active&&user===currentAccount?.id&&data===d)renderToday(fresh)}catch{/* Manual refresh remains available. */}
   },(Math.min(...times)-stamp)*1000+850);
   return featured();
 }
 function finish(r,fresh){submitted=fresh?r:null;drawFinish()}
 function drawFinish(){
   const wrap=$("dayFinish"),a=data?.today;
   wrap.hidden=!submitted||!has(a)||!data?.history.some(h=>h.attempt_id===submitted.attempt_id);
   if(wrap.hidden)return;
   const copy=box("tdCopy");copy.append(node("strong","练到这里，也可以停一下"),node("small","回想这次能自己完成的步骤，留一个问题给下次。"));
   wrap.replaceChildren(copy,btn(a.paused?"查看收尾":"今日收尾",()=>open(a.day),"quiet tdEnd"));
 }
 function week(panel,dates=[]){
   if(!dates.length)return;
   const wrap=node("details",undefined,"tdNotes");
   wrap.append(node("summary","我的收尾留言 · "+dates.length+" 天"));
   for(const day of dates)wrap.append(btn(day,()=>open(day)));
   panel.append(wrap);
 }
 async function open(day){
   const dialog=$("dayDialog");if(busy||active||dialog.open)return;
   let saving=false,dirty=false;
   function close(){if(!saving&&(!dirty||confirm("放弃还没保存的留言？")))dialog.close()}
   const warn=e=>{if(dirty||saving){e.preventDefault();e.returnValue=true}};
   window.addEventListener("beforeunload",warn);
   dialog.oncancel=e=>{e.preventDefault();close()};
   dialog.onclose=()=>{window.removeEventListener("beforeunload",warn);dialog.replaceChildren()};
   dialog.replaceChildren(node("p","正在核对今天的记录…"));dialog.showModal();
   try{
     const a=await api("/api/day/open",{day});if(!dialog.open)return;
     const head=box("tdLine"),title=node("h2",a.readonly?"上次留给自己的话":"今天先到这里");
     title.id="dayTitle";head.append(title,btn("关闭",close,"quiet tdClose"));
     const body=box("tdForm"),msg=node("p","","tdNotice");msg.setAttribute("role","status");
     dialog.replaceChildren(head,body);
     body.append(node("small",a.day+"　·　"+count(a)));
     function field(name,label,value,hint){
       const l=node("label",label),el=node("textarea");
       el.rows=2;el.maxLength=300;el.value=value;el.placeholder=hint;el.readOnly=a.readonly;
       el.oninput=()=>{dirty=true;msg.textContent=""};l.htmlFor=el.id=name;body.append(l,el);return el;
     }
     const learned=field("tdLearned","合上资料，我还会哪一步？",a.learned,"选填。用自己的话说一句。");
     const ask=field("tdQuestion","下次想请 Dot 或老师问我什么？",a.question,"选填。保留一个具体的问题。");
     body.append(node("small","只保存在自己的学习记录中。复制问题后，由你决定是否分享。"));
     const tools=box("tdTools");
     tools.append(btn("复制问题",async()=>{
       if(!ask.value.trim()){msg.textContent="还没有留下问题。";return}
       try{await navigator.clipboard.writeText(ask.value);msg.textContent="已复制问题，尚未发送。"}
       catch{ask.focus();ask.select();msg.textContent="请手动复制选中的文字。"}
     }));
     if(!a.readonly)tools.append(btn("保存并收尾",async()=>{
       if(saving)return;
       saving=true;learned.disabled=ask.disabled=true;
       try{
         await api("/api/day/close",{...key(a),learned:learned.value,question:ask.value});
         dirty=false;dialog.close();
         await refresh();note("已保存今天的收尾。可在学习周报回看留言。");
       }catch(e){if(dialog.open)msg.textContent=e.message;else note("已保存，请刷新首页查看。",true)}
       finally{saving=false;learned.disabled=ask.disabled=false}
     },"tdSave"));
     body.append(tools,msg);
   }catch(e){dialog.close();throw e}
 }
 return {render,week,finish,tasks};
})();

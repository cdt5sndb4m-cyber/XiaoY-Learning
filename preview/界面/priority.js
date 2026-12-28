"use strict";
const Priority=(()=>{
 const actions={
   gap:["再讲时讲清了，新题仍失分","先圈出新情境里的关键条件，再写出它怎样改变了你的判断。","能指出一个关键条件，解释为什么原来的做法在这里不合适。"],
   wrong:["新题首答仍失分","找出第一处不确定的步骤，写出依据后再答一次。","能说清卡在哪一步，并用题里的条件解释改法。"],
   help:["答对了，再试一次少用提示","先合上示范，独立写出第一步和理由，再决定需不需要提示。","写出判断依据，标明自己做到哪一步、从哪一步开始需要帮助。"],
   reason:["答对了，思路栏还空着","把答案写成一句“因为……所以……”，再检查有没有用到题目条件。","思路里有一个明确条件，能解释它怎样支持答案。"]
 };
 const excluded={pending:"待批改",blank:"空答",archived:"旧题版",changed:"首答待核",clock:"时间待核",retell:"先完成再讲"};
 const box=cls=>node("div",undefined,cls);
 const btn=(label,fn,cls="quiet")=>{const b=action(label,fn);b.className=cls;return b};
 const date=stamp=>new Date(stamp*1000).toLocaleDateString("zh-CN",{timeZone:"Asia/Shanghai",month:"numeric",day:"numeric"});
 function signals(s){
   const facts=[s.hinted?"请求过系统提示":"未请求系统提示",s.reason?"已写思路":"思路栏空白"];
   if(s.support!=="未记录")facts.push("自报"+s.support);
   if(s.verdict)facts.push((s.reviewer==="本人"?"本人":"转记"+s.reviewer)+"核对为“"+s.verdict+"”");
   return facts.join(" · ");
 }
 function cell(label,value,detail){
   const line=box("pfCell");
   line.append(node("small",label),node("strong",value),node("span",detail));return line;
 }
 function pair(x){
   const row=box("pfPair"),s=x.before;
   const original=cell("新题首答 · "+date(s.submitted),Guide.result(s),signals(s));
   if(x.after){
     const t=x.after;
     row.append(original,cell("同题复练 · "+date(t.submitted),Guide.result(t),signals(t)));
   }else row.append(cell("第 "+x.round+" 轮再讲",x.outcome,(x.reviewer==="自己"?"本人核对":"转记 "+x.reviewer+" 的反馈")),original);
   return row;
 }
 const proof=x=>btn("看再讲与首答",()=>Trial.open(x.origin,x.round),"quiet pfProof");
 function field(parent,id,label,initial,limit){
   const l=node("label",label),area=node("textarea");
   l.htmlFor=area.id=id;area.rows=2;area.maxLength=limit;area.value=initial;
   parent.append(l,area);return area;
 }
 async function reload(index){
   if(index)renderToday(await api("/api/dashboard"));
   await Daily.week(index);
   $("priority")?.scrollIntoView({block:"nearest"});
 }
 function editor(parent,x,w){
   const d=w.priority,info=actions[x.kind],form=box("pfForm"),fields=box("pfFields"),tools=box("pfTools");
   const mentor=node("select");mentor.id="pfMentor";
   const label=node("label","任务来源");label.htmlFor=mentor.id;
   for(const value of ["","Dot","指导老师","自主练习"])mentor.append(new Option(value||"选择来源",value));
   const status=node("p","","pfStatus");status.setAttribute("role","status");
   const task=field(fields,"pfTask","这次只练一个动作",info[1],1000);
   const rule=field(fields,"pfRule","下次怎么检查",info[2],600);
   const ask=node("details",undefined,"pfAsk"),preview=node("textarea");
   preview.readOnly=true;preview.rows=4;preview.setAttribute("aria-label","给 Dot 或指导老师的提问预览");
   preview.value=["我在练习「"+x.skill+"」。",info[0]+"。",Guide.result(x.before)+" · "+signals(x.before)+"。",
     "请先问我一个问题，听我解释后，帮我定一个能观察的动作和检查标准。请先别给答案。"].join("\n");
   const feedback=node("small","只复制预览中的内容。请自行发给 Dot 或老师。");
   ask.append(node("summary","先请 Dot 或老师帮我选一步"),preview,btn("复制提问",async()=>{
     try{await navigator.clipboard.writeText(preview.value);feedback.textContent="提问已复制，尚未发送。"}
     catch{preview.focus();preview.select();feedback.textContent="请手动复制选中的内容。"}
   }),feedback);
   const save=btn("定为下周重点",async()=>{
     const values={mentor:mentor.value,task:task.value.trim(),criterion:rule.value.trim()};
     if(!values.mentor||!values.task||!values.criterion){
       status.textContent="请选择来源，写下练习动作和检查标准。";
       (!values.mentor?mentor:!values.task?task:rule).focus();return;
     }
     try{
       await api("/api/weekly/focus",{source_id:x.source_id,kind:x.kind,offset:w.offset,start:w.start,due:d.due,...values});
       await reload(w.offset);
     }catch(e){status.textContent=e.message}
   },"pfSave");
   form.oninput=form.onchange=()=>{status.textContent=""};
   tools.append(label,mentor,save);
   form.append(ask,fields,tools,status,node("small",d.due+" 起安排同题复练，可提前开始。保存任务不会提交答卷。"));
   parent.append(form);
 }
 function suggestions(section,w){
   const d=w.priority,area=box("pfEvidence"),choices=node("select"),drafts=new Map();
   let current=null;
   function paint(x){
     if(current&&$("pfTask"))drafts.set(current,{task:$("pfTask").value,rule:$("pfRule").value,mentor:$("pfMentor").value});
     current=x.source_id;
     const head=box("pfRow"),text=box("pfTopic");
     text.append(node("strong",actions[x.kind][0]),node("span",x.course+" · "+x.skill));
     head.append(text,proof(x));
     area.replaceChildren(head,node("p",x.prompt,"pfPrompt"),pair(x));
     if(!d.active){
       editor(area,x,w);
       const prev=drafts.get(current);
       if(prev){$("pfTask").value=prev.task;$("pfRule").value=prev.rule;$("pfMentor").value=prev.mentor}
     }
   }
   section.append(area);
   if(d.items.length>1){
     choices.setAttribute("aria-label","选择一份新题首答");
     d.items.forEach((x,i)=>choices.append(new Option((i+1)+" · "+x.course+" · "+x.skill+" · "+actions[x.kind][0],i)));
     choices.onchange=()=>paint(d.items[choices.selectedIndex]);
     section.insertBefore(choices,area);
   }
   paint(d.items[0]);
 }
 async function launch(x){
   if(busy||active)return;
   busy=true;
   try{showQuiz(await api("/api/weekly/focus/start",{id:x.id}))}
   finally{busy=false}
 }
 function work(parent,x,w){
   const row=box("pfRow"),text=box("pfTopic"),tools=box("pfTools");
   const ready=["planned","draft"].includes(x.state);
   text.append(node("small","周报重点 · "+x.due+" 起"),node("strong",x.skill?x.skill+" · "+x.mentor:"先完成到期再讲"));
   if(ready)tools.append(btn(x.state==="draft"?"继续同题复练":x.scheduled?"开始同题复练":"提前同题复练",()=>launch(x),"pfLaunch"));
   if(w){
     if(x.state==="retell")tools.append(btn("先去再讲",async()=>{
       if(active||busy)return;
       await Recall.open(x.origin);
       $("recallDialog").addEventListener("close",()=>{if(parent.isConnected)Daily.week(w.offset)},{once:true});
     },"pfLaunch"));
     else if(x.origin)tools.append(proof(x));
     if(!x.practice_id)tools.append(btn("取消任务",async()=>{
       if(!confirm("取消这项安排？原答卷与再讲记录都会保留。"))return;
       await api("/api/weekly/focus",{cancel:x.id});await reload(w.offset);
     },"quiet pfCancel"));
   }
   row.append(text,tools);parent.append(row);
   if(ready){
     parent.append(node("p",x.task,"pfPrompt"),node("small","检查时看 · "+x.criterion));
   }else parent.append(node("p",x.state==="retell"?"先凭记忆讲一遍，再回来查看任务。":
     "题版或首答记录已变化。请先检查原记录，已有草稿可从今日学习处理。"));
 }
 function home(x){
   const desk=$("priorityDesk");desk.replaceChildren();desk.hidden=!x||x.state==="retell";
   if(!desk.hidden)work(desk,x);
 }
 function outcome(parent,x){
   const trail=box("pfOutcome"),head=box("pfRow"),text=box("pfTopic");
   const t=x.after;
   trail.dataset.result=t.status;
   text.append(node("small",x.date+" · "+x.mentor+" · "+x.skill),node("strong",x.task));
   head.append(text,btn(t.verdict?"回看核对记录":"对照两份答卷",()=>Compare.open(t.attempt_id,!t.verdict),"quiet pfCompare"));
   trail.append(head,node("p","验收标准 · "+x.criterion,"pfPrompt"),pair(x));
   const hint=!x.ordered?"时间顺序或题版变化，仅保留两份记录。":
     t.status==="pending"?"等老师批改后再核对。":t.status==="blank"?"这次没有作答，可重新安排。":
     t.status==="wrong"?"再对照两份答卷，找出第一个拿不准的判断。":
     t.hinted||["看过提示","对照示范"].includes(t.support)||t.verdict==="提示后做到"?
       "这次答对了。请指导者先收起提示，听你说说自己能做到哪一步。":
     t.verdict==="还没做到"||t.verdict==="证据不足"?"答对了，核对记录中还有疑问。和指导者一起看哪一步缺少依据。":
     !t.reason?"这次答对了。还需要听你讲一讲判断依据。":
     "这次同题答对并写下了思路。能否用在别处，还需要一道不同情境的题来检验。";
   if(x.ordered&&["correct","wrong"].includes(t.status)){
     const facts=[];
     if(!x.before.reason&&t.reason)facts.push("这次补写了思路");
     if(x.before.hinted&&!t.hinted)facts.push("这次没有再请求系统提示");
     if(facts.length)trail.append(node("strong",facts.join("，")+"。","pfChange"));
   }
   trail.append(node("p",hint,"pfRead"),proof(x));
   Transfer.entry(trail,x);parent.append(trail);
 }
 function render(panel,w){
   const d=w.priority;
   if(!d||!(d.active||d.graded||d.plans.length||Object.keys(d.excluded).length))return;
   const section=node("section",undefined,"pfBoard"),header=box("pfRow");
   section.id="priority";panel.append(section);
   header.append(node("h3",d.active?"已选的练习":d.items.length?"下周先练哪一步":d.plans.length?"复练后有什么变化":"再讲后的新题"),
     node("span","已评首答 "+d.graded+" 份","pfCount"));
   section.append(header);
   if(d.active)work(section,d.active,w);
   if(d.items.length){
     const candidates=d.active?node("details"):box("pfCandidates");
     if(d.active)candidates.append(node("summary","另有 "+d.items.length+" 份首答值得回看"));
     section.append(candidates);
     suggestions(candidates,w);
   }
   d.plans.forEach(x=>outcome(section,x));
   if(!d.plans.length&&!d.active&&d.graded&&!d.items.length)section.append(node("p","暂未发现需单独安排的首答。可和老师核对思路是否成立。"));
   const exceptions=Object.entries(d.excluded).map(([k,n])=>excluded[k]+" "+n+" 份");
   if(exceptions.length)section.append(node("small","暂不推荐 · "+exceptions.join("，"),"pfExcluded"));
 }
 function result(parent,r,ready){
   const section=box("pfResult");
   section.append(node("strong","这次同题复练已存入周报。"),btn("核对首答与复练",async()=>{
     if(await ready())Compare.open(r.attempt_id,true);
   },"quiet pfCheck"));
   parent.append(section);
 }
 return {render,home,result,launch};
})();

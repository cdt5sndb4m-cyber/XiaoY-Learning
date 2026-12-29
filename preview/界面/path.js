"use strict";
const Paths=(()=>{
 let path=null, courses=new Map(), result=null;
 const selector=document.getElementById("pathGoal");
 const refreshButton=document.getElementById("pathRefresh");

 const current=()=>path.steps.find(s=>s.id===path.next.skill);
 const startLabel=n=>n.question_id?({起点诊断:"开始诊断",换例应用:"做应用题",到期回忆:"开始复习"}[n.action]||"再试一次"):
   n.action==="迁移自查"?"选择新目标":"刷新进度";
 const timeHint=n=>n.minutes?" · 约 "+n.minutes+" 分钟":"";
 const explain=n=>n.reason+(n.due_at?" 复习时间 "+format(n.due_at):"");

 function read(s){
   const src=s.source, chapter=courses.get(src.course);
   const lines=chapter?.lecture.split("\n");
   if(chapter?.title!==src.title||lines?.[src.line-1]!==src.quote||lines.length<src.end){
     note("讲义暂不可用或内容有变化，请刷新后重试。",true);
     return;
   }
   if(chapter.revision!==src.revision){note("讲义版本有变化，请刷新。",true);return}
   Reader.open(chapter,src);
 }
 function target(book,line){
   if(!path||currentAccount?.role!=="learner")return null;
   const direct=book.skills?book.id:({tile:"tile",math:"math",eng:"english",work:"handoff",ai:"check"})[book.id];
   if(!direct||!path.goals.some(g=>g.id===direct))return null;
   const visible=path.steps.find(t=>t.source.course===book.id&&t.source.line===line);
   if(visible&&visible.source.revision===book.revision&&path.next?.question_id&&visible.id===path.next.skill)
     return {label:startLabel(path.next),run:start};
   if(path.goal===direct||path.steps.some(t=>t.source.course===book.id)){
     return {label:"查看学习路径",run:()=>{view("home");choosePanel("today")}};
   }
   return {label:"设为学习目标",run:async()=>{
     selector.value=direct;await update(true);view("home");choosePanel("today");
   }};
 }
 function setCourses(data){courses=new Map(data.map(c=>[c.id,c]))}
 async function update(change=false){
   if(busy||active){selector.value=path.goal;return}
   const goal=selector.value;
   busy=true;selector.disabled=refreshButton.disabled=true;
   try{
     if(change)await api("/api/path/select",{goal});
     await refresh();
     note("");
   }catch(e){selector.value=path.goal;note(e.message,true)}
   finally{busy=false;selector.disabled=refreshButton.disabled=false}
 }
 selector.onchange=()=>update(true);
 refreshButton.onclick=()=>update();
 async function start(){
   if(busy||active||!path.next)return;
   const {action,question_id,version}=path.next;
   if(action==="迁移自查"){
     view("home");choosePanel("today",false);selector.focus();
     return;
   }
   if(!question_id)return update();
   busy=true;
   try{
     const paper=await api("/api/path/start",{goal:path.goal,action,question_id,version});
     showQuiz(paper);note("");
   }catch(e){
     if(e.status===409)await refresh().catch(()=>{});
     note(e.message,true);
   }finally{busy=false}
 }
 function mathReview(panel){
   if(path.next.action!=="迁移自查"||
      (path.goal!=="math"&&current().source.title!=="数感起步 · 一颗一声"))return;
   const box=node("details",undefined,"mathReview"),links=node("div",undefined,"actions");
   box.append(node("summary","选看图解 · 合起来、拿走、凑十"),
     node("p","先点着图数一数，会数到十再试凑十。图里可以点「动手实验」。自练不计分，可跳过或回看。"),links);
   for(const [book,skill] of [["num","加法"],["num","减法"],["math","凑十加法"]]){
     const lesson=Visual.deck.find(x=>x.book===book&&x.skill===skill);
     if(lesson)links.append(action(lesson.title,()=>Visual.open(lesson)));
   }
   const groups=path.goals.find(g=>g.title==="乘法起步 · 一盘一圈");
   if(groups)box.append(node("p","能数到 15 后，想试试分组，可以在「今日学习 → 学习目标」选「"+groups.title+"」。"));
   panel.append(box);
 }
 function suggestion(panel,heading,sources){
   const n=path.next, s=current();
   const actions=node("div",undefined,"actions");
   const go=action(startLabel(n),start);
   go.className="pathStart";
   actions.append(go);
   if(!sources.length)sources.push(s);
   for(const row of sources){
     actions.append(action("回看"+(sources.length>1||row.id!==s.id?"「"+row.name+"」":"")+"原文",()=>read(row)));
   }
   panel.append(node("h3",heading+" · "+n.action+" · "+s.name+timeHint(n)),node("p",explain(n)),actions);
 }
 function report(r,waiting=false){
   result=r;
   const panel=$("reportNext");
   panel.hidden=true;
   panel.replaceChildren();
   if(waiting||!r||!path?.next)return;
   const related=path.steps.filter(s=>s.evidence.some(e=>r.items.some(i=>i.id===e.id&&i.version===e.version)));
   if(!related.length)return;
   suggestion(panel,"下一步",related);
   mathReview(panel);
   panel.hidden=false;
 }
 function evidence(e,i){
   const label=(i?"应用":"诊断")+" · "+(e.due?"已到期":e.recovered?"已订正":e.state);
   const item=e.attempt_id?action(label,async()=>{
     if(busy||active)return;
     busy=true;
     try{
       const r=await api("/api/results/"+encodeURIComponent(e.attempt_id));
       await refresh();
       showResult(r);
     }finally{busy=false}
   }):node("span",label);
   item.className="evidence";
   if(e.attempt_id)item.setAttribute("aria-label",label+"，查看最近答卷");
   item.dataset.status=e.due?"已到期":e.state;
   if(e.due_at!=null)item.title="复习时间 "+format(e.due_at);
   return item;
 }
 function render(d){
   path=d.path;
   selector.replaceChildren(new Option("自由学习","free"),...path.goals.map(g=>new Option(g.title,g.id)));
   if(path.goal!=="free"&&!path.goals.some(g=>g.id===path.goal))selector.append(new Option("目标暂不可用",path.goal));
   selector.value=path.goal;
   selector.disabled=false;
   const panel=$("pathPanel");
   panel.replaceChildren();panel.hidden=path.goal==="free"&&!path.error;
   report(result);
   if(path.error){panel.append(node("p",path.error,"incorrect"));return}
   if(!path.next)return;
   const s=current();
   if(d.drafts.length){
     const box=node("div",undefined,"pathAside");
     suggestion(box,"目标建议",[]);
     panel.append(box);
   }
   const heading=node("div",undefined,"pathHeading"), done=path.steps.filter(t=>t.ready).length;
   heading.append(node("h3","学习路径"),node("span","已通过 "+done+" / "+path.steps.length+" 个知识点","pill"));
   panel.append(heading);
   if(d.learning.scheduler==="unavailable")panel.append(node("p","FSRS 未启用。只参考已有计划和实际答卷，暂不安排新的复习时间。","muted"));
   const list=node("ol",undefined,"pathSteps");
   const byId=new Map(path.steps.map(t=>[t.id,t]));
   path.steps.forEach((t,i)=>{
     const li=node("li"), name=node("div",undefined,"stepName"), proof=node("div",undefined,"stepProof");
     if(t.id===s.id)li.setAttribute("aria-current","step");
     const status=t.blocked.length?"先完成「"+t.blocked.map(id=>byId.get(id).name).join("、")+"」":
       t.ready?"已通过":t.state;
     name.append(node("strong",t.name),node("small",t.level+" · "+status));
     proof.append(...t.evidence.map(evidence));
     const link=action("原文 L"+t.source.line,()=>read(t));
     link.classList.add("sourceLink");
     li.append(node("span",String(i+1),"stepNo"),name,proof,link);
     list.append(li);
   });
   panel.append(list,node("small","诊断和应用各答对一次才能通过，按最近一次有效作答判断。点已答题目可查看答卷。","muted"));
   mathReview(panel);
 }
 return {render,report,setCourses,target,start,startLabel,timeHint,explain,read,update};
})();
